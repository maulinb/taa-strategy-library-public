# Implementation Spec — Donchian Breakout, Multi-Asset (Quantified Strategies)

**File:** `strategy_donchian_ma.py` (class `DonchianMA`)
**Source:** Quantified Strategies (Substack), "Donchian Breakout Strategy"
(2026-08-10); URL https://quantifiedstrategies.substack.com/p/donchian-breakout-strategy;
saved PDF `docs/literature/web/donchian-quantifiedstrategies/paper-page.pdf`
(2026-10-17).
**Replication status:** LABELED RECONSTRUCTION (not "verified replication").
The article's exact channel parameters and portfolio rules sit behind a
paywall; the article reports only backtest statistics (78 trades, 51% win
ratio, profit factor 2.7, 7.5% CAGR, 72% exposure, −18% MaxDD, from 2004,
monthly bars) on SPY/EFA/EEM/GLD/TLT/DBC.
**Spec scope:** the `DonchianMA` implementation and its 2 registry modes.
(Deliberately separate from `strategy_donchian.py`, the single-asset Turtle
system with N-based pyramiding.)

## 1. Modes

| Mode | 200-day SMA gate | Entry / Exit | Weighting |
|---|---|---|---|
| `donchian_ma_base` | No | 55-day high breakout entry / 20-day low exit | Equal-weight across assets currently in a breakout |
| `donchian_ma_filtered` | Yes (enter only if close > 200-day SMA) | 55-day / 20-day | Equal-weight across assets currently in a breakout |

Both modes share universe, breakout mechanics, and cash handling; they
differ only in the 200-day SMA entry filter. Parameters per mode:

| Mode | `filtered` | `entry_n` | `exit_n` | `filter_n` |
|---|---|---|---|---|
| `donchian_ma_base` | False | 55 | 20 | 200 |
| `donchian_ma_filtered` | True | 55 | 20 | 200 |

## 2. Universe (exact tickers and roles)

**Universe (6 ETFs):** `SPY, EFA, EEM, GLD, TLT, DBC` (US / foreign /
emerging equities, gold, long Treasuries, commodities).
**Cash leg:** `BIL`, with fallback to `SHY` on dates where BIL has no data
(pre-2007-05). Both modes' registry entries carry
`{"universe": [...], "cash": "BIL"}`. `required_tickers()` returns the
universe + BIL + SHY.

## 3. Data inputs and point-in-time timing

- **OHLC:** `data/substack_ohlc.parquet` (yfinance, adjusted), columns
  `High_<t>`, `Low_<t>`, `Close_<t>` per ticker. Self-loaded by the
  strategy (cached in-process).
- **Cash prices:** `data/taa_prices.csv` columns BIL and SHY, forward-filled.
- **Signal calendar:** daily. The breakout channel uses the PRIOR N days
  only: `up = high.shift(1).rolling(55).max()`,
  `dn = low.shift(1).rolling(20).min()` — today's bar is never in today's
  channel (no lookahead). The 200-day SMA (filtered mode) likewise uses
  `close.shift(1).rolling(200).mean()`.
- **Runner panel:** `run()` ignores its panel argument entirely; the
  strategy operates on its self-loaded OHLC/cash frames over their
  intersection index.

## 4. Signal computation (per asset, per day t)

State machine per asset (`in_pos` boolean, carried forward):

1. If `up`, `dn`, or `close` is NaN at t → not in position, `in_pos = False`.
2. If not in position and `close_t > up_t` → enter. In filtered mode the
   entry additionally requires `close_t > sma200_t` (strict `>`; `c <= sma`
   skips the entry and the day stays flat — the SMA is NOT re-checked as
   an exit condition).
3. If in position and `close_t < dn_t` → exit to flat.
4. Otherwise hold the prior state.

Note the asymmetry (by design): entries need a 55-day high breakout;
exits fire on a 20-day low breakdown. There are no stops and no
pyramiding — the position is binary per asset.

## 5. Portfolio construction (per day t)

- **Decision-date weights:** equal-weight across the assets currently in a
  breakout: `W[t, asset] = 1 / n_long(t)` for assets with `long = True`,
  0 otherwise. If no asset is in a breakout, all asset weights are 0.
- **Cash:** `cash_w = 1 − Σ W[universe]`; assigned to BIL on dates BIL has
  data, else to SHY. (So the portfolio is always fully invested in
  {breakout assets, BIL/SHY}.)
- **Track record:** trimmed to start at the first day any asset is in a
  breakout position (`first_sig = long.index[long.any(axis=1)].min()`,
  then `W = W.loc[first_sig:]`); no weights are emitted before that.
  This is later than (or equal to) the first day any channel is
  computable.
- `X_d` carries daily gross factors per column (universe + BIL + SHY) for
  the runner's return accounting. Diagnostics: `res.exposure` (fraction of
  days with any breakout position) and `res.n_trips` (total round trips).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Breakout entry | Strict `close >` prior 55-day highest high (equality = no entry) |
| Breakout exit | Strict `close <` prior 20-day lowest low (equality = no exit) |
| 200-day SMA filter | Entry requires strict `close >` SMA; `close ≤ SMA` skips the entry for that day |
| Equal weight | `1 / n_long(t)`; each day's n is that day's active-breakout count (no smoothing) |

## 7. Cash fallback (BIL → SHY)

BIL starts 2007-05-30; before that the uninvested remainder goes to SHY
(starts 2002-07-30). The fallback is per-date: `W.loc[cash_ok, BIL] =
cash_w` where BIL has data, else `W.loc[~cash_ok, SHY] = cash_w`. This is a
documented construction choice, not from the article.

## 8. Warmup, validity, and start of track record

- **Warmup is data-relative:** the 55-day entry channel needs 55 prior
  trading days; the 200-day SMA needs 200. Signals begin once the first
  channel is computable (~55 trading days into the OHLC history).
- The track record starts at the first computable signal date; SPY history
  begins 1993-06, so the first signals form in August 1993.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The strategy **ignores the runner's panel entirely** (self-loads
  `substack_ohlc.parquet` and `taa_prices.csv`) and computes breakouts on
  its own full data, so the runner's pre-trim cannot touch its signals.
  Not a pre-trim candidate (pretrim_analysis.md bucket (a): self-loading).
- `min_history_days = max(entry_n, filter_n) + 5 = 205` (base Algo
  metadata; the run path enforces its own warmup).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. Each day's weights are the binary
  breakout states for that day; the portfolio rebalances whenever the
  active-breakout set changes.
- **Signal → execution:** weights are decision-date weights; the runner's
  `B.shift(1)` applies the one-day execution lag (next-day execution).
  No lookahead: today's channel excludes today's bar.
- **Costs:** none modeled (no commissions/slippage; round-trip counts are
  reported as a diagnostic).

## 10. Worked example

SPY, day t: prior 55-day highest high (through t−1) = $648.20; prior
20-day lowest low = $620.10; close_t = $650.00.

- Base mode: $650.00 > $648.20 → enter long. If SPY is the only asset in
  a breakout, W[t, SPY] = 1.0, cash 0.
- Filtered mode: additionally require close_t > 200-day SMA (computed
  through t−1). If close_t = $650 and SMA = $655 → entry skipped, flat.
- Later: close falls to $618.50 < $620.10 → exit to flat; the 1.0 weight
  moves to BIL (or SHY pre-2007-05).

## 11. Reference results (for validation, not for fitting)

From the Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `donchian_ma_base`: **8.01% CAGR / 0.65 Sharpe / −38.17% MaxDD**
  (1993-08-17 → 2026-10-14).
- `donchian_ma_filtered`: **7.93% CAGR / 0.65 Sharpe / −32.52% MaxDD**
  (1993-08-17 → 2026-10-14).

The article's window (from 2004-01-01) is not the library's reference;
per the file's own validation on the article's window: base 10.16%/0.77/
−18.87%, filtered 9.57%/0.73/−17.88% vs the article's 7.5% CAGR / −18%
MaxDD — MaxDD matches almost exactly; the CAGR runs ~2–2.5pp higher,
consistent with an undisclosed slower parameter set, costs, or execution
convention on the article's side. The article's round-trip count (78)
vs ours (317 base) implies their channel is slower than our 55d/20d —
documented, not tuned.

## 12. Known deviations from the source

1. **Parameters are ours:** 55d entry / 20d exit / 200d filter are
   documented defaults — the article's parameters are unpublished
   (paywalled).
2. **Weighting is ours:** equal-weight across breakout assets; the
   article's weighting is undisclosed.
3. **Cash handling is ours:** uninvested remainder in BIL (SHY
   pre-2007-05); the article does not disclose its cash rule.
4. **Exposure:** our 72%-style economics are emergent, not calibrated to
   the article's 72% exposure figure.

## 13. Pseudocode

```
INPUT: OHLC parquet (High_/Low_/Close_ per ticker), cash CSV (BIL, SHY)
idx = OHLC.index ∩ cash.index (sorted)
for each ticker t in universe:
    up = High_t.shift(1).rolling(55).max()     # no lookahead
    dn = Low_t.shift(1).rolling(20).min()
    sma = Close_t.shift(1).rolling(200).mean()  # filtered mode only
    in_pos = False
    for each day i in idx:
        if NaN(up/dn/close): in_pos = False; continue
        if not in_pos and close > up:
            if filtered and close <= sma: continue   # stays flat
            in_pos = True
        elif in_pos and close < dn:
            in_pos = False
        long[t, i] = in_pos
n_long = long.sum(axis=1)
W[universe] = long / n_long   (0 where n_long == 0)
cash_w = 1 - W[universe].sum(axis=1)
W[BIL]  = cash_w where BIL valid
W[SHY]  = cash_w where BIL missing
trim W to first day any asset is in a breakout position (first_sig = long.index[long.any(axis=1)].min())
weights are decision-date (runner applies the 1-day execution lag)
```
