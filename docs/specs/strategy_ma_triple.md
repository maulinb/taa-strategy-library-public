# Implementation Spec — Triple SMA Crossover Systems

**File:** `strategy_ma_triple.py` (class `TripleSMA`)
**Source:** TEXTBOOK — John J. Murphy, "Technical Analysis of the
Financial Markets" (1999), ch. 9 on moving averages: the classic
triple-crossover method uses three SMAs (e.g. 4/9/18 days) where a buy
signal requires price > fast SMA, fast > middle, middle > slow.
**Replication status:** LABELED RECONSTRUCTION / textbook spec —
do-not-attribute. Murphy describes the method and its logic, not a coded
rule set or a backtest; there are no published performance figures to
validate against. The graduated votes/3 weighting is our extension (in
the spirit of `strategy_mavote.py`'s graduation).
**Spec scope:** all registry modes (`triple_5_10_20`, `triple_10_20_50`,
`triple_20_50_200`, `triple_binary`) plus the `_ext` mode
(`triple_10_20_50_ext`, Nov 25, 2026, batch D2). Paper-map rows 777–780
cover the four original modes; the `_ext` mode has its own map row.

## 1. Modes

| Mode | Windows | `graduated` | Rule |
|---|---|---|---|
| `triple_5_10_20` | (5, 10, 20) | True | votes = (price>SMA5, SMA5>SMA10, SMA10>SMA20); equity = votes/3, rest BIL |
| `triple_10_20_50` | (10, 20, 50) | True | votes = (price>SMA10, SMA10>SMA20, SMA20>SMA50); equity = votes/3, rest BIL |
| `triple_20_50_200` | (20, 50, 200) | True | votes = (price>SMA20, SMA20>SMA50, SMA50>SMA200); equity = votes/3, rest BIL |
| `triple_binary` | (10, 20, 50) | False | Same 10/20/50 votes; ≥2 votes → 100% SPY, <2 votes → 100% BIL (control: isolates the value of graduation) |
| `triple_10_20_50_ext` | (10, 20, 50) | True | Same 10/20/50 votes; equity = votes/3, rest TBILL (DTB3-accrued) |

Strict `>` for a bullish vote (ties count bearish). All modes share the
same ticker roles (`equity=SPY`, `cash=BIL` or `TBILL` for the `_ext`).

## 2. Universe (exact tickers and roles)

All registry entries carry `tickers = {"equity": "SPY", "cash": "BIL"}`
except `triple_10_20_50_ext`, which carries
`{"equity": "SPY", "cash": "TBILL"}`:
- `equity` → SPY
- `cash` → BIL (originals) / TBILL (the `_ext` mode — synthetic
  DTB3-accrued T-bill series, built in `run()` from FRED DTB3; same
  construction as `strategy_shu_jump.py`)

**FRED inputs:** the `_ext` mode declares `"fred": ["DTB3"]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for SPY and BIL (originals);
  SPY + synthetic TBILL (the `_ext` mode). TBILL is injected into a copy
  of the handed panel inside `run()` (and inside `run_daily_direct` on
  the standalone `main()` path) before any strip/select, so the panel
  trim never binds on BIL 2007.
- All SMAs are causal rolling means on daily closes; the signal on
  daily close t is applied next trading day via one shift (the runner
  applies the single execution shift `B.shift(1)`; the file's own
  internal `w.shift(1)` was removed in the Oct 2026 execution-timing
  fix because it delayed every daily signal by one extra day).
- No lookahead: every vote uses data ≤ t.

## 4. Signal computation (per day t)

For windows (f, m, s) and closes `px`:
- `sma_f = px.rolling(f).mean()`, `sma_m`, `sma_s` likewise.
- `v1 = px > sma_f`; `v2 = sma_f > sma_m`; `v3 = sma_m > sma_s`
  (strict `>`, ties bearish).
- `votes = v1 + v2 + v3` (0–3).
- Graduated modes: `w_eq = votes / 3`, `w_cash = 1 − w_eq`.
- `triple_binary`: `w_eq = 1.0 if votes >= 2 else 0.0`.

## 5. Portfolio construction

- Two legs only: SPY and the cash leg (BIL or TBILL). Weights always
  sum to 1.0.
- Graduated modes de-risk progressively as the stack peels off
  top-down (price first, then the fast SMA, then the middle) instead of
  waiting for one late crossover.
- No leverage, no shorting, no other holdings.

## 6. Tie-breaking and comparison-edge summary (normative)

- Ties (`price == SMA`, `SMA_f == SMA_m`, `SMA_m == SMA_s`) count
  bearish (strict `>`). Exact ties are measure-zero on real closes, so
  this is a convention, not a fitted choice.
- The binary control exists to isolate graduation's value: same votes,
  same windows, binary instead of graduated weights.

## 7. Warmup, validity, and start of track record

- Each mode is trimmed before its first valid signal (longest SMA of
  the mode): 20 / 50 / 200 trading days respectively.
- Measured graded starts (trial-2 FILE_FILTER run, end 2026-11-23):
  `triple_10_20_50_ext` starts 1993-04-08 (first month-end after the
  50-day warmup on the SPY 1993-01-29 panel start). The originals are
  trimmed to BIL inception (2007-05-30) by the runner's panel scope.
- The 20/50/200 mode's 200-day warmup starts it 2008-03-14, which
  flatters its MaxDD vs modes that traded the early GFC.

## 8. Rebalance schedule and execution timing

- Daily signals, sampled at the daily close; the position decided at
  close t applies from the next trading day (runner's `B.shift(1)`).
- No month-end sampling: this is a daily system (unlike the monthly
  modes in the library).

## 9. Costs

- No explicit transaction costs, fees, or slippage in the backtest.
  The cash leg earns the DTB3-accrued rate (`_ext`) or the BIL fund
  return (originals); the ~0.11–0.13pp/yr gap between them is the BIL
  fund's expense ratio, not a cost added by the strategy.

## 10. Panel contract

- The runner's `_prepare_panel_for_mode` trims on the declared
  universe (`SPY` + cash leg). For the `_ext` mode, TBILL is injected
  inside `run()` before any strip, so the trim binds on SPY only
  (1993-01-29).
- `run_daily_direct` also injects TBILL when called standalone
  (`main()` path, `prices_daily=None`).

## 11. Reference results (for validation, not for fitting)

Standalone validation 2026-10-12 (canonical price cache, SPY/BIL
through 2026-10-12):
- `triple_5_10_20`: **2.76% / 0.28 / −40.23%** (2007-06-27 →)
- `triple_10_20_50`: **5.83% / 0.59 / −30.10%** (2007-08-09 →)
- `triple_20_50_200`: **7.72% / 0.75 / −16.90%** (2008-03-14 →)
- `triple_binary`: **5.36% / 0.47 / −36.80%** (2007-08-09 →)
- SPY buy-hold: 10.90% / 0.55 / −55.19% from 2007-06-27.

Library runner, attempt-39 (total-return legs, end 2026-11-23):
- `triple_10_20_50`: **6.03% / 0.6217 / −29.45% (daily) / −28.36%
  (monthly)**.

Trial-2 FILE_FILTER run (total-return legs, end 2026-11-23):
- `triple_10_20_50_ext`: **5.85% / 0.6144 / −29.41% (daily) /
  −28.50% (monthly)**, window 1993-04-08 → 2026-11-23.
- Overlap vs original (2007-05-30 → 2026-11-23): **+0.03pp CAGR**.
  No discrepancy.

The fast 5/10/20 triple does NOT work — 2.76% CAGR at −40.23% MaxDD
is a failed configuration on SPY daily data, kept as a documented
negative. The speed/noise trade-off is monotonic: 20/50/200 beats
10/20/50 beats 5/10/20.

## 12. Known deviations from the source

- N/A — textbook spec, not a replication. The graduated votes/3
  weighting is our extension (in the spirit of `strategy_mavote.py`).
- Oct 2026 execution-timing fix: removed the internal `w.shift(1)` —
  the repo runner already applies the single execution shift, so the
  extra shift was delaying every daily signal by one day.
- `_ext` mode (Nov 25, 2026, batch D2): the held BIL cash leg is the
  synthetic DTB3-accrued TBILL series, not the BIL fund. Votes and
  graduation are identical to `triple_10_20_50`; measured overlap cost
  +0.03pp CAGR; no KNOWN DISCREPANCY.

## 13. Pseudocode

```
for each day t:
    sma_f = mean(px[t-f+1 .. t]); sma_m = mean(px[t-m+1 .. t]); sma_s = mean(px[t-s+1 .. t])
    v1 = px[t] > sma_f; v2 = sma_f > sma_m; v3 = sma_m > sma_s
    votes = v1 + v2 + v3
    if graduated: w_eq = votes / 3
    else:         w_eq = 1.0 if votes >= 2 else 0.0
    w_cash = 1 - w_eq
    B[t] = {equity: w_eq, cash: w_cash}   # applied next trading day
```

## _ext modes (Nov 25, 2026 — low-drawdown batch D2)

Held BIL cash legs are replaced by the synthetic DTB3-accrued T-bill series
(`TBILL`, built from FRED DTB3 via `load_fred_with_fallback(force_local=True)`,
monthly rate DTB3%/12 spread geometrically across trading days, PIT-fixed;
same construction as `strategy_shu_jump.py`). Signals, thresholds and
allocations are identical to the originals; the only changes are the cash
leg (and, where noted, same-index fund swaps). Originals untouched.
All figures are total-return legs from the trial-2 FILE_FILTER grading run
(end 2026-11-23); overlap is the overlap-window (original's window) CAGR
difference vs the original's throttled runner figure.

| Mode | Window | CAGR / Sharpe / MaxDD-d | Overlap dCAGR | Notes |
|---|---|---|---|---|
| `triple_10_20_50_ext` | 1993-04-08->2026-11-23 | 5.85% / 0.6144 / -29.41% | +0.03pp | No discrepancy. |
