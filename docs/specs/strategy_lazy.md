# Implementation Spec — Lazy Portfolios (static-allocation registry)

**File:** `strategy_lazy.py` (class `LazyPortfolio(LazyPortfolioAlgo)`);
definitions in `lazy_portfolios.py`; engine in `lp_algo.py`
**Source:** Original research (Maulin, Jan 2026). 158 static allocation
portfolios defined in `lazy_portfolios.py` — equal-weight baskets, classic
60/40 variants, factor tilts, and single-fund portfolios. No external paper;
the "paper" is the set of portfolio definitions themselves.
**Replication status:** n/a (original research; definitions are the spec).
**Spec scope:** all 158 entries of `LAZY_MODE_REGISTRY`, built at import
from `lazy_portfolios.py`. Consolidation note (2026-10-15): lazy portfolios
moved from the bespoke runner block to the standard MODE_REGISTRY path;
the `"Lazy: {mode}"` label format is preserved via `LABEL_FORMAT` so
historical results stay comparable.

## 1. Modes

158 modes, one per portfolio in `lazy_portfolios.py`. They differ only in
the target-weight vector and the rebalance period. Structure:

| Attribute | Values |
|---|---|
| `rebalance_period` | 63 trading days (quarterly) — 58 portfolios; 252 trading days (annual) — 100 portfolios |
| `weights` | Target allocation, sums to 1.0 (renormalized with a loud warning if not) |
| `tickers` | The holdings list (role-less; see §2) |
| `description` | One-paragraph portfolio description |

Representative examples (names are registry keys; labels render as
`"Lazy: <name>"`):

- `S&P 500` — 100% SPY (single-fund baseline)
- `MATANA` — equal-weight AAPL/AMZN/GOOG/MSFT/NVDA/TSLA (63d rebalance)
- `Stocks/Bonds 40/60 Leveraged` — 40% TLT / 40% UPRO / 20% CASH (the only
  portfolio with a CASH leg; see §2)

The full name list and definitions live in `lazy_portfolios.py`; the spec
intentionally does not enumerate all 158 (definitions are machine-readable
there).

## 2. Universe (exact tickers and roles)

**Ticker-role convention note:** registry entries carry `"tickers"` as a
plain **list of holdings** (no role dict) — static portfolios have no roles
beyond "hold this basket". `required_tickers()` returns the target-weight
index.

**DATA_SOURCES** (the union across all 158 portfolios; all verified present
in `data/taa_prices.csv`): AAPL, ADBE, ADSK, AGG, AMZN, APD, AVDV, AVUV,
BABA, BCI, BIDU, BIL, BND, BNDW, BNDX, BSV, BTC-USD, BWX, CL, CRM, CSCO,
DBC, DGRO, DGS, DIG, DLS, EDV, EEM, EFA, EFV, EMR, ETH-USD, EWJ, FNDE,
FREL, FSTA, FUTY, GDE, GLD, GLDM, GLW, GOOG, GOOGL, GOVT, GSG, HDV, HPQ,
HYG, IAU, IBM, IDLV, IEF, IEFA, IEI, IEMG, IGOV, IJH, IJR, IJS, IJT, IMOM,
INTC, IVOV, IVV, IWD, IWM, IWN, IWO, JNJ, KMB, KO, LTPZ, META, MFDX, MFEM,
MFUS, MMM, MSFT, NFLX, NTSX, NVDA, ORCL, PDBC, PDP, PEY, QCOM, QMOM, QQQ,
REM, RPV, RSBT, RSST, RSSY, SCHD, SCHH, SCHO, SCHP, SCHR, SCZ, SGOL, SHOP,
SHY, SLYV, SPSM, SPY, SPYD, SSO, STIP, SWAN, TAIL, TCEHY, TIP, TLT, TSLA,
TXN, UBT, UGL, UPRO, USHY, USRT, UST, VB, VBR, VEA, VEU, VGIT, VGK, VGLT,
VGSH, VIG, VIGI, VIOO, VIOV, VNQ, VNQI, VO, VOO, VPL, VSS, VT, VTI, VTIP,
VTV, VV, VWO, VWOB, VXUS, VYM, VYMI, WMT.

**CASH leg:** exactly one portfolio (`Stocks/Bonds 40/60 Leveraged`) has a
20% CASH leg. CASH is a zero-yield pseudo-asset synthesized by the runner
(run_all_strategies.py: "CASH is a zero-yield pseudo-asset"), NOT a price
ticker — it is excluded from the DATA_SOURCES union and from runner ticker
discovery (runner strips CASH from the ticker union).

If a target ticker is missing from the price panel, `init_weights` warns
loudly (`[LazyPortfolioAlgo WARNING] target tickers missing...`) and
renormalizes the remaining holdings — never silently runs the documented
weights (#127). A weights dict summing to ≤ 0 raises `ValueError` (#128).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the runner's price panel. `PRICE_TYPE =
  'ratio'`; `REPLACE_MISSING = True`.
- **No signals, no timing:** the only "point-in-time" concept is the track
  record start (see §7). Weights do not depend on prices.

## 4. Signal computation

None. The strategy holds the target weights, lets them drift with market
moves, and snaps back to target every N trading days.

## 5. Position sizing

`target_weights` exactly as defined in `lazy_portfolios.py` (normalized if
the definition does not sum to 1.0, with a printed warning). Between
rebalances, weights drift: `drifted = last_b × x` (x = gross returns),
renormalized to sum to 1.0.

## 6. Tie-breaking and comparison-edge summary (normative)

Not applicable — no ranking or selection. Edge rules that do exist:

| Decision | Rule |
|---|---|
| Target weights ≠ 1.0 | Renormalize with a loud `[LazyPortfolioAlgo WARNING]` (never silently) |
| Target ticker missing from panel | Warn loudly, drop it, renormalize the rest |
| Rebalance boundary | Rebalance when `days_since_last ≥ rebalance_period` (63 or 252 trading days) |

## 7. Warmup, validity, and start of track record

- No warmup needed (no indicators). `run()` strips leading rows until all
  portfolio tickers are non-NaN (`strip_until_all_tickers_valid`); the
  track record starts at the **first date every holding has valid data**.
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel` — the runner's default contract applies (trim to the
  common valid period). This is the correct contract for lazy portfolios:
  there is no rolling indicator whose warmup could be destroyed, and the
  strategy additionally strips to its own first-valid date in `run()`.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** every `rebalance_period` trading days (63 =
  quarterly, 252 = annual, per portfolio definition), evaluated daily
  (`frequency=1`). The trigger is a simple day counter from the last
  rebalance (`days_since >= rebalance_period`), anchored at the track
  record start.
- **Execution:** rebalancing snaps weights to target on the rebalance day
  via the standard `Algo.run`/`step` daily path (no separate signal/execution
  shift — the weights are state, not a forward-looking signal).
- **Between rebalances:** buy-and-hold drift; weights evolve as
  `w × gross_returns`, renormalized daily.

## 9. Costs

No explicit cost model. Results are gross of transaction costs and fees.

## 10. Worked example

`MATANA` (63-day rebalance): 1/6 each in AAPL, AMZN, GOOG, MSFT, NVDA, TSLA.
From the first all-valid date, hold 1/6 each; each day multiply weights by
that day's gross returns and renormalize (drift); every 63rd trading day,
reset to exactly 1/6 each. The equity curve is pure buy-and-hold between
resets.

## 11. Reference results (for validation, not for fitting)

- Full library run: `data/final_summary_report.csv`, rows labeled
  `"Lazy: <name>"` (158 modes — one row per mode; mode-row rule applies).
- `lazy_portfolios.py` holds the per-portfolio descriptions.

These are the baselines the rest of the library is measured against; no
single aggregate figure is quoted here — regenerate from the current run
before quoting any portfolio's numbers.

## 12. Known deviations from the source

None — the definitions are the source. Notes:

1. The 20% CASH leg in `Stocks/Bonds 40/60 Leveraged` is intentional
   deleveraging (UPRO already provides 3× equity exposure; 40% UPRO = 120%
   effective equity; the cash brings gross exposure to ~1.6× instead of
   2.4×). CASH earns zero (synthesized as 1.0 gross), matching the
   pre-consolidation bespoke block.
2. Per the mode-row rule, the 158 portfolios are 158 modes — never collapsed
   into one "lazy" row in dashboards or reports.

## 13. Pseudocode

```
INPUT: daily price panel P; portfolio definition (weights w*, period N in {63, 252})
S = strip leading rows until all target tickers non-NaN
w = w* (normalized; warn if target tickers missing or weights ≠ 1.0)
last_rebalance = 0
for each trading day t (t = 0, 1, 2, ...):
    if t > 0: w = normalize(w × gross_returns(t))      # buy-and-hold drift
    if t - last_rebalance >= N:
        w = w* (reindexed to available columns, renormalized)  # snap to target
        last_rebalance = t
    emit w
```
