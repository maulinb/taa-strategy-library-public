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

**Extended-window proxy modes (Nov 24, 2026, defensive-extension
program, pushed to the honest limit per Maulin's Nov 24 amendment)** —
three additional registry entries, defined as a labeled
overlay in `strategy_lazy.py` (the canonical definitions in
`lazy_portfolios.py` are untouched):

| Mode | Definition | Proxies |
|---|---|---|
| `Ivy Portfolio_ext` | `Ivy Portfolio` (20% VTI / 20% VXUS / 20% BND / 20% VNQ / 20% DBC, 252d) | VXUS → VEU, BND → AGG, same weights |
| `Ivy Portfolio Variation_ext` | `Ivy Portfolio Variation` (25% VTI / 15% VXUS / 20% BND / 20% VNQ / 20% DBC, 252d) | VXUS → VEU, BND → AGG, same weights |
| `Ivy Variation_ext` | `Ivy Variation` (same weights as the Variation) | VXUS → VEU, BND → AGG, same weights |

**Extended-window modes, batch B (Nov 25, 2026, low-drawdown extension
program)** — nine additional registry entries, same labeled-overlay
mechanism (canonical definitions in `lazy_portfolios.py` untouched):

| Mode | Definition | Proxies / splice |
|---|---|---|
| `United States 60/40 Portfolio (PortfolioDB)_ext` | `United States 60/40 Portfolio (PortfolioDB)` (60% SPY / 40% IEF, 252d) | SPY → VFINX (same index), IEF → VFITX |
| `60/40 Variation_ext` | `60/40 Variation` (55% VTI / 45% BND, 252d) | VTI → VFINX (labeled proxy, different index), BND → VBMFX |
| `50/50 Balanced_ext` | `50/50 Balanced` (50% VTI / 50% BND, 252d) | VTI → VFINX (labeled proxy), BND → VBMFX |
| `Larry Portfolio Variation_ext` | `Larry Portfolio Variation` (35% VTI / 65% IEF, 252d) | VTI → VFINX (labeled proxy), IEF → VFITX |
| `Stocks/Bonds 40/60_ext` | `Stocks/Bonds 40/60` (40% VTI / 60% BND, 252d) | VTI → VFINX (labeled proxy), BND → VBMFX |
| `Larry Portfolio_ext` | `Larry Portfolio` (30% VTI / 70% IEF, 252d) | VTI → VFINX (labeled proxy), IEF → VFITX |
| `All Weather_ext_gcf` | `All Weather` (30% VTI / 40% TLT / 15% IEF / 7.5% GLD / 7.5% DBC, 252d) | VTI → VFINX (proxy), TLT → VUSTX, IEF → VFITX, DBC → PCRIX (labeled proxy), gold GC=F chain-linked into GLD |
| `Ray Dalio All Weather_ext_gcf` | `Ray Dalio All Weather` (same weights as `All Weather`, 63d) | Same swaps as `All Weather_ext_gcf` |
| `All Weather Variation_ext_gcf` | `All Weather Variation` (35% VTI / 35% TLT / 15% IEF / 7.5% GLD / 7.5% DBC, 252d) | Same swaps as `All Weather_ext_gcf` |

Overlap costs (measured from `data/taa_prices.csv`, total-return legs):
SPY → VFINX +0.00pp/yr (same S&P 500 index, clean splice); VTI → VFINX
−0.31pp/yr, TE 2.4%/yr (DIFFERENT index — CRSP Total Market vs S&P 500 —
labeled proxy, never a splice); IEF → VFITX −0.30pp/yr (ER gap);
TLT → VUSTX +0.06pp/yr; BND → VBMFX −0.07pp/yr (2007-04-10 overlap);
DBC → PCRIX −0.53pp/yr, TE 10.3%/yr (different commodity indexes —
labeled proxy). Gold: GC=F returns before GLD's first valid date
2004-11-18, GLD's own prices after (audit §3.1 rule 2 + smartstack
`_splice_returns` precedent); the spliced series is bit-identical to GLD
from the seam on (verified max|diff| 0.0). The splice runs in
`LazyPortfolio.prepare_panel` (before the holdings subset, which would
drop the GC=F input column) and in `run()` when the raw column is still
present. New starts (binder): US 60/40_ext 1991-10-28 [VFITX]; 60/40
Variation_ext, 50/50 Balanced_ext, Stocks/Bonds 40/60_ext 1986-12-11
[VBMFX]; Larry Variation_ext, Larry Portfolio_ext 1991-10-28 [VFITX];
All Weather trio 2002-07-01 [PCRIX].

**Extended-window modes, LBMA gold (Nov 25, 2026, low-drawdown
extension program)** — ten additional registry entries, same
labeled-overlay mechanism (canonical definitions in
`lazy_portfolios.py` untouched). These are the 11 held LBMA modes from
batch B; the 11th (an All Weather variant) is already covered by the
`_ext_gcf` trio above. Gold leg = LBMA daily-fix chain-linked splice
into GLD via `taa_common.ext_splice.splice_gold_lbma_to_gld` (LBMA
returns before GLD's first valid date 2004-11-18, GLD's own prices
after; bit-identical to GLD from the seam on, verified max|diff| 0.0).
Source: `data/gold_lbma_daily.csv`, daily LBMA fixes 1968-04-01 →
2026-11-24 (GoldPrice.com, CC BY 4.0), supplied by Maulin — FRED
deleted the LBMA series Jan 2022 and the LBMA portal needs an IBA
licence, so no FRED/portal leg exists. The splice runs in
`LazyPortfolio.prepare_panel` (before the holdings subset) and in
`run()` when the panel still carries raw GLD.

| Mode | Definition | Proxies / splice |
|---|---|---|
| `Golden Ratio_ext_lbma` | `Golden Ratio` (50% VTI / 30% TLT / 20% GLD, 252d) | VTI → VFINX (labeled proxy), TLT → VUSTX, gold LBMA splice into GLD |
| `Desert Portfolio_ext_lbma` | `Desert Portfolio` (40% VTI / 30% TLT / 30% GLD, 252d) | VTI → VFINX (proxy), TLT → VUSTX, gold LBMA splice |
| `Golden Ratio Variation_ext_lbma` | `Golden Ratio Variation` (45% VTI / 35% TLT / 20% GLD, 252d) | VTI → VFINX (proxy), TLT → VUSTX, gold LBMA splice |
| `Desert Portfolio Variation_ext_lbma` | `Desert Portfolio Variation` (35% VTI / 35% TLT / 30% GLD, 252d) | VTI → VFINX (proxy), TLT → VUSTX, gold LBMA splice |
| `Desert Variation_ext_lbma` | `Desert Variation` (35% VTI / 35% TLT / 30% GLD, 252d) | VTI → VFINX (proxy), TLT → VUSTX, gold LBMA splice |
| `Permanent Variation_ext_lbma` | `Permanent Variation` (30% VTI / 25% TLT / 20% SHY / 25% GLD, 252d) | VTI → VFINX (proxy), TLT → VUSTX, SHY → VFISX, gold LBMA splice |
| `Permanent Portfolio Variation_ext_lbma` | `Permanent Portfolio Variation` (30% VTI / 20% TLT / 25% SHY / 25% GLD, 252d) | VTI → VFINX (proxy), TLT → VUSTX, SHY → VFISX, gold LBMA splice |
| `Permanent Portfolio_ext_lbma` | `Permanent Portfolio` (25% VTI / 25% TLT / 25% SHY / 25% GLD, 252d) | VTI → VFINX (proxy), TLT → VUSTX, SHY → VFISX, gold LBMA splice |
| `Permanent Portfolio ETF_ext_lbma` | `Permanent Portfolio ETF` (same 25/25/25/25, 252d) | Same swaps as `Permanent Portfolio_ext_lbma` |
| `Harry Browne Permanent_ext_lbma` | `Harry Browne Permanent` (same 25/25/25/25, 252d) | Same swaps as `Permanent Portfolio_ext_lbma` |

Overlap costs (measured from `data/taa_prices.csv`, total-return legs):
VTI → VFINX −0.31pp/yr, TE 2.4%/yr (DIFFERENT index — labeled proxy,
never a splice); TLT → VUSTX +0.06pp/yr; SHY → VFISX +0.18pp/yr (same
exposure, different fund). LBMA gold: monthly-return corr vs GLD 0.979,
monthly CAGR 9.92% vs GLD 9.51% (+0.41pp/yr — exactly GLD's 0.40%
expense ratio: the pre-seam leg is gross spot, the post-seam leg is net
of the fee); daily-return corr 0.67 — LBMA-fix timing vs the US close,
which washes out at monthly frequency (what the annual-rebalance lazy
modes are driven by). The plan assumed FRED's monthly-average LBMA
series; the supplied file is daily fixes, so no monthly-average
conversion is applied — month-end levels are sampled directly from the
daily fixes and the returns-space splice is unchanged. New starts
(binder): Golden/Desert family 1986-05-19 [VUSTX]; Permanent family
1991-10-28 [VFISX].

VEU incepted 2007-03-08; AGG (2003-09-29) and BND both track the Bloomberg
US Aggregate Bond index — same-phase AGG vs BND is identical to 0.01pp
(verified Nov 24, 2026). VEU binds, so all three start 2007-03-08 and
return to the GFC set. Steps: VEU alone → 2007-04-10 (BND binds); +AGG →
2007-03-08 (VEU binds — the honest limit with ETF proxies; VEU→VGTSX
would go further but VGTSX is a mutual fund, not an ETF, and is not
taken). Fidelity: overlap corr VEU/VXUS 0.9957; +0.13pp/yr. VEU lacks
VXUS's small-cap (~6–10% of VXUS). Swapping VXUS → VEU changes the
published holdings definition (note Faber's ORIGINAL Ivy used VEU).
**The MaxDD jump vs the 2011 originals (−27% → −45/−46%) is the GFC
entering the window, NOT proxy error; the further deepening vs the BND
versions (−45.14% → −46.21% Ivy, −44.75% → −45.83% Variations) is a
rebalance-phase shift from the earlier start, NOT AGG-vs-BND error
(same-phase AGG vs BND identical to 0.01pp).**

## 2. Universe (exact tickers and roles)

**Ticker-role convention note:** registry entries carry `"tickers"` as a
plain **list of holdings** (no role dict) — static portfolios have no roles
beyond "hold this basket". `required_tickers()` returns the target-weight
index.

**DATA_SOURCES** (the union across all 163 portfolios; all verified present
in `data/taa_prices.csv`): AAPL, ADBE, ADSK, AGG, AMZN, APD, AVDV, AVUV,
BABA, BCI, BIDU, BIL, BND, BNDW, BNDX, BSV, BTC-USD, BWX, CL, CRM, CSCO,
DBC, DGRO, DGS, DIG, DLS, EDV, EEM, EFA, EFV, EMR, ETH-USD, EWJ, FNDE,
FREL, FSTA, FUTY, GC=F, GDE, GLD, GLDM, GLW, GOOG, GOOGL, GOVT, GSG, HDV, HPQ,
HYG, IAU, IBM, IDLV, IEF, IEFA, IEI, IEMG, IGOV, IJH, IJR, IJS, IJT, IMOM,
INTC, IVOV, IVV, IWD, IWM, IWN, IWO, JNJ, KMB, KO, LTPZ, META, MFDX, MFEM,
MFUS, MMM, MSFT, NFLX, NTSX, NVDA, ORCL, PCRIX, PDBC, PDP, PEY, QCOM, QMOM, QQQ,
REM, RPV, RSBT, RSST, RSSY, SCHD, SCHH, SCHO, SCHP, SCHR, SCZ, SGOL, SHOP,
SHY, SLYV, SPSM, SPY, SPYD, SSO, STIP, SWAN, TAIL, TCEHY, TIP, TLT, TSLA,
TXN, UBT, UGL, UPRO, USHY, USRT, UST, VB, VBMFX, VBR, VEA, VEU, VFINX, VFISX, VFITX, VGIT, VGK, VGLT,
VGSH, VIG, VIGI, VIOO, VIOV, VNQ, VNQI, VO, VOO, VPL, VSS, VT, VTI, VTIP,
VTV, VUSTX, VV, VWO, VWOB, VXUS, VYM, VYMI, WMT.

**CASH leg:** exactly one portfolio (`Stocks/Bonds 40/60 Leveraged`) has a
20% CASH leg. CASH is a zero-yield pseudo-asset synthesized as a
constant-1.0 price series by `LazyPortfolioAlgo.run()` (`lp_algo.py`), NOT
a price ticker — it is excluded from the DATA_SOURCES union and from runner
ticker discovery (runner strips CASH from the ticker union). The synthesis
must happen before `init_weights` runs: the runner's post-run CASH
synthesis (`run_all_strategies.py`) is too late, and before the D15 fix
(Nov 2026) the leg was dropped and the remaining weights renormalized to
50/50 TLT/UPRO, so the backtest never ran the documented 40/40/20
allocation. Cash is zero-yield by source specification, NOT BIL — BIL
would pay T-bill yield and change the documented allocation.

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
| Target ticker missing from panel | Warn loudly, drop it, renormalize the rest — except CASH, which is synthesized as 1.0 before `init_weights` (see §2) |
| Rebalance boundary | Rebalance when `days_since_last ≥ rebalance_period` (63 or 252 trading days) |

## 7. Warmup, validity, and start of track record

- No warmup needed (no indicators). `run()` strips leading rows until all
  portfolio tickers are non-NaN (`strip_until_all_tickers_valid`); the
  track record starts at the **first date every holding has valid data**.
- **Panel contract (revised Nov 2026):** `LazyPortfolioAlgo` DOES override
  `Algo.prepare_panel`: it first subsets the handed panel to the
  portfolio's own holdings (`_own_panel`), then applies the standard
  common-valid trim to that subset; `run()` applies the same subset
  before its strip, so direct callers behave identically. This override
  is required because the runner hands every lazy mode the module-wide
  union panel (the file's DATA_SOURCES lists all ~160 lazy tickers and
  ticker discovery is file-scoped). Under the previous no-override
  contract, the default trim scoped to the whole union panel, so EVERY
  portfolio's track record started at the union's latest inception
  (RSSY, 2024-05-29) instead of the first bullet's own-holdings date —
  headline metrics described that 2.45-year window while the portfolios'
  own histories run far longer (60/40 Classic: headline 11.78% CAGR
  over 2024-05-29 → 2026-11-13 vs ~8% over its own 2007-start window).
  There is still no rolling indicator whose warmup could be destroyed;
  the trim itself is unchanged, only its scope.
  Reconciled Nov 2026 from PRs #181 (this in-algo subset, kept) and
  #184 (runner-side `PANEL_UNIVERSE` in `from_registry`, NOT carried
  over): the runner-side subset is redundant — it would only duplicate
  the subset `prepare_panel` already performs before the trim, and it
  covers no path the in-algo subset misses (direct `run()` callers
  bypass the runner entirely, and `strip_until_all_tickers_valid`
  scopes its `dropna()` to the whole handed panel, so only the in-algo
  subset fixes them). One mechanism, in `lp_algo.py`, covers all paths.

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
- Extended modes (runner path, re-verified Nov 24, 2026):
  `Ivy Portfolio_ext` **6.17% CAGR / 0.43 Sharpe / −46.21% MaxDD**;
  `Ivy Portfolio Variation_ext` and `Ivy Variation_ext` **6.44% / 0.45 /
  −45.83%** — all 2007-03-08 → 2026-11-23. VEU-only intermediates (BND
  kept): 6.14% / 0.43 / −45.14% and 6.42% / 0.45 / −44.75%
  (2007-04-10 → 2026-11-23).
- Extended modes, batch B (runner FILE_FILTER trial, Nov 25, 2026;
  total-return legs, daily basis; overlap = _ext vs original on the
  original's window, bar 0.3pp CAGR — all nine PASS):
  `United States 60/40 Portfolio (PortfolioDB)_ext` **8.72% / 0.86 /
  −29.36%** (1991-10-28 → 2026-11-23; overlap −0.14pp CAGR, MaxDD
  −2.40pp deeper, same GFC trough Mar 9, 2009);
  `60/40 Variation_ext` **8.71% / 0.89 / −29.52%** (1986-12-11 → 2026-11-23;
  overlap +0.09pp, MaxDD −0.39pp);
  `50/50 Balanced_ext` **8.41% / 0.93 / −26.45%** (1986-12-11 → 2026-11-23;
  overlap +0.08pp, MaxDD −0.45pp);
  `Larry Portfolio Variation_ext` **7.13% / 1.13 / −16.80%**
  (1991-10-28 → 2026-11-23; overlap −0.27pp, MaxDD +3.45pp shallower,
  same Oct 2022 trough);
  `Stocks/Bonds 40/60_ext` **7.72% / 1.05 / −22.17%** (1986-12-11 →
  2026-11-23; overlap −0.04pp, MaxDD −0.22pp);
  `Larry Portfolio_ext` **6.78% / 1.19 / −16.18%** (1991-10-28 →
  2026-11-23; overlap −0.28pp, MaxDD +3.81pp shallower, same Oct 2022
  trough);
  `All Weather_ext_gcf` **7.06% / 0.97 / −22.85%**, `Ray Dalio All
  Weather_ext_gcf` **6.93% / 0.94 / −22.71%**, `All Weather
  Variation_ext_gcf` **7.42% / 0.99 / −22.25%** (all 2002-07-01 →
  2026-11-23; overlap −0.12pp / −0.08pp / −0.13pp CAGR, MaxDD +1.12pp /
  +1.53pp / +1.06pp shallower, same Oct 20, 2022 trough). The MaxDD gaps
  on the shared window are the measured fund-leg costs plus the
  annual-rebalance phase shift from the earlier start (rebalance grid
  anchors at the run start, so every rebalance date moves) — disclosed
  per mode in the file docstring, not hidden in the headline.
- Extended modes, LBMA gold (runner FILE_FILTER trial run 3, Nov 25,
  2026; 197 ran, 0 omitted; total-return legs, daily basis; overlap =
  _ext vs original on the original's window 2004-11-18 → 2026-11-23,
  bar 0.3pp CAGR — all ten PASS; all ten originals bit-identical to
  attempt-39):
  `Golden Ratio_ext_lbma` **8.95% / 0.93 / −24.46%** (1986-05-19 →
  2026-11-23; overlap −0.11pp CAGR, MaxDD +0.43pp shallower — overlap
  trough is the GFC Nov 20, 2008, while the original's is Oct 20, 2022);
  `Desert Portfolio_ext_lbma` **8.49% / 0.94 / −22.64%** (1986-05-19 →
  2026-11-23; overlap −0.12pp, MaxDD +1.19pp shallower, same Oct 20,
  2022 trough);
  `Golden Ratio Variation_ext_lbma` **8.70% / 0.96 / −24.27%**
  (1986-05-19 → 2026-11-23; overlap −0.10pp, MaxDD +1.27pp shallower,
  same Oct 20, 2022 trough);
  `Desert Portfolio Variation_ext_lbma` and `Desert
  Variation_ext_lbma` **8.22% / 0.95 / −23.18%** (1986-05-19 →
  2026-11-23; overlap −0.10pp, MaxDD +1.31pp shallower, same Oct 20,
  2022 trough);
  `Permanent Variation_ext_lbma` **7.58% / 1.05 / −19.32%** (1991-10-28
  → 2026-11-23; overlap +0.01pp, MaxDD +0.95pp shallower, same Oct 20,
  2022 trough);
  `Permanent Portfolio Variation_ext_lbma` **7.46% / 1.06 / −17.96%**
  (1991-10-28 → 2026-11-23; overlap +0.01pp, MaxDD +0.75pp shallower,
  same Oct 20, 2022 trough);
  `Permanent Portfolio_ext_lbma`, `Permanent Portfolio
  ETF_ext_lbma`, `Harry Browne Permanent_ext_lbma` **7.17% / 1.06 /
  −18.53%** (1991-10-28 → 2026-11-23; overlap +0.01pp, MaxDD +0.87pp
  shallower, same Oct 20, 2022 trough). MaxDD figures are daily-curve
  MaxDD; month-end MaxDD in the file docstring. The MaxDD gaps are the
  measured leg costs plus the annual-rebalance phase shift (peaks Dec
  27/31, 2021 vs Nov 9, 2021) — disclosed per mode, not hidden.
- `lazy_portfolios.py` holds the per-portfolio descriptions.

These are the baselines the rest of the library is measured against; no
single aggregate figure is quoted here — regenerate from the current run
before quoting any portfolio's numbers.

**Detail-page build (Nov 18, 2026 decision):** the runner-side route for
the lazy detail pages was REJECTED — the runner's `File` emission stays
as-is; the detail fix is artifact-side only (track C's patch to the
detail builder). Do not re-open a runner-side change for the lazy
detail pages without Maulin's direction.

## 12. Known deviations from the source

None — the definitions are the source. Notes:

1. The 20% CASH leg in `Stocks/Bonds 40/60 Leveraged` is intentional
   deleveraging (UPRO already provides 3× equity exposure; 40% UPRO = 120%
   effective equity; the cash brings gross exposure to ~1.6× instead of
   2.4×). CASH earns zero (synthesized as 1.0 gross), matching the
   pre-consolidation bespoke block. (D15 fix, Nov 2026: before the fix the
   1.0 synthesis never reached the backtest — the leg was dropped in
   `init_weights` and the rest renormalized to 50/50 — so the published
   figures described a 50/50 backtest, not the documented 40/40/20
   allocation. `LazyPortfolioAlgo` now synthesizes the leg before weights
   are initialized; see §2.)
2. Per the mode-row rule, the 163 portfolios are 163 modes — never collapsed
   into one "lazy" row in dashboards or reports.
3. Panel-window fix (Nov 2026, reconciled PRs #181 + #184): all lazy results
   from runs before this fix were measured over the union panel's common
   window (every portfolio starting 2024-05-29) and are superseded. After
   the fix each portfolio starts at its own first all-valid date (e.g.
   60/40 Classic from 2007-04-10, BND's inception; trial on the Nov-13
   vintage: CAGR 11.78% → 8.11%, Sharpe 1.163 → 0.705, MaxDD −11.94% →
   −32.22%; WCI New Asset Allocation 2026 from 2011-01-28, CAGR 8.32%)
   and its headline CAGR reconciles with its own full-history equity
   curve by construction (verified 163/163 rows). Expect most
   portfolios' CAGR/Sharpe/MaxDD to change materially on the next full
   run — longer windows include 2008, 2020 and 2022. This also closes
   the verdict-batch-E2 open item (headline-vs-curve mismatch), which
   was a symptom of the same union-panel truncation, not a separate
   pipeline defect. Regression test: `tests/test_lazy_panel_window.py`.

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


## 14. BestFolio Weird Portfolio (Value Stock Geek)

The two BestFolio cards are separate static modes in `lazy_portfolios.py`:

- Six-fund default: IJS 20%, SCZ 20%, VNQ 10%, VNQI 10%, TLT 20%, GLDM 20%.
- Five-fund variation: IJS 20%, SCZ 20%, VNQ 20%, TLT 20%, GLDM 20%.

Both rebalance annually (252 trading sessions) using `LazyPortfolioAlgo`: holdings drift with daily total returns between periodic resets. The algorithm records the current day's allocation before calculating the next allocation, so a reset computed at the 252-session boundary is effective on the following session. Regression coverage checks both exact allocations and the drift/reset boundary.

**Data and result limits:** the local ETF-only panel starts at GLDM inception (2018-06-26); it does not reproduce BestFolio's 1973 proxy-chain history. The source's six-fund result is 10.8% CAGR / 0.59 Sharpe / -36.0% MaxDD through 2026-10-26, with 10bp one-way transaction costs (stress-scaled). The repository's reported ETF-only figures (six-fund 7.11% CAGR / 0.697 Sharpe / -26.35% MaxDD; five-fund 7.73% / 0.738 / -25.82%, 2018-06-26 to 2026-10-26) are a different, shorter sample. These local runner figures use its own Sharpe convention (CAGR/volatility) and no transaction-cost deduction; they are not directly comparable to the published figures. Fees remain opt-in, not silently imposed by the generic lazy-portfolio engine.
