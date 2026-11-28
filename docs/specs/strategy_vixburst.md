# Implementation Spec — VIX Burst System (Mulvaney-style, long-volatility via VIXY)

**File:** `strategy_vixburst.py` (class `VixBurst`)
**Source:** Concretum Group (Substack), "You Can Trade (Almost) Like Mulvaney"
(2026-05-02); URL: https://concretumgroup.substack.com/p/you-can-trade-almost-like-mulvaney;
saved at `docs/literature/web/vixburst-concretum/paper-page.pdf` (PDF snapshot, 2026-10-17).
**Replication status:** LABELED RECONSTRUCTION (NOT a verified replication).
The article's body is paywalled; only the three-part framework is visible:
(1) a VIX-based signal identifies volatility bursts, (2) position sizing
exploits prolonged weakness, (3) exit criteria capture rebounds. No
thresholds are published. The article's reported 10.8% CAGR net of fees
(2007–2026), active 14% of days, does NOT replicate with a retail VIX ETP.
**Spec scope:** the `VixBurst` implementation and its single registry mode
`vixburst_base`.

## 1. Modes

| Mode | Vol proxy | Signal index | Cash leg | Cash fallback |
|---|---|---|---|---|
| `vixburst_base` | `VIXY` (role `vol`) | `VIX` (role `signal`) | `BIL` (role `cash`) | `SHY` |

Only one mode exists. Mode label: "VIX burst (VIXY, sized)".

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (from `VIXBURST_MODE_REGISTRY["vixburst_base"]["tickers"]`):

| Role | Ticker | Purpose |
|---|---|---|
| `vol` | `VIXY` | long-volatility ETP held during bursts |
| `signal` | `VIX` | VIX spot index — the signal source; NEVER held, and never taken from the Yahoo price panel (loaded from the OHLC parquet instead; deliberately excluded from `required_tickers()`) |
| `cash` | `BIL` | T-bill ETF held when flat |

Constants `CASH, CASH_FALLBACK = "BIL", "SHY"`: `SHY` is the fallback cash
leg on days `BIL` has no price history (BIL launched 2007-05; effectively
irrelevant for the 2011+ live window).

`required_tickers()` returns `[VIXY, BIL, SHY]` — the `signal` ticker is
intentionally absent (it cannot come from the price panel; discovery would
drop it).

## 3. Data inputs and point-in-time timing

- **VIX signal:** `Close_VIX` from the `substack_ohlc.parquet` cache
  (`ensure_cache("substack_ohlc.parquet")`); daily spot-VIX closes.
- **VIXY prices:** `Close_VIXY` from the same parquet cache.
- **Cash prices:** `BIL` / `SHY` columns from `taa_prices.csv`
  (`ensure_cache("taa_prices.csv")`), forward-filled.
- **Trading calendar:** `idx` = intersection of the OHLC index and the
  cash-price index, then filtered to rows with a real VIX quote
  (`valid = vix.notna()`). Non-quote days are dropped from all series.
- **Self-loading:** `run()` ignores its input panel `S` entirely and loads
  the caches above itself (declare via `DATA_SOURCES`: yahoo
  `BIL/SHY/VIXY`, parquet `substack_ohlc.parquet`, csv `taa_prices.csv`).
- **Point-in-time:** all rolling statistics (`rolling(252).quantile`,
  `rolling(63).median`) are computed through day t only, using closes
  through t.

## 4. Signal computation (per trading day t)

Let `vx(t)` be the VIX close on day t.

**Parameters** (module constants, all documented as our defaults — the
article publishes none):

| Parameter | Value | Meaning |
|---|---|---|
| `LOOKBACK` | 252 | trailing window for burst percentiles |
| `BURST_PCT` | 0.90 | burst-regime quantile |
| `FULL_PCT` | 0.95 | full-size quantile |
| `EXIT_MED_N` | 63 | exit-median window |

- `q90(t)` = 90th percentile of VIX over the trailing 252 closes through t.
- `q95(t)` = 95th percentile of VIX over the trailing 252 closes through t.
- `med(t)` = median of VIX over the trailing 63 closes through t.

**Burst state machine** (evaluated in chronological order over the index):

- Entry: if not in a burst and `vx(t) > q90(t)` → enter burst (`in_burst =
  True`); increment `n_bursts`.
- Exit: if in a burst and `vx(t) < med(t)` → exit (`in_burst = False`).
- `vx(t)` is NaN → forced exit (`in_burst = False`). (Unreachable in
  practice: `idx` is pre-filtered to real VIX quotes, so this branch never
  fires; documented as defensive only.)

Comparisons are strict (`>`, `<`); equality with a quantile does not
trigger.

**Sizing while in a burst:**

- `vx(t) > q95(t)` → 100% of book in `VIXY`.
- else (90th–95th band) → 50% in `VIXY`, remainder in cash.
- If `VIXY` has no quote on day t (pre-2011-01-04) → the vol weight is 0
  and the whole book is cash (the loop's `0.5 if vixy.notna() else 0.0`
  term, reinforced by the post-loop `W.loc[~vixy_ok, vol] = 0.0`).
- Not in a burst → 0% vol weight; 100% cash.

The weights in the loop are stored as a 0/0.5/1.0 share of the book in
`VIXY`; the cash share is computed after the loop as `cash_w = 1.0 -
W[vol]`, assigned to `BIL` where its price is valid, else to `SHY`.

## 5. Portfolio construction (per day t)

- **In burst, 95th+:** `W[VIXY] = 1.0`, `W[BIL] = 0.0`.
- **In burst, 90th–95th:** `W[VIXY] = 0.5`, `W[BIL] = 0.5`.
- **Flat:** `W[VIXY] = 0.0`, `W[BIL] = 1.0` (or `W[SHY] = 1.0` if `BIL`
  missing).
- Pre-2011-01-04: bursts, if signaled, earn T-bills (vol weight forced to
  0). The signal quantile warmup starts much earlier (VIX history is long),
  but no VIXY position exists before inception.
- Weights always sum to 1.0 by construction (cash share = 1 − vol share).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Burst entry | Strict `vx > q90`; equality does not enter |
| Full size | Strict `vx > q95`; equality with the 95th quantile → half size |
| Burst exit | Strict `vx < med`; equality holds the burst |
| Pre-2011 VIXY | NaN VIXY quote → 0% vol weight (cash) |
| Cash leg | `BIL` when available, else `SHY` |

## 7. No additional gate

No recession gate, no secondary filter. The only state is `in_burst`.

## 8. Warmup, validity, and start of track record

- Rolling quantiles need 252 observations; the code trims the series to
  `first_sig = q90.dropna().index[0]` (252 trading days of VIX history),
  so the first decision date is ~252 trading days after the start of the
  VIX series. `min_history_days = lookback + 10 = 262`.
- Practical live window: VIXY launched 2011-01-04; the backtest is
  meaningful from 2011-01-04. Before that the book is 100% T-bills
  (burst signals still fire and increment `n_bursts`, but earn cash).
- The standalone `main()` does not trim to the first active day; it
  reports over the full post-warmup index.

## 9. Rebalance schedule and execution timing

- **Frequency:** daily. The decision `B` holds *decision-date* weights
  (recorded at close t, using closes through t).
- **Signal → execution:** the runner's `B.shift(1)` applies a one-day lag —
  the decision at close t earns returns from t+1. `main()` replicates this
  with `rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)`. Convention A
  (no lookahead); the code does NOT pre-shift.
- Between decisions there is no intra-day trading; weights are the
  state-machine output of that day.
- `X_d` = gross daily returns (`pct_change + 1`, NaN→1.0) for `VIXY`,
  `BIL`, `SHY`. The first factor is 1.0.

## 10. Worked example

Suppose on day t: VIX close `vx = 32`, trailing-252d 90th percentile
`q90 = 28`, 95th percentile `q95 = 35`, trailing-63d median `med = 20`.

- Not currently in a burst: `32 > 28` → enter burst, `n_bursts += 1`.
- Sizing: `32 > 35` is false → 50% VIXY, 50% BIL.
- Decision weights recorded at t: `W[VIXY] = 0.5`, `W[BIL] = 0.5`;
  executed from t+1.
- Next day VIX falls to 18: `18 < 20` → exit; book goes 100% BIL from the
  following day.

## 11. Reference results (for validation, not for fitting)

From the SOURCE docstring (standalone `python3 strategy_vixburst.py`,
gross of fees, Convention A t+1, VIXY vehicle):

- `vixburst_base`: **−1.01% CAGR / −0.04 Sharpe / −81.50% MaxDD**,
  active 9.0% of days, 96 bursts (2011-01-04 → 2026-10-14).

DOCUMENTED NEGATIVE: the article's headline (10.8% CAGR net of fees,
2007–2026, active 14%) does not replicate with buy-and-hold VIXY — only
21% of round trips are winners; contango plus spot mean-reversion erase
the edge. Sensitivity runs (Oct 14, 2026): 100%-size-only (no 50% tier)
= −4.88% CAGR; 95th-percentile-only entry = −3.69%; faster 21d-median
exit = −3.93%. The article's vehicle is undisclosed (no retail VIX ETP
existed 2007–2010) — likely synthetic VIX futures or long VIX calls,
not buy-and-hold VIXY.

## 12. Known deviations from the source / assumptions

1. **All parameters are ours** (252d/90th/95th/63d-median, 50%/100%
   sizing): the article publishes no thresholds.
2. **Vehicle:** article window (2007–2026) predates any long-VIX ETP; ours
   uses VIXY from 2011-01-04, gross of fees.
3. **Timing:** daily close signals, next-day execution (the article's
   timing is undisclosed).
4. **Cash:** BIL (SHY pre-2007-05 fallback).

## 13. Pseudocode

```
INPUT: VIX closes vx(t) (parquet), VIXY closes, BIL/SHY closes (CSV)
idx = common trading-day index with real VIX quotes
q90(t)  = quantile(vx, trailing 252, 0.90)   # through t
q95(t)  = quantile(vx, trailing 252, 0.95)   # through t
med(t)  = median(vx, trailing 63)             # through t
in_burst = False; n_bursts = 0
for t in idx from first 252d-warmup date:
    if vx(t) is NaN: in_burst = False                      # unreachable after filter
    elif not in_burst and vx(t) > q90(t): in_burst = True; n_bursts += 1
    elif in_burst and vx(t) < med(t): in_burst = False
    W[t, VIXY] = 0.0
    if in_burst:
        W[t, VIXY] = 1.0 if vx(t) > q95(t) else (0.5 if VIXY quote exists at t else 0.0)
    W[t, VIXY] = 0.0 where VIXY has no quote (pre-2011)
W[t, BIL] = 1 - W[t, VIXY] where BIL valid, else W[t, SHY] = 1 - W[t, VIXY]
# B is decision-date; execution is t+1 via runner's B.shift(1)
portfolio daily return: r(d) = Σ_i B_i(d−1) × (X_i(d) − 1)
```

**CODE QUIRKS (as-is):**
- The `if np.isnan(vx)` branch in the state-machine loop is dead code —
  `idx` is pre-filtered to `vix.notna()`, so `vx` is never NaN there.
- The sizing ternary's `else 0.0` (no VIXY quote) and the post-loop
  `W.loc[~vixy_ok, vol] = 0.0` are redundant with each other; both enforce
  pre-2011 cash fallback.
- `run()` ignores its input panel `S` entirely (self-loads caches).
