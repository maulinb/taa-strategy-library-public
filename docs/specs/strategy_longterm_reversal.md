# Implementation Spec — Long-Term Reversal (De Bondt & Thaler 1985)

**File:** `strategy_longterm_reversal.py` (class `LongTermReversal`)
**Source:** Werner F.M. De Bondt & Richard Thaler (1985), "Does the Stock
Market Overreact?", Journal of Finance, Vol. 40, No. 3, pp. 793–805.
**Replication status:** labeled reconstruction with a documented
survivorship caveat (see §11/§12 — load-bearing). The paper's
formation/holding structure is followed exactly; the investable
annual-reform mode is the builder's adaptation.
**Spec scope:** all three modes in `MODE_REGISTRY`. `PIT_MANAGED_UNIVERSE =
True` — the strategy loads its own panel; the runner supplies a minimal
frame.

## 1. Modes

| Mode | Formation | Holding | Reform | Direction | Description |
|---|---|---|---|---|---|
| `ltr_losers_36h` | 36m | 36m | Every 3rd December (non-overlapping cohorts) | Long losers | Paper-faithful |
| `ltr_losers` | 36m | 12m | Every December (overlapping) | Long losers | Investable adaptation |
| `ltr_ls` | 36m | 12m | Every December (overlapping) | Long losers / short winners | Long-short spread (paper's winner-minus-loser framing) |

## 2. Universe (exact tickers and roles)

**Ticker roles (identical in all three registry entries):**
- `universe`: `"S&P 500 daily closes (data/sp500_prices.parquet, 1995+;
  current constituents)"`
- `cash`: `"none: fully-invested equity portfolios (no defensive leg in paper)"`

The actual tradables are the columns of `data/sp500_prices.parquet`
(daily closes, 1995+, **current constituents** — see the survivorship
caveat in §11). A formation date requires ≥ 20 valid names; names with any
NaN in the 37-close formation window are excluded from that formation.

## 3. Data inputs and point-in-time timing

- **Prices:** `data/sp500_prices.parquet`, loaded by the strategy itself
  (`load_monthly`; `prices_daily` may be injected). Converted to month-end
  closes via `trading_calendar.month_end(..., "last")`.
- **Formation window (fixed Oct 12, 2026):** 36-month formation = 36 monthly
  returns = `P(t)/P(t−36) − 1`, which needs **37 closes**
  (`me.iloc[loc−36 : loc+1]`). The old code used 36 closes = 35 monthly
  returns — one month short of the paper's window.
- **Formation dates:** December month-ends with ≥ 36 months of history
  (`idx.get_loc(d) >= 36`).
- **Ranking metric:** raw cumulative 36m return (`window.iloc[-1] /
  window.iloc[0] − 1`). The paper ranks on cumulative EXCESS returns vs the
  market; the builder uses raw returns (documented simplification — ranking
  is nearly identical since the market leg is common).
- **Decile:** bottom/top 10% (`DECILE = 0.10`), at least 1 name per side.

## 4. Signal computation (per formation date F, a December month-end)

1. `cum_c = C_c(F) / C_c(F−36m) − 1` for all names with 37 valid closes.
2. Sort ascending; losers = bottom decile, winners = top decile.
3. Positions are booked for the holding window starting the NEXT month
   (`start = loc + 1`): **next-month execution** — the formation month's
   return is not earned.
4. `ltr_losers_36h`: only every 3rd December forms a cohort
   (`fdates[0::3]`); each cohort is held 36 months, non-overlapping.
5. `ltr_losers` / `ltr_ls`: every December forms; held 12 months
   (overlapping cohorts — each December's book replaces the last).

## 5. Position sizing

- `ltr_losers_36h` / `ltr_losers`: equal weight `1/len(losers)` across the
  loser decile; fully invested (no cash leg, no defensive sleeve).
- `ltr_ls`: `+1/len(losers)` on losers, `−1/len(winners)` on winners —
  dollar-neutral long/short.
- Weights are written into the monthly frame for each holding month; the
  track record is trimmed to the first allocation
  (`Bm.iloc[first:]` where the first non-zero row appears).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Decile cutoff ties | `np.argsort` on cumulative returns — lowest index wins the boundary |
| Formation window validity | Names with any NaN in the 37-close window are excluded (that formation) |
| < 20 valid names at formation | Formation skipped (no allocation) |
| Cohort overlap (`ltr_losers`) | Later December overwrites earlier (single active book) |

## 7. Warmup, validity, and start of track record

- The first formation needs 36 months of history; with data from 1995 the
  first December formation is Dec 1998 and the first positions earn from
  Jan 1999.
- `run_monthly_direct` (also served via `run_daily_direct` and `run`) builds
  the monthly weight frame and compounds monthly: `gross = (Bm × r).sum()`.
  **This strategy runs on a MONTHLY engine** — there is no daily
  forward-fill or T+1 shift; execution is next-month by construction
  (`start = loc + 1`).
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel`, but `PIT_MANAGED_UNIVERSE = True` marks it as
  self-loading: it loads `data/sp500_prices.parquet` itself and the runner
  supplies only a minimal frame. The default trim is therefore irrelevant —
  treat as panel-exempt by construction (it was in the exempt set in the
  Oct 18 pre-trim audit). The Oct 12 formation-window fix is the last
  logic change; the panel-contract resolution does not affect it.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** annual (every December; every 3rd December for
  `ltr_losers_36h`). One formation per year; no intra-year trading.
- **Signal → execution:** formation at December close F; positions earn
  from the next month (January). Monthly compounding thereafter.
- The paper's January effect (a large share of loser outperformance lands
  in January — tax-loss rebound + risk repricing) is captured by
  construction.

## 9. Costs

No explicit cost model. Results are gross of transaction costs and fees.

## 10. Worked example

December 2008 formation: 36m cumulative returns rank the S&P 500;
bottom decile (≈50 names, e.g. financials) get 1/50 each from Jan 2009
through Dec 2009 (`ltr_losers`). `ltr_ls` additionally shorts the top
decile (≈50 names) at −1/50 each. `ltr_losers_36h` forms only in Dec 2008,
2011, 2014… with each cohort held 36 months.

## 11. Reference results (for validation, not for fitting)

Paper (1930–1977, CRSP all-stocks): losers beat winners by **24.6% over
the next 3 years**; losers beat the market by **19.6%**.

Our window (1999–2026, S&P 500, **survivorship-biased** — see caveat;
POST-FIX Oct 12, 2026, true 36-month formation window):

- `ltr_losers_36h` (paper-faithful): **20.67% CAGR / 0.95 Sharpe /
  −53.37% MaxDD**
- `ltr_losers` (investable): **22.96% CAGR / 0.95 Sharpe / −56.09% MaxDD**
- `ltr_ls` (long-short spread): **3.58% CAGR / 0.27 Sharpe / −66.45% MaxDD**

DIRECTION validated (losers > winners, LS positive) but MAGNITUDE does not
replicate — the long-short premium is nearly dead on post-2000 large caps,
consistent with the size-effect explanation (the original premium was
concentrated in small-cap losers, largely absent from the S&P 500).

**⚠ SURVIVORSHIP CAVEAT (load-bearing):** `data/sp500_prices.parquet` holds
*current* constituents backfilled — bankrupt/delisted past losers are
missing, which flatters the loser leg (dead stocks can't be bought). Treat
absolute returns as **upper bounds**; the winner-vs-loser SPREAD is the
honest signal. Do not present absolute returns without this caveat; if
PIT/delisted data becomes available, rebuild and re-validate.

**Freshness:** the Oct 12 figures postdate the formation-window fix (the
last logic change) and the strategy is panel-exempt, so the Oct 18
panel-contract resolution does not affect them. Still, re-run before
quoting — the figures predate any post-Oct-12 data vintage.

## 12. Known deviations from the source

1. **S&P 500 large-cap universe**, not the paper's CRSP all-stock universe
   (drives the magnitude gap — size effect).
2. **Deciles**, not fixed 35-stock portfolios (adapts the paper to the
   S&P 500).
3. **`ltr_losers`/`ltr_ls` use overlapping 12m holds** for investability —
   the paper's 36m non-overlapping hold is preserved only in
   `ltr_losers_36h`.
4. **Raw (not excess) cumulative returns** for ranking — documented
   simplification.
5. **Survivorship bias** — see §11 (not a modeling choice; a data limitation).

## 13. Pseudocode

```
INPUT: (self-loaded) S&P 500 daily closes, 1995+ (current constituents)
M = month-end closes
F = {December month-ends with ≥ 36 months of history}
for each F:
    window = M[F-36m : F]  (37 closes)
    valid = names with no NaN in window; skip if < 20
    cum[c] = C(F)/C(F-36m) - 1
    losers = bottom decile; winners = top decile (≥1 name each)
    if mode == ltr_losers_36h and F not in every-3rd-December: skip
    hold = 36 if 36h else 12 months, starting the month AFTER F
    ltr_losers_36h / ltr_losers: w[losers] = 1/len(losers)
    ltr_ls: w[losers] = +1/len(losers); w[winners] = -1/len(winners)
trim to first non-zero allocation month
monthly portfolio return: g(m) = Σ_c w_c(m) × r_c(m); equity = cumprod(1+g)
```
