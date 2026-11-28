# Implementation Spec — CAN SLIM (O'Neil)

**File:** `strategy_canslim.py` (class `CanSlim`)
**Source:** William J. O'Neil, "How to Make Money in Stocks", McGraw-Hill
(1988; 4th ed. 2009); IBD RS Rating methodology for the L factor.
**Replication status:** labeled reconstruction (NOT a verified replication —
O'Neil never published a composite backtest series for CAN SLIM; validation
is vs benchmarks, reported honestly as such).
**Spec scope:** the `CanSlim` class and all 3 modes. `MODE_REGISTRY` maps
each mode name to the `CanSlim` class (filled after the class definition);
`MODE_PARAMS` holds the per-mode configs.

## 1. Modes

| Mode | Universe | M market gate | Notes |
|---|---|---|---|
| `canslim` | PIT S&P 500 | Yes (cash when gate fails) | Full C/A/N/S/L screen + gate |
| `canslim_nogate` | PIT S&P 500 | No (always invested) | Isolates the M gate's contribution |
| `canslim_sm` | PIT S&P SmallCap 600 | Yes | More faithful to O'Neil's small/mid-cap hunting ground |

Constants: `GAMMA = 0.0002` (2 bps half-turnover cost), `TOP_N = 25`,
`RS_PCT = 80`, `M_BREADTH = 0.55`. `from_registry` lowercases the key and
raises `ValueError` on unknown modes.

## 2. Universe (exact tickers and roles)

- **Screened universe is dynamic (PIT):** members come from
  `data/investable_universe.py` `members_on(universe, date)` — point-in-time
  S&P 500 (`sp500`) or S&P SmallCap 600 (`sp600`) membership. A candidate
  must be a PIT member AND have a price column AND a fundamentals column.
- **Price/volume data:** self-loaded OHLCV parquet —
  `data/sp500_ohlcv.parquet` (786 names from 2015) or
  `data/sp600_ohlcv.parquet`.
- **Fundamentals:** self-loaded `data/fundamentals_ttm_pit.parquet`
  (quarterly PIT panel: `eps_q`, `eps_ttm`, `ni_ttm`, `equity`; at month-end
  T only fundamentals with acceptedDate ≤ T are visible).
- **Cash role (Nov 20, 2026, library cash principle):** `BIL` is the
  cash leg (`_TICKERS["cash"]`, returned by `required_tickers()`).
  BIL daily returns are loaded from the shared `taa_prices.csv` panel
  via `ensure_cache` (`load_bil_returns`, raises loudly if missing)
  and credited to the uninvested remainder: in the honest engine the
  cash held at the previous close earns the full day's BIL return in
  the overnight step (and 1.0 intraday), and B/X carry an explicit
  `BIL` column (`B["BIL"] = 1 − stock weights`, `X["BIL"] = 1 +
  r_bil`). The strict 6/6 screen passes in only 3 of 142 months, so
  the strategy sits in cash ~96% of days (mean BIL weight 96.44%) —
  the cash leg is most of this strategy's return. Before Nov 20, 2026
  cash earned 0% by construction (T-bill yield omitted, conservative
  by design); the O'Neil book specifies no cash yield and publishes
  no composite backtest, so there is no paper-zero to preserve.
- Survivorship note (file docstring): delisted ever-members missing from
  history cannot be traded — measured CAGRs are UPPER BOUNDS.

## 3. Data inputs and point-in-time timing

- **Closes/opens/volumes:** daily, from the self-loaded OHLCV parquet.
- **Signal calendar:** `trading_calendar.month_end(closes, "last")` — actual
  last trading day of each month.
- **Derived month-end series:** 12-1 momentum
  (`closes_m.shift(1)/closes_m.shift(12) − 1`); 52-week high (rolling-252
  max, `min_periods=200`); 20-day / 50-day average volume; 200-day MA.
- **Fundamentals timing:** `eps_q`/`eps_ttm`/`ni_ttm`/`equity` reindexed to
  month-ends; the "12-month lag" for quarterly EPS YoY is a positional
  12-month lag (`months[i−12]`), approximating the 4-quarter lag and robust
  to leap-year Feb anchors.
- **PIT discipline:** at month-end T, only PIT members as of T, prices ≤ T,
  volumes ≤ T, and fundamentals with acceptedDate ≤ T are used.

## 4. Signal computation (per signal date T = month-end)

Loop `i` from 36 to `len(months)−1` (36 months of history required for the
A-factor 3-year lookback). `T = months[i]`; `T12/T24/T36 = months[i−12/−24/−36]`:

1. **M gate** (skipped for `canslim_nogate`): breadth =
   `mean(closes_m[T, members] > ma200[T, members])`; gate passes iff
   breadth ≥ 0.55. If it fails, the month is cash (B row stays 0) and the
   screen is skipped. (Recorded in `self._gate`.)
2. **C — current earnings:** `q=eps_q[T]`, `q4=eps_q[T12]`, `q8=eps_q[T24]`;
   `g_now = q/q4 − 1`, `g_prev = q4/q8 − 1`. Pass iff `q4 > 0`
   AND `g_now ≥ 0.25` AND (`g_now ≥ g_prev` OR NOT(`q8` valid AND `q8 > 0`)).
3. **A — annual earnings:** `e0…e3 = eps_ttm` at T, T12, T24, T36. Pass iff
   all four > 0 AND `e0/e1−1 ≥ 0.25` AND `e1/e2−1 ≥ 0.25` AND
   `e2/e3−1 ≥ 0.25`. **A2 — ROE:** `ni_ttm[T]/equity[T] ≥ 0.17` AND
   `equity[T] > 0` (the positivity check prevents a negative/negative ratio
   from faking a pass).
4. **N — new high:** `closes_m[T] ≥ 0.85 × hi52[T]` (within 15% of the
   52-week high).
5. **S — supply/demand:** `v20[T] ≥ v50[T]` AND `v50[T] > 0`.
6. **L — leader:** 12-1 momentum at T ≥ the 80th percentile of 12-1
   momentum across PIT members at T (IBD RS-rating proxy).
7. **I — institutional sponsorship:** NOT AVAILABLE in the data; omitted
   (documented).
8. **Selection:** candidates passing ALL six factors → rank by 12-1
   momentum descending → top 25 → equal weight `1/len(ranked)` (fewer than
   25 if fewer pass). Empty pass set → cash (B row 0), never forced picks.
   NaN factor values are treated as fail (`fillna(False)`).

## 5. Portfolio construction (per signal date T)

- Pass-all screen → top-25 by 12-1 momentum → equal weight; or 100% cash
  (BIL return) when the M gate fails or nothing passes.
- Cash here means zero weight on all screened names; the uninvested
  remainder is an explicit BIL position in B and X (Nov 20, 2026).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| L-factor cutoff | `mr >= mr.quantile(0.80)` — inclusive; ties at the percentile pass |
| Top-25 ranking ties | `sort_values(ascending=False)` — pandas default (quicksort, not guaranteed stable); ties broken arbitrarily within equal momentum |
| M-gate cutoff | Inclusive `>= 0.55` |
| N-factor cutoff | Inclusive `>= 0.85 × hi52` |
| NaN inputs | Any NaN factor → fail (conservative) |
| Fewer than 25 passers | Equal-weight over however many passed (`1/len`) |

## 7. Gates/filters

- **M (market direction):** breadth gate (§4.1); `canslim`/`canslim_sm`
  only. This is the strategy's crash protection; it is coincident, not
  predictive.
- **The screen itself** is a six-way veto (consensus screen, not a ranking
  model).

## 8. Warmup, validity, and start of track record

- **Warmup:** 36 month-ends of history (A-factor 3-year EPS lookback);
  the loop starts at `months[36]`. Additionally 252 trading days for the
  52-week high (`min_periods=200`) and 200 days for the 200-day MA gate.
- **Track record:** `_run_open` executes signals at the next trading day's
  open (see §9) and trims the equity/turnover series to the first day a
  position was actually held.
- **Panel contract:** SELF-LOADING EXEMPT — the runner's panel is ignored
  (`run(S=None)` self-loads the OHLCV parquet, the PIT fundamentals panel,
  and PIT membership). The runner must NOT pre-trim meaningfully: the
  strategy manages its own PIT universes. `required_tickers()` returns
  `["BIL"]` only so the runner hands it a non-empty panel. No code
  follow-up needed.
- **Anomaly (flagged, needs review):** the Oct-17 runner reports
  `canslim_sm` as a flat 0.00% line (no positions, 2019-01-02 →
  2026-10-09) while the Oct-12 standalone validation
  (`data/canslim_validation_20261012.csv`) shows it trading (8.48% CAGR
  from 2024-01-02, 2.17× turnover). That canslim_sm discrepancy is a
  separate quarantined-mode issue, NOT the execution-path one below.
- **Resolved (Nov 14, 2026; #100 Pattern-A):** the gated/ungated S&P 500
  modes no longer differ between paths — the runner now reproduces the
  honest next-open equity_net exactly (fill-aware X; see §9), both
  +1.24%/+0.22/−14.14% on the Nov 20, 2026 run (post-BIL cash leg; see
  §11). Before the cash-leg change they were −1.36%/−0.30/−22.19% on
  the Nov 11 run. The Oct-12 standalone figures (+3.55%/+7.96%) are
  superseded: they predate the month-end-label fixes (b66b160b,
  fdfc718c), which shifted trade dates and moved the first B_m row from
  2019-04 to 2019-11. The M gate made no difference over this window.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Signals computed at month-end T.
- **Execution (standalone `_run_open`):** honest next-open — the signal at
  T is traded at the NEXT trading day's open (`searchsorted(T, side="right")`).
  Overnight the old position earns open/prev-close; at the open the book is
  rebalanced to the new weights paying `GAMMA × turnover` (turnover =
  `|w − b_open|₁ / 2`); intraday the new position earns close/open.
  Positions are drift-adjusted (buy-and-hold within the day).
- **Execution-path discrepancy — RESOLVED Nov 14, 2026 (#100
  Pattern-A):** `res.B`/`res.X` now carry a fill-aware X: each day's
  X_d encodes the exact honest next-open daily return uniformly, so the
  runner's `(B.shift(1)*(X-1))` recomputation reproduces the standalone
  T+1-open equity_net to machine precision (verified: runner
  +1.24%/+0.22/−14.14% == equity_net for both live modes, Nov 20, 2026).
  The stock columns encode R minus the BIL leg's contribution
  (`(R − cash_w × r_bil)/w_sum`); the BIL column carries `1 + r_bil`, so
  all-cash days reproduce exactly (n_cash_mismatch = 0). The
  all-zero (trade-to-cash) month-end row in B_d is delayed by one day
  so the trade-day return has weights to attach to. Before the fix the
  runner effectively executed at T+1's close and reported
  −1.22%/−0.29/−22.59%.
- **Costs:** 2 bps half-turnover on every rebalance, both paths.

## 10. Worked example (illustrative)

At month-end T (universe: PIT S&P 500, 500 members), the M gate: 310 of 500
members above their 200-day MA = 62% ≥ 55% → gate passes. The screen:
38 members pass all six factors (C/A/N/S/L + ROE). Rank by 12-1 momentum,
take the top 25, weight 1/25 = 4% each. Traded at the next trading day's
open (standalone) — turnover ≈ 100% of the book if the prior month held a
disjoint set, costing 2 bps × 1.0. If instead only 200 members were above
their 200-day MA (40% < 55%), the month is 100% cash earning the BIL
return.

## 11. Reference results (for validation, not for fitting)

Nov 20, 2026 single-strategy runner trial (`data/final_summary_report.filtered.csv`,
0 omitted, Nov-20 panel) after the cash-leg change — runner path == honest
T+1-open execution (see §9). The strict screen passes in only 3 of 142
months, so mean BIL weight is 96.44% and the cash leg dominates the result:

| Mode | Start | End | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `canslim` | 2019-11-01 | 2026-10-09 | +1.24% | +0.22 | −14.14% |
| `canslim_nogate` | 2019-11-01 | 2026-10-09 | +1.24% | +0.22 | −14.14% |
| `canslim_sm` | 2019-01-02 | 2026-10-09 | 0.00% | 0.00 | 0.00% |

Before the cash-leg change (Nov 11, 2026 full-library run, cash at 0%):
both live modes −1.36% / −0.30 / −22.19%. The +2.60pp CAGR swing is the
T-bill yield on a ~96% cash sleeve. Standalone reproduces the runner
MaxDD exactly (−14.1425%) with a +0.000% final-equity gap. Drawdown
episodes (measured Nov 20, 2026): Mar 2025 −14.14% (peak 2025-02-28 →
trough 2025-03-13, not recovered as of 2026-10-09); Feb 2020 −11.27%
(peak 2020-02-19 → trough 2020-02-27, recovered 2024-09-06 via T-bill
accrual in cash years). The strategy exited Mar 2, 2020, before the
March COVID crash.

Standalone validation for comparison (`data/canslim_validation_20261012.csv`,
T+1-open execution): canslim +3.55%/0.30/−22.31%,
canslim_nogate +7.96%/0.53/−22.31%, canslim_sm +8.48%/0.53/−23.94% —
those figures are SUPERSEDED (they predate the month-end-label fixes
b66b160b/fdfc718c; re-measured on current code, standalone equity_net is
−1.36% for both live modes, identical to the runner above). The
canslim_sm runner flat-line (0.00%) remains an open quarantined-mode
anomaly — see §8.

## 12. Known deviations from O'Neil

1. **I (institutional sponsorship)** omitted — no fund-ownership data.
2. **N's "new products/management"** omitted — only the new-highs leg.
3. **L:** IBD RS Rating (≥80) → 12-1 momentum ≥ 80th percentile of PIT
   universe.
4. **S:** "increasing volume on advances" → 20-day avg volume ≥ 50-day avg
   volume (mild demand confirmation).
5. **M:** O'Neil follow-through days → 55% breadth-above-200d-MA gate.
6. **Cash earns the 3-month T-bill rate via BIL** (Nov 20, 2026, library
   cash principle) — the book specifies no cash yield and publishes no
   composite backtest, so there is no paper-zero to preserve. Before
   Nov 20, 2026 cash earned 0% (T-bill yield omitted, conservative).
7. **Universe:** PIT S&P 500 (large-cap) vs O'Neil's all-cap growth hunting
   ground (`canslim_sm` on PIT SmallCap 600 is the more faithful variant).
8. **A:** "annual EPS +25% each of last 3 years" → TTM diluted EPS +25% YoY
   in each of last 3 years, all positive; ROE ≥ 17%.
9. **Costs:** 2 bps half-turnover (not in the book).

## 13. Pseudocode

```
INPUT: mode (universe sp500|sp600, use_m_gate); gamma=0.0002
closes, opens, volumes = load_ohlcv(universe)      # self-loaded parquet
fund = {eps_q, eps_ttm, ni_ttm, equity}             # PIT panel
months = last trading day of each month in closes
closes_m = month_end(closes); mom = closes_m.shift(1)/closes_m.shift(12)-1
hi52 = month_end(rolling(closes,252,min_periods=200).max())
v20, v50 = month_end(rolling(volumes,20/50).mean()); ma200 = month_end(rolling(closes,200).mean())
B_m = zeros(index=months, columns=tickers)
for i in 36 .. len(months)-1:
    T, T12, T24, T36 = months[i], months[i-12], months[i-24], months[i-36]
    members = PIT members_on(universe, T) ∩ closes.columns ∩ fund columns
    if use_m_gate:
        if mean(closes_m[T,members] > ma200[T,members]) < 0.55: continue  # cash
    C = (q4>0) & (q/q4-1 ≥ .25) & ((q/q4-1 ≥ q4/q8-1) | ~(q8 valid & >0))
    A = (e0,e1,e2,e3 > 0) & (e0/e1-1 ≥ .25) & (e1/e2-1 ≥ .25) & (e2/e3-1 ≥ .25)
    ROE = (ni_ttm[T]/equity[T] ≥ .17) & (equity[T] > 0)
    N = closes_m[T] ≥ .85*hi52[T];  S = (v20[T] ≥ v50[T]) & (v50[T] > 0)
    L = mom[T] ≥ quantile(mom[T,members], .80)
    strict = members passing C & A & ROE & N & S & L   # NaN → fail
    if strict: B_m[T, top-25 strict by mom desc] = 1/len(ranked)
# next-open execution (standalone):
for each signal T: trade at next trading day's open; pay gamma*turnover/2-norm
# runner path: B_m ffill'd to daily, B.shift(1) → effective T+1 close
```

## Quarantined modes (Oct 31, 2026)

canslim_sm moved to `research/sandbox/sandbox_strategy_canslim.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
