# Implementation Spec — Regime-Aware Risk Management in Concentrated Equity Portfolios (Magnificent Seven)

**File:** `strategy_mag7_regime.py` (class `Mag7Regime`)
**Source:** Richman, P.B. (2026), "Regime-Aware Risk Management in
Concentrated Equity Portfolios: Evidence from the Magnificent Seven",
SSRN (posted 12 Jan 2026). PDF via
https://paperswithbacktest.com/api/paper/regime-aware-risk-management-in-concentrated-equity-portfolios-evidence-from-the-magnificent-seven/pdf
(SSRN landing page carries the abstract). Not to be confused with the
same author's 2026 HAA cap-rotation paper (SSRN 6096427,
`strategy_richman2026.py`) — different universe, different momentum
composite, different paper.
**Replication status:** RULES FROM PUBLISHED SOURCE (verbatim spec
from the paper's Methodology section; no proxies). Paper uses GOOGL
explicitly in its data section — we use GOOGL (matches).

## 1. Modes

| Mode | Rule |
|---|---|
| `mag7_regime` | Monthly 13612-composite momentum: rank the Mag7, take top-3 with a positive 12-month filter; TIP 12-month canary gates risk-on (equal-weight the qualifiers) vs risk-off (100% SHY) |

Single mode. The registry entry carries:
`{"label", "tickers": {"canary": "TIP", "cash": "SHY"}, "universe":
["AAPL", "MSFT", "AMZN", "GOOGL", "META", "NVDA", "TSLA"], "top_n":
3, "mom_windows": [1, 3, 6, 12], "abs_filter_months": 12,
"regime_months": 12, "citation"}`. `min_history_months = 14`.

## 2. Universe (exact tickers and roles)

- **Stock universe:** the 7 named Mag7 equities —
  `AAPL, MSFT, AMZN, GOOGL, META, NVDA, TSLA`.
- **Roles:** `canary` = `TIP` (TIPS ETF — the macro regime asset);
  `cash` = `SHY` (1–3y Treasury — the defensive asset; NOT BIL).
- **Data files:** stock panel = `data/sp500_prices.parquet`
  (1995+); TIP/SHY prices from `data/taa_prices.csv` (both loaded
  internally via `ensure_cache`; SHY is appended to the price panel
  for return accounting).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes; month-end sampling = last
  tradable day of each month on the stock panel's calendar (`ME`
  resample relabeled to the actual last-trading-day index).
  TIP is sampled on its own calendar and aligned to the stock months
  by year-month.
- **13612 composite** (cross-sectional ranking score — NOT the HAA
  13612 regime signal; same horizons, different use): unweighted mean
  of the 1-, 3-, 6-, and 12-month total returns at month-end t
  (`px_m / px_m.shift(w) − 1` for w ∈ {1,3,6,12}).
- **Absolute filter:** a candidate must have a positive trailing
  12-month total return — applied to the 12-month leg only, not to the
  composite.
- **Regime:** `risk_on` iff TIP's trailing 12-month total return is
  **strictly positive** at month-end t (exactly 0.0 → risk-off). TIP
  falls when real yields spike, which is when long-duration growth
  equities suffer most — the paper's macro choice.
- **Signal → execution:** month-end t signal decided at t (no
  lookahead); the runner's `B.shift(1)` applies t+1 execution
  (Convention A, per the in-code comment).

## 4. Signal computation (per month-end t)

Let C_i(t) be the 13612 composite of Mag7 stock i, R12_i(t) its
trailing 12-month total return, TIP12(t) the canary.

1. Find the first month-end where every Mag7 name AND TIP have a full
   12-month history (`first_ok`; 2013-05-31 in the reference data).
   No signals before it.
2. `risk_on = TIP12(t) > 0` (recorded in `_regime`).
3. If not risk-on: **100% SHY** (`_picks[t] = []`).
4. If risk-on: rank the 7 by C_i(t) descending; qualifiers = the top
   3 with R12_i(t) > 0; equal-weight the qualifiers (`1/len(qual)`
   each). If NO qualifier (unspecified in the paper): park in SHY
   (labeled fallback — occurred in **0 months** in our sample).
5. Weights sum to exactly 1.0 on every active month (hard
   `RuntimeError` at 1e-10 otherwise). Fully invested at all times;
   no leverage / shorting / vol targeting. No zero-filling through the
   warmup: the monthly frame starts at `first_ok`.

## 5. Rebalance schedule

Monthly, full rebalance every month-end (equal-weight among the
current qualifiers). No intra-month trading.

## 6. Costs

No transaction-cost model in the code. Results are gross of costs.

## 7. Panel contract

`run(S)` calls `run_daily_direct(None)`, which loads
`sp500_prices.parquet` + `taa_prices.csv` internally and **ignores the
runner panel entirely**. The runner still calls the default
`prepare_panel` (common-period trim) on the passed sub-panel, but it
is unused. Behaviorally this is **SELF_LOADING** (full untrimmed
internal panels; the 12-month lookbacks reach back into history that
would be trimmed by the default contract), though the class does NOT
set the `SELF_LOADING` flag — ⚠️ REVIEWER: confirm whether to add
the flag so the exemption is explicit rather than incidental.

## 8. Reference results (for validation, not for fitting)

**Paper's claimed figures** (common sample period, begins once 12m
histories exist): 33.7% CAGR / 1.21 Sharpe / Sortino 2.18 / −37.4%
MaxDD / 27.1% vol vs equal-weight Mag7 37.8% CAGR / −45.7% MaxDD, QQQ
19.4% / Sharpe 1.11, SPY 14.0% / Sharpe 0.99.

**Our measured figures** (`data/mag7_regime_validation.csv`, from
`__main__`, 2013-05-31 → 2026-10-09): **14.99% CAGR / 0.87 Sharpe /
−36.03% MaxDD / 17.25% vol**, avg names held 1.08, risk-off
102/161 months. ⚠️ TWO caveats: (1) `__main__` uses
`compute_stats(res.equity)` — same-day B, NOT the execution shift
(the madistance `main()` notes this exact caveat), so the CSV figures
are slightly OPTIMISTIC — re-run on the runner path before quoting;
(2) the in-file DRAWDOWN ANATOMY records MaxDD **−43.0%** (2021-11-19
→ 2022-05-24, trough; recovered 2024-03-22) for the same window —
which CONFLICTS with the CSV's −36.03%. The discrepancy (likely
shift-based vs same-day accounting, or a different equity window)
must be resolved before either number is quoted. The paper's 33.7%
vs our ~15% is a large replication gap; treat as an honest negative
on the CAGR claim until reconciled.

Observed drawdown episodes (in-file, 2013-05-31 → 2026-10-09):
- 2021-11-19 → 2022-05-24 (−43.0%): real-yield spike / growth
  multiple compression. The TIP canary is SLOW — TIP's own 12m stayed
  positive through early 2022, so the strategy rode NVDA/TSLA/AAPL
  down risk-on until June 2022, then sat in SHY through December. The
  filter dodged the second half of the bear but ate the first
  ~6 months (the MaxDD trough).
- 2020-02-19 → 2020-03-18 (−41.6%, recovered 2020-06-01): COVID
  exogenous shock. TIP 12m was positive into the crash (real yields
  were FALLING — the canary's blind spot: it detects real-yield
  spikes, not growth scares). Held TSLA/NVDA/MSFT straight through
  March. Not a general crash hedge.
- 2025-01-23 → 2025-04-08 (−38.9%, recovered 2026-04-27):
  tariff-shock mega-cap selloff. Concentrated 3-name portfolio — when
  the whole cohort falls together, ranking within it cannot
  diversify; the 12m>0 filter can only shrink the portfolio.

Note the average-names-held figure (1.08 across all months, including
102 risk-off months at 0) implies the risk-on portfolio is usually
near the full 3 qualifiers; the absolute filter binds hardest in
bear markets, where it shrinks rather than hedges.

## 9. Known deviations from the paper

1. Zero-qualifier risk-on month → SHY (paper unspecified; 0
   occurrences in-sample).
2. Price panel starts 1995; strategy window begins at the first
   month-end with full 12-month histories (2013-05-31 signal → June
   2013 positions).
3. Execution is next-trading-day (Convention A); the paper's
   write-up reads as at-the-close.
4. Tie-breaking: `sort_values` descending on the composite is
   pandas-default (quicksort, not stable-guaranteed) — rank ties
   among the 7 are not deterministically specified; flagged for
   determinism review.

## 10. Pseudocode

```
INPUT: internal stock panel (sp500_prices.parquet, full), TIP/SHY from taa_prices.csv
px_m  = month-end closes relabeled to last-tradable-day index
tip_m = TIP month-end closes aligned to px_m months by year-month
for w in (1,3,6,12): rets[w] = px_m / px_m.shift(w) - 1
composite = mean(rets[1], rets[3], rets[6], rets[12])
ret12  = rets[12]; tip12 = tip_m / tip_m.shift(12) - 1
first_ok = first month-end where all 7 names have ret12 non-NaN and tip12 finite
for each month-end t >= first_ok:
    risk_on = tip12[t] > 0
    if not risk_on: w[SHY] = 1.0; continue
    ranked = Mag7 sorted by composite[t] descending
    qual = first 3 of ranked with ret12[t] > 0
    w[qual] = 1/len(qual) if qual else w[SHY] = 1.0
    assert sum(w) == 1.0 (1e-10)
B = monthly weights from first_ok, ffilled to daily
# Runner applies B.shift(1) for t+1 execution.
```
