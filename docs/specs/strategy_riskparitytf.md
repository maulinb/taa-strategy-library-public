# Implementation Spec — US & Global Risk Parity Trend-Following

**File:** `strategy_riskparitytf.py` (class `RiskParityTrendFollowing`)
**Source:** Clare, Thomas, Watson & Seaton, "The Trend is Our Friend: Risk
Parity, Momentum and Trend Following in Global Asset Allocation" (SSRN),
via AllocateSmartly's public specification ("TAA Strategy Combining Risk
Parity & Trend Following", https://allocatesmartly.com/taa-strategy-combining-risk-parity-trend-following/).
**Replication status:** original research (per the file's SOURCE block) —
but see §15 note 1: the header describes the rules as "AllocateSmartly's
public specification — FULLY SPECIFIED", which conflicts with the
"original research" status label.
**Spec scope:** both modes (`riskparitytf_us`, `riskparitytf_global`) —
monthly 12m inverse-vol risk parity sizing with a 10-month SMA trend
gate per sleeve.

## 1. Modes

| Mode | Universe | half_weight | Description |
|---|---|---|---|
| `riskparitytf_us` | SPY, IWM, IEF, DBC, VNQ | (none) | US: monthly 12m inverse-vol risk parity; hold each sleeve only if close > 10m SMA, else cash |
| `riskparitytf_global` | SPY, EFA, EEM, IEF, BWX, DBC, RWO | SPY, EFA, IEF, BWX | Global: same rules; the four listed ETFs get HALF their normal risk-parity weight (each split ETF represents half its asset class) |

## 2. Universe (exact tickers and roles)

No named roles — the registry carries `universe` (list) and `half_weight`
(list) per mode:

- **US:** `SPY` (US large-cap), `IWM` (US small-cap), `IEF` (intermediate
  Treasuries), `DBC` (commodities), `VNQ` (REITs).
- **Global:** `SPY`, `EFA` (developed ex-US), `EEM` (emerging markets),
  `IEF`, `BWX` (international Treasuries), `DBC`, `RWO` (global real
  estate).
- **Half-weight (global only):** `SPY, EFA, IEF, BWX` — each gets half its
  normal risk-parity weight, implemented by halving its `1/σ` score
  BEFORE normalization (A3).

The cash sleeve is implicit: any sleeve below its trend gate holds 0
weight (the "remainder is cash"). Weights never exceed 1.0 total and are
never levered.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return (auto-adjusted) closes, Yahoo
  (`DATA_SOURCES`: yahoo `["BWX","DBC","EEM","EFA","IEF","IWM","RWO","SPY","VNQ"]`).
- **Signal calendar:** the last trading day of each calendar month.
- **Risk-parity volatilities:** σᵢ = 12-month stdev of MONTHLY total
  returns (A1: stdev of the 12 monthly returns ending at T, annualized
  implicitly — the annualization factor cancels in the normalization, so
  raw monthly stdev is used directly).
- **Trend gate:** 10-month SMA computed on month-end closes — the mean of
  the last 10 month-end closes INCLUDING the signal month-end T itself
  (`prices_m.loc[:T].tail(10).mean()`). Hold sleeve i iff
  `close_i(T) > sma10_i(T)` (strict).

## 4. Signal computation (per month-end signal date T)

```
rets_m   = monthly total returns (month-end close pct_change)
hist     = rets_m.loc[:T].tail(12);  closes = prices_m.loc[:T].tail(10)
if len(hist) < 12 or len(closes) < 10:  no position (warmup)
sigma_i  = hist.std()                                   # monthly stdev
score_i  = (1/sigma_i) × 0.5 if i in half_weight else (1/sigma_i)
w_rp_i   = score_i / Σ_j score_j                          # inverse-vol RP
sma10_i  = closes.mean()
w_i(T)   = w_rp_i  if close_i(T) > sma10_i(T) else 0.0
# Σ_i w_i ≤ 1.0; remainder is cash.  Hard error if Σw > 1 + 1e-6.
```

## 5. Portfolio construction

- Each sleeve independently gated: above its 10m SMA → full RP weight;
  below → 0 (cash). Sleeves are never partially scaled — the gate is
  binary.
- Monthly weights forward-filled to daily, held all month, fully
  rebalanced monthly.
- **Execution timing — 2-trading-day effective lag (§15 note 2):**
  `run_daily_direct` pre-applies `.ffill().shift(1)` to the monthly
  weights, and the runner applies its own Convention-A `B.shift(1)` on
  top (verified in `run_all_strategies.py::_portfolio_returns`). The
  module's `main()` likewise uses `res.B.shift(1)`, matching the runner.
  Net effect: the new month's targets start earning returns on the
  SECOND trading day of the month. Reproduce the code, not the prose.

## 6. Tie-breaking and edge-case rules

| Decision | Rule |
|---|---|
| close == 10m SMA | `>` required → cash (not held) |
| σᵢ == 0 | `1/0 → NaN` via `.replace(0, NaN)` — propagates; in practice guarded by real data |
| Insufficient history (< 12 return months or < 10 closes) | No position (warmup) |
| Σw > 1.0 + 1e-6 | `RuntimeError` (fail loudly) on monthly and daily weights |
| Missing ticker in panel | `ValueError` from `compute_valid_start_date` (fail loudly) |

## 7. Warmup, validity, and start of track record

- `min_history_months = 13`; `compute_valid_start_date` requires 13
  monthly observations per asset (12 for σ + 10 for SMA + 1 buffer) —
  the daily track record starts at the latest asset's 13th month-end.
- **Panel contract:** no `prepare_panel` override — the runner default
  (trim to the common valid period) applies; `run()` additionally strips
  via `strip_until_all_tickers_valid`. Warmup is trim-relative; rolling
  windows start at the first all-tickers-valid date.

## 8. Rebalance schedule

Monthly, at the last trading day of each month; target weights held
constant (forward-filled) between signals; daily returns
r(d) = Σᵢ wᵢ(d−1)·(Pᵢ(d)/Pᵢ(d−1) − 1) with the §5 execution timing.

## 9. Worked example (`riskparitytf_us`)

At month-end T, 12m monthly-return stdevs: SPY 4.5%, IWM 5.8%, IEF 1.9%,
DBC 6.2%, VNQ 5.1% → 1/σ scores ∝ 22.2, 17.2, 52.6, 16.1, 19.6 → RP
weights ≈ 17.4%, 13.5%, 41.2%, 12.6%, 15.3%. Suppose IEF and DBC close
below their 10m SMAs → held: SPY 17.4%, IWM 13.5%, VNQ 15.3% (total
46.2%); the remaining 53.8% sits in cash. Effective per §5, held all
month.

## 10. Reference results

**Not recorded in the docstring — re-run before quoting.** The docstring's
WHERE TO FIND RESULTS points to `data/paper_algorithm_map.csv` and
`data/final_summary_report.csv` but carries no own-numbers; DRAWDOWN
ANATOMY is an explicit stub: "needs review — populate from a validation
run." The standalone `main()` prints per-mode CAGR/Sharpe/MaxDD/Vol/avg-cash
from a yfinance download (2005-01-01) but no figures are recorded in the
file.

AllocateSmartly's published figures for the specification (cited, not
ours): US from 1973 / Global from 1989; vol 5.8%, MaxDD −8.6%, UPI 2.34
vs benchmark −29.5% / 10.0% / 0.63.

## 11. Known deviations / assumptions (from the docstring)

- A1: σ = 12-month stdev of monthly total returns, annualized (the
  annualization cancels in the weight normalization).
- A2: the trend signal uses total-return closes; AllocateSmartly used
  cash (non-dividend-adjusted) prices for the equity/RE ETFs per the
  source paper.
- A3: global half-weight implemented by halving the 1/σ score of
  SPY/EFA/IEF/BWX before normalization (achieves the stated "half of
  normal risk parity weight").

## 12. Pseudocode

```
INPUT: daily adjusted closes for the mode universe (common-valid panel)
prices_m = month-end closes (last trading day per month)
rets_m = prices_m.pct_change()
for each month-end T:
    hist = rets_m.loc[:T].tail(12); closes = prices_m.loc[:T].tail(10)
    if len(hist) < 12 or len(closes) < 10:  emit nothing; continue
    sigma = hist.std();  score = 1/sigma.replace(0, NaN)
    score[half_weight] *= 0.5
    w_rp = score / score.sum()
    sma10 = closes.mean()
    w_i = w_rp_i if prices_m_i(T) > sma10_i else 0.0
    assert Σw ≤ 1.0 + 1e-6
    emit w for T
B_d = monthly weights ffilled to daily, then shifted 1 day   # §5 double-shift note
# runner/main: returns use B.shift(1)
r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

## 13. Data sources

Yahoo: `SPY, IWM, IEF, DBC, VNQ, EFA, EEM, BWX, RWO`. No FRED/FMP/parquet
inputs. `main()` downloads from yfinance starting 2005-01-01.

## 14. Per-mode parameter table (registry)

| Mode | universe | half_weight | label |
|---|---|---|---|
| `riskparitytf_us` | [SPY, IWM, IEF, DBC, VNQ] | [] | US Risk Parity Trend-Following (Clare) |
| `riskparitytf_global` | [SPY, EFA, EEM, IEF, BWX, DBC, RWO] | [SPY, EFA, IEF, BWX] | Global Risk Parity Trend-Following (Clare) |

(Signal parameters — 12m vol window, 10m SMA, strict `>` gate — are
hard-coded in `_compute_monthly_weights`, identical for both modes.)

## 15. Notes / ambiguities

1. **Conflicting source-status labels:** the header calls the rules
   "AllocateSmartly's public specification — FULLY SPECIFIED" and cites
   AllocateSmartly's published figures, while the SOURCE block says
   "Paper/site: n/a — original research … Our deviations: n/a — our
   spec." Both cannot be literally true. The CITATIONS section and the
   rule text point to an implementation of AllocateSmartly's published
   Clare et al. specification; treat the "original research" label as
   the file's (possibly stale) self-classification and the AllocateSmartly
   spec as the behavioral source. Flagged, not resolved.
2. **Double-shift execution:** same pattern as `strategy_riskmanagedmom.py`
   and `strategy_robeco_dsa.py` — `run_daily_direct` pre-shifts B by one
   day AND the runner shifts again (Convention A). Effective lag is 2
   trading days, not the "1-day" the prose implies. Verified in
   `run_all_strategies.py::_portfolio_returns` (`B.shift(1)`
   unconditional). Reproduce exactly.
3. **10m SMA includes the signal month** (`tail(10)` ending at T) — the
   gate compares T's close against an average that includes T's close.
   This matches the code; a builder should not "fix" it to a trailing-10
   excluding T.
4. **DRAWDOWN ANATOMY is an unfilled stub** ("needs review") — the file
   has no measured drawdown episodes.
