# Implementation Spec — Cutler's RSI Mean-Reversion Timing (QQQ / SPY)

**File:** `strategy_cutlerrsi.py` (class `CutlerRSI`)
**Source:** Quantified Strategies (Substack), "Cutler RSI Strategy — Better
Than The Traditional RSI" (2026-09-21),
https://quantifiedstrategies.substack.com/p/cutler-rsi-strategy-better-than-the
(saved: `docs/literature/web/cutlerrsi-quantifiedstrategies/paper-page.pdf`).
**Replication status:** LABELED RECONSTRUCTION — the article's exact trading
rules sit behind a paywall; only backtest statistics were published. The
7/40/50 rule set below is the implementer's reconstruction, calibrated to
reproduce the article's trade signature (see §11/§12).
**Spec scope:** the two registry modes `cutlerrsi_qqq` and `cutlerrsi_spy`.

## 1. Modes

| Mode | Risky asset | Cash leg |
|---|---|---|
| `cutlerrsi_qqq` | QQQ | BIL (SHY fallback — see §5) |
| `cutlerrsi_spy` | SPY | BIL (SHY fallback — see §5) |

Both modes share identical parameters and logic; only the traded index
differs. Parameters (module constants, shared by both modes):
`RSI_PERIOD = 7`, `ENTRY_CROSS = 40.0`, `EXIT_CROSS = 50.0`.
`min_history_days = rsi_period + 5 = 12`.

## 2. Universe (exact tickers and roles)

**Risky asset (per mode):** `QQQ` or `SPY`.
**Cash leg:** `BIL` (1–3 Month T-Bill ETF).
**Cash fallback:** `SHY` (1–3 Year Treasury Bond ETF) — used only on dates
when BIL has no quote (see §5).

`required_tickers()` returns `[risky, BIL, SHY]`. `DATA_SOURCES` yahoo:
`["BIL", "QQQ", "SHY", "SPY"]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from `data/taa_prices.csv` (via `ensure_cache`)
  when run standalone (`S=None`); when the runner passes a panel S, that
  panel is used as-is.
- **Weekend-row filter:** the CSV carries weekend rows; the strategy keeps
  only days with a real risky-asset quote (`px[px[risky].notna()]`).
  No forward-fill is applied before the RSI computation.
- **Daily signals, next-day execution (Convention A):** the decision at
  close t is held during t+1 (the consumer applies `B.shift(1)` before
  daily returns — §9).
- All inputs are point-in-time: the RSI at t uses closes ≤ t only.

## 4. Signal computation (per day t)

**Step 1 — Cutler's RSI(7):** Wilder's RSI formula with a **simple moving
average** (not Wilder's EMA smoothing) of gains/losses over 7 days:

delta(t) = close(t) − close(t−1)
gain(t) = mean of max(delta, 0) over the last 7 days   (rolling(7).mean())
loss(t) = mean of max(−delta, 0) over the last 7 days  (rolling(7).mean())
RS(t) = gain(t) / loss(t)   (loss of 0 → NaN via replace(0.0, nan))
RSI(t) = 100 − 100 / (1 + RS(t))

Edge cases:
- All-up window (loss == 0 and gain > 0) → RSI = 100.0 (overrides the NaN).
- Flat window (gain == 0 and loss == 0) → RSI stays NaN (no signal).
- The first valid RSI is 7 trading days after the panel start
  (`first_sig = rsi.dropna().index[0]`).

**Step 2 — cross detection (strict, on the raw daily series):**

crossed_down(t) = (RSI(t−1) ≥ 40) AND (RSI(t) < 40)   # enter trigger
crossed_up(t)   = (RSI(t−1) ≤ 50) AND (RSI(t) > 50)   # exit trigger

NaN RSI values make both crosses False.

**Step 3 — state machine (iterated chronologically over the panel):**

in_pos starts False. For each day d in order:
- if crossed_down(d): in_pos = True  (fires even if already long — no-op)
- elif crossed_up(d): if in_pos: n_roundtrips += 1; in_pos = False
- long(d) = in_pos

So: **enter long on the close where Cutler RSI(7) crosses below 40;
exit to cash on the close where it crosses back above 50.** The 40–50
band is a hold zone — no signal. A cross landing exactly on 40 (entry)
or 50 (exit) does NOT trigger (strict inequality on the arrival side).

## 5. Portfolio construction (per day t)

Binary 100/0 portfolio:

- If long(t): 100% risky asset (QQQ or SPY).
- If flat(t): 100% BIL on dates where BIL has a quote;
  **100% SHY on dates where BIL is NaN** (the fallback branch —
  in the Oct 17, 2026 runner panel, which starts at BIL's inception,
  BIL is always valid, so SHY is never selected).
- Rows before the first valid RSI are discarded
  (`W = W.loc[first_sig:]`); `X_d` is aligned to the same start.

Weight rows always sum to exactly 1.0 (one of the three columns is 1.0).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| RSI exactly 40 on arrival | No entry (needs strictly < 40) |
| RSI exactly 50 on arrival | No exit (needs strictly > 50) |
| 12m-flat window | RSI NaN → no signal that day |
| Entry signal while already long | No-op (stays long; not a new trade) |
| Exit signal while flat | No-op (not counted as a trade) |
| BIL missing | SHY gets 100% |
| `n_trades` | Counts round-trips (exit while long) only |

## 7. Gates/filters

None — no trend filter, no volatility filter, no stop-loss. The flat
default (T-bills) is the only defense; the strategy is either 100% long
the index or 100% in T-bills.

## 8. Warmup, validity, and start of track record

- `min_history_days = 12`; effective warmup = 7 trading days (first valid
  RSI(7)).
- The track record starts at the first valid RSI date. Reference data:
  2007-06-07 (≈ BIL inception 2007-05-30 + 7 trading days).
- **Panel contract:** DEFAULT — the runner trims to the first common-valid
  date. Benign here: the signal needs only 7 trailing trading days, and
  the binding ticker (BIL) has no pre-trim history to destroy. The first
  signal on a trimmed panel is identical to the first signal on the full
  panel.
- Note: the strategy is self-sufficient standalone (loads
  `taa_prices.csv` when S is None) but in the runner it consumes the
  passed panel S as-is (no additional strip inside `run`).

## 9. Rebalance schedule and execution timing

- **Event-driven, daily:** positions change only on cross days; otherwise
  the state persists.
- **Signal → execution:** `run()` returns **decision-date weights** —
  `B.loc[t]` is the position decided at close t. The consumer realizes
  returns as `(B.shift(1) × (X − 1))`, i.e. the signal at close t is held
  during t+1. This is the library's Convention A (one trading-day lag, no
  lookahead). (The file header describes this as "next-open execution";
  the accounting implemented is close-t → held-t+1 via the shift.)
- `res.exposure` = fraction of track-record days long;
  `res.n_trades` = round-trip count.

## 10. Worked example (illustrative, not backtest output)

QQQ closes fall for several days; Cutler RSI(7) prints:

| Day | RSI(t−1) | RSI(t) | Action |
|---|---|---|---|
| Mon | 43.2 | 38.1 | crossed_down (≥40 → <40): **enter 100% QQQ** |
| Tue–Thu | 35–44 | 35–44 | hold (40–50 band, no cross) |
| Fri | 47.5 | 52.3 | crossed_up (≤50 → >50): **exit to 100% BIL** (1 round-trip) |

The Monday-close signal is held starting Tuesday (B.shift(1)); the
Friday-close exit is effective the following Monday.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `cutlerrsi_qqq`: **10.31% CAGR / 0.63 Sharpe / −26.78% MaxDD**
  (2007-06-07 → 2026-10-16).
- `cutlerrsi_spy`: **5.94% CAGR / 0.40 Sharpe / −34.65% MaxDD**
  (2007-06-07 → 2026-10-16).

Article's published QQQ statistics (for context, not matched): 454
trades, 72% win ratio, 0.8% avg gain/trade, 13.4% CAGR, 23% exposure,
−27% MaxDD. The reconstruction reproduces the trade signature (452
trades, 78% win, PF 2.9) but at higher exposure (35%), lower CAGR
(10.24% standalone 1999→2026) and deeper MaxDD (−50.07%) — documented
in the file as consistent with an unknown additional filter or later
sample start in the article.

## 12. Known deviations

1. **Rule set is a reconstruction:** the article's exact lookback and
   thresholds are paywalled; 7/40/50 are the implementer's calibration to
   the article's trade statistics. Do not attribute them to Quantified
   Strategies.
2. **Cash leg:** the article is silent; BIL (SHY fallback) is ours.
3. **Docstring vs code (minor):** the header says "SHY pre-2007-05, 0%
   pre-2002-07". The code sets 100% SHY on every flat day where BIL is
   NaN (no pre-2002 zero branch); economically this is ~flat because
   SHY prices are NaN there and `X_d` is `fillna(1.0)`. No live-run
   impact (runner panel starts 2007-05-30), but a builder reimplementing
   a longer window should decide the pre-BIL cash treatment explicitly.
4. **Tie order:** irrelevant here (binary state machine, no ranking).

## 13. Pseudocode

```
INPUT: daily closes for [risky, BIL, SHY]; keep days with risky quote (drop weekend rows)
delta = close.diff()
gain = delta.where(delta > 0, 0).rolling(7).mean()
loss = (-delta.where(delta < 0, 0)).rolling(7).mean()
RS = gain / loss.replace(0, nan);  RSI = 100 - 100/(1 + RS)
RSI = 100 where (loss == 0 and gain > 0)          # all-up window
first_sig = first index with non-NaN RSI          # ~7 trading days in
in_pos = False; n_roundtrips = 0
for each day d in chronological order:
    if RSI(d-1) >= 40 and RSI(d) < 40:  in_pos = True
    elif RSI(d-1) <= 50 and RSI(d) > 50:
        if in_pos: n_roundtrips += 1
        in_pos = False
    W[d, risky] = 1.0 if in_pos else 0.0
    if not in_pos:
        W[d, BIL] = 1.0 if BIL quote exists else 0.0
        W[d, SHY] = 1.0 if BIL quote missing else 0.0
W = W.loc[first_sig:];  X = pct_change closes + 1 (fillna 1), aligned to first_sig
# consumer: positions B decided at close t are held during t+1 via B.shift(1)
```
