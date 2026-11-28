# Algorithm Strat: Sadek Diversified Momentum — Bill Sadek / BestFolio, Nov 2026 (sadekdivmom)

Source: Bill Sadek's relative-strength rotation, as catalogued by BestFolio ("Sadek Diversified Momentum"), strategy page bestfolio.app/strategies/sadek-diversified-momentum (published 2026-11-15; page read in full 2026-11-18 and re-read 2026-11-19 03:14 UTC for the literature capture). Listed in the BestFolio November 2026 batch.
Literature: `docs/literature/web/bestfolio-sadek-diversified-momentum/` (source.md + retrieved page text; NO full-page PDF — no browser/PDF tooling available to this worker, see source.md).
Build: `strategy_sadekdivmom.py` (promoted from `research/sandbox/sandbox_strategy_sadekdivmom.py` on 2026-11-18; sandbox copy retained as a record, unchanged).
Status: PROMOTED 2026-11-18 (PR #202). VALIDATED — the rule as implemented reproduces every headline published figure to within 0.05pp CAGR / 0.08pp MaxDD (see Validation). Re-validated 2026-11-19 after the §4.4 review's T-bill fix (D6): the pre-fix validation (11.17% CAGR) understated pre-2007 T-bill returns; the fix adds +0.05pp on common data. The two labeled proxies (MGK→raw VUG from 2004, IXUS→VXUS chain) and the fund-availability convention (D1) are the fragile parts: if the repo panel ever gains MGK/IXUS history, replace the proxies and re-validate before claiming the same numbers. No live record exists yet (published Nov 2026; the page itself says results after Nov 2026 are out-of-sample).
Library context: the Nov 16, 2026 full-library run (data as of Nov 13) predates this promotion, so the strategy does not appear in that run's CSV; the validation figures below are the Nov 19, 2026 post-fix re-validation on the Nov 13, 2026 frozen snapshot (repo prices through Nov 13), reproduced by the promoted root file. The attempt-33 full run (Nov 19, pre-fix code) recorded 11.20% for the headline mode; the D6 fix moves that to 11.25% on the same data.

## Data

- `data/taa_prices.csv` (daily Yahoo AdjClose = total-return closes, 1980-01-02 → 2026-11-10) + `data/french_ff5_monthly.parquet` (French monthly risk-free rate, for the pre-2007 T-bill sleeve), both via `ensure_cache` (registered builders `pull_taa_prices.py` / `pull_french_panels.py` in `data/ensure_cache.py`).
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored; `run(S)` accepts and ignores `S`. The strategy self-loads the two files, chain-links the stand-ins, and runs monthly. No runner-side pre-trim applies. Compute-then-trim ordering (PAA-precedent check): signals are computed on the FULL panel from 1980, and only the RETURN series is trimmed afterwards in `_simulate` (to the first held month, 1997-03). Nothing trims the panel before signal computation.
- Universe (14 funds, BestFolio page verbatim): IVW, IWF, VUG, MGK, VOO, FDVV, VEU, VXUS, IXUS, BND, AGG, LQD, IEI, USMV. T-bill sleeve: BIL.
- Stand-in chains (chain-linked by DAILY returns, never by scaled price levels, so there is no jump at a cutover; the first leg extends back to the source's own inception). Cutovers (fund ← stand-in, date in force):

| Fund | Chain (earliest first) |
|---|---|
| IVW | IVW from 1997-01-01 (no stand-in published) |
| IWF | IWF from 1997-01-01 (no stand-in published) |
| VUG | VIGRX from 1997-01-01; VUG from 2004-01-30 |
| MGK | Raw VUG ticker from 2004-01-30 (LABELED PROXY, D2; NOT the VIGRX-backfilled VUG chain — MGK is absent 1997–2004, first eligible Nov 2004) |
| VOO | VOO from 1997-01-01 (no stand-in published) |
| FDVV | FDVV from 1997-01-01 (no stand-in published) |
| VEU | EFA from 1997-01-01; VEU from 2007-03-08 |
| VXUS | VGTSX from 1997-01-01; VXUS from 2011-01-28 |
| IXUS | VGTSX from 1997-01-01; VXUS from 2011-01-28 (LABELED PROXY, D2) |
| BND | VBMFX from 1997-01-01; AGG chain from 2003-09-29; BND from 2007-04-10 |
| AGG | VBMFX from 1997-01-01; AGG from 2003-09-29 |
| LQD | VWESX from 1997-01-01; LQD from 2002-07-30 (page also names PIGIX before Jul 26, 2002; this build uses VWESX, as validated) |
| IEI | IEF from 1997-01-01; IEI from 2007-01-11 (BestFolio's IEF x0.7 scale factor does not change returns and is not applied) |
| USMV | SPY from 1997-01-01; USMV from 2011-10-20 (BestFolio's SPY x0.75 scale factor does not change returns and is not applied) |

- Month-end closes: last trading day of each month (`resample("ME").last()` on the chain-linked daily panel). The VALUES are the last trading day's closes; the LABELS are calendar month-end dates (e.g. the 2026-10-31 decision label is the Oct 30 close — Oct 31 is a Saturday). Monthly returns from month-end closes.
- T-bill sleeve: BIL total return from 2007-05-30 (first BIL monthly return Jun 2007; May 2007 filled by the French RF); before that the French monthly risk-free rate (BIL did not exist; BestFolio names no pre-2007 cash proxy). FIX (Nov 19, 2026, §4.4 review): the French file is dated by month-START, so its index must be shifted to month-end (`+ MonthEnd(0)`) before `combine_first` with the month-end BIL series — pre-fix the RF leg never aligned and pre-2007 BIL sleeves silently earned 0% (35 pre-2007 decision months held BIL, up to 93% weight). The daily equity curve already used RF via an ffill reindex, so the two paths disagreed; they now agree.
- Cash leg: BIL only (the filter sends a sleeve to T-bills, never to a bond fund).
- Backtest window: first decision month 1997-02; first held month 1997-03; last held month 2026-11 (repo prices end 2026-11-13, so the window ends at the Oct 2026 decision / Nov 13 close — one trading week short of BestFolio's Nov 17 endpoint). N = 357 held months.
- Deviations (from the docstring): (D1) FUND AVAILABILITY: BestFolio lists stand-ins for 9 of the 14 funds but none for IVW, IWF, VOO, FDVV or IXUS, and does not state how the engine treats a fund before it exists. Only funds with ≥ 9 monthly returns are scored; a fund enters the ranking once it has 9 months. CORRECTED Nov 19, 2026 (§4.4 review — the promotion text said only 3 funds were eligible in 1997): SEVEN funds are eligible from the first decision (Feb 1997) — VUG (via VIGRX), AGG and BND (via VBMFX), LQD (via VWESX), USMV (via SPY), VXUS and IXUS (both via VGTSX, history from Apr 1996, so both scored from Jan 1997). Later joiners (first eligible decision month): IVW/IWF Feb 2001, VEU May 2002 (repo EFA starts Aug 2001, not at its 1996 inception), IEI Apr 2003, MGK Nov 2004 (raw VUG only — see D2), VOO Jun 2011, FDVV Jun 2017. (D2) PROXY TICKERS: MGK→raw VUG from Jan 2004 (no VIGRX backfill — MGK is absent 1997–2004 and is not a VUG duplicate), IXUS→VXUS chain (identical scores; IXUS and VXUS always occupy two adjacent rank slots when picked). (D3) STAND-IN SPLICING: chain-linked by daily returns (see above). (D4) FEWER THAN 4 ELIGIBLE: published rank weights renormalized over the available picks (53.3/26.7/13.3 rescaled to sum to 1); the page states no convention. CORRECTED Nov 19, 2026: this NEVER triggers in the actual run — at least 7 funds are eligible at every decision month (min 7 at Feb 1997, max 14); retained as a contingency only. (D5) COSTS: 10bp one-way on traded notional; BestFolio's "up to 3x under stress" scaling is NOT modeled (trigger unpublished); gross-of-costs figures are reported alongside so the sensitivity is visible. (D6) T-BILL SLEEVE: BIL from 2007-05, else French monthly RF — FIXED Nov 19, 2026 (French file is month-start dated; its index is shifted to month-end before combining with BIL — pre-fix the RF leg never aligned and pre-2007 BIL sleeves earned 0%; headline CAGR +0.05pp on common data). (D7) VALIDATION WINDOW: ours ends Nov 13, 2026 vs published Nov 17, 2026.

## Signals (MONTHLY, month-end)

- At each month-end close, for each fund compute the score from month-end closes:
  `score = 0.40 × 1-month total return + 0.30 × 3-month + 0.20 × 6-month + 0.10 × 9-month`
  (multi-period returns compounded from monthly returns). A fund's score is defined only once it has 9 monthly returns (9 months of history); otherwise it is not ranked.
- Rank funds by score descending; hold the best 4.
- Filter (headline mode only): a pick whose month-end close is BELOW the average of its last 6 month-end closes goes to T-bills instead (that sleeve's weight moves to BIL). The comparison uses the fund's own price vs its own 6-month average; a fund with fewer than 6 closes cannot be below its average (comparison is False) and is not filtered.
- Execution: weights decided at month-end close t are held during (t, t+1] (the holding month is the month after the decision). `START = "1997-02-01"` is a cutoff, not a decision date: the first decision month-end is 1997-02-28, first held month 1997-03.
- Costs: 10bp one-way on traded notional, charged in the holding month: `cost = 0.001 × turnover`, where `turnover = 0.5 × Σ|w_new − w_prev|` (decision-weight changes; the first decision's turnover counts its full initial weight). BestFolio's stress scaling to 3x is NOT modeled (D5).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule |
|---|---|
| `sadekdivmom` | Published rule: 40/30/20/10 score, best 4 at 53.3/26.7/13.3/6.7%, 6-month-average T-bill filter — headline mode |
| `sadekdivmom_nofilter` | Diagnostic: no T-bill filter, always holds the best 4 — isolates what the filter contributes |

### Per-mode parameter tables (every `MODE_REGISTRY` entry; shared parameters identical unless listed)

Shared parameters (both modes): universe 14 funds (above); score weights 40/30/20/10 on 1/3/6/9-month total returns; rank weights 53.3/26.7/13.3/6.7% (halving ladder, renormalized if fewer than 4 eligible — never triggers in practice, min 7 eligible); monthly month-end signals, weights decided at month-end t held during (t, t+1]; eligibility ≥ 9 monthly returns; cost 10bp one-way on traded notional, charged in the holding month (stress scaling NOT modeled); window first decision 1997-02-28, first held month 1997-03, last held month 2026-11; T-bill sleeve BIL from 2007-05-30 else French monthly RF (month-end aligned — D6 fix); tickers (role → ticker) are the identity mapping for all 14 funds (BIL is the cash leg in the weights but is not a registry ticker); the registry also carries `freq: "monthly"`, descriptive only — the Algo logic does not read it.

| `sadekdivmom` parameter | Value |
|---|---|
| `filter` | `True` |
| T-bill filter | Pick below the mean of its last 6 month-end closes → that sleeve to BIL |
| Label | "Sadek Diversified Momentum (BestFolio Nov 2026): 40/30/20/10 score, best 4 at 53.3/26.7/13.3/6.7%, 6m-average T-bill filter" |

| `sadekdivmom_nofilter` parameter | Value |
|---|---|
| `filter` | `False` |
| T-bill filter | None — always holds the best 4 funds |
| Label | "Sadek Diversified Momentum, no T-bill filter (diagnostic: always holds the best 4)" |
| All other parameters | Identical to `sadekdivmom` |

## Portfolio construction

- Each month hold the best 4 scored funds at 53.3% / 26.7% / 13.3% / 6.7% (renormalized over fewer picks when fewer than 4 are eligible — never triggers in practice, min 7 eligible). In the headline mode a filtered pick's weight moves to BIL; in the nofilter mode all four weights stay in funds. Weights always sum to 1 (funds + BIL).
- Runner representation (Nov 1, 2026 fix — read before reimplementing `run()`): `run_all_strategies.py` rebuilds returns as `(B.shift(1) * (X − 1)).sum`, so the result MUST carry B/X, and real per-sleeve B/X would rebuild GROSS returns (the 10bp cost lives in `_simulate`, not in any sleeve's price). `run()` therefore returns an `AlgoResult` whose B/X carry the mode's own NET monthly return series on a single synthetic sleeve (`SYNTH`, B = 1.0, X = 1 + net monthly return). SYNTH is a representation, not a holding: the dashboard allocation chart and turnover/tax stats derived from constant B are not meaningful — the real sleeve weights live in `_simulate()["weights"]`. B/X start with a flat 0% lead row at the first decision month-end (1997-02-28), one month before the first held month: the runner's `shift(1)` never earns the first row's return, so without the lead row the first held month (Mar 1997, −3.98%) would be dropped and the runner would record ~11.44% CAGR instead of the validated 11.25% (runner-path rebuild without the lead row, Nov 19, 2026; pre-fix figures were ~11.32% vs 11.17%). With the lead row, runner-rebuilt returns equal the mode's net returns exactly on the common index (max diff 1.1e-16, verified in the CI test and the promotion runner trial). `res.returns` is the true 357-month net series; `res.stats` is computed from it.

## Validation (2026-11-19 re-validation post-D6-fix, monthly signals, 10bp cost, 1997-03 → 2026-11, Nov 13 frozen snapshot; Sharpe vs zero, monthly)

| Mode | Ours net CAGR / vol / Sharpe / monthly MaxDD | $1 → | Gross CAGR / Sharpe |
|---|---|---|---|
| sadekdivmom | 11.25% / 11.80% / 0.97 / −15.15% | $23.87 | 11.83% / 1.01 (cost drag 0.58pp/yr) |
| sadekdivmom_nofilter | 11.67% / 12.25% / 0.97 / −24.74% | $26.68 | 12.22% / 1.01 (cost drag 0.55pp/yr) |

Published (BestFolio, 1997-02-03 → 2026-11-17): 11.3% CAGR, −24.6% MaxDD (daily closes), $1 → $24.03 (2302.7% cumulative); trailing 12m +7.1%, trailing 36m +60.9%. Ours: daily MaxDD −24.68% (daily equity curve, gross of costs — the daily curve does not charge the 10bp turnover cost; cost drag over the COVID drawdown window is 0.15pp, so the net daily MaxDD would be ≈ −24.8%, still within 0.2pp of published); trailing 12m +7.04%, trailing 36m +65.08% (both to Nov 13, not Nov 17 — D7).
Ours vs published (sadekdivmom): CAGR −0.05pp ✓, daily MaxDD −0.08pp ✓, terminal wealth $23.87 vs $24.03 (−0.7%, mostly the Mar-1997 first held month plus the Nov-2026 endpoint difference, D7). The filter trades ~0.4pp/yr for a much shallower MONTHLY drawdown (−15.15% vs −24.74%); daily MaxDD is unchanged — the COVID crash was faster than the filter.
Superseded pre-fix validation (Nov 18, 2026, Nov 10 data, buggy tbill): 11.17% / 0.96 / −15.15%, $23.33 (nofilter 11.64% / 0.96 / −24.74%, $26.44). Fix delta on common Nov 13 data: headline 11.20% → 11.25% (+0.05pp); nofilter unchanged (never holds BIL). Attempt-33 full run (Nov 19, pre-fix code) recorded 11.20% headline — the next full run should record 11.25%.
Page re-read 2026-11-19: headlines unchanged (11.3% / −24.6%); trailing 12m now 8.0% and trailing 36m 60.2% through 2026-11-18 (full backtest 2293.0% cumulative, $1 → $23.93); −10.0% below its high-water mark of 2026-10-06, 43 days ago; longest run below a previous high 3.2 years.
Latest decisions: 2026-09-30: IVW 53.3%, MGK 26.7%, VUG 13.3%, VOO 6.7%. 2026-10-31: USMV 53.3%, FDVV 26.7%, VOO 13.3%, BND 6.7%.

Worst drawdowns (sadekdivmom, daily equity curve, observed): (1) COVID — peak 2020-02-19 → trough 2020-03-19, −24.68%, recovered 2020-07-10: the 6-month-average filter was still fully invested when the market fell ~35% in four weeks; sleeves drained to bills only after the damage. (2) 2022 rate shock — peak 2021-12-27 → trough 2022-06-17, −17.11%, recovered 2024-01-24: bonds and equities fell together; the filter sent sleeves to bills earning ~0% while the ranking kept re-picking the least-bad equity fund. (3) 2025 tariff selloff — peak 2025-02-19 → trough 2025-04-08, −16.77%, recovered 2025-06-26: again faster than the filter. The 2008 financial crisis does NOT make the top 3 (shallower than −16.77%) — the filter DID work there, capping the drawdown well below buy-and-hold equities' ~−50%.

Distinct from `strategy_sadekoom.py` (Sadek's DAILY 3-day-vs-200-day band timer + monthly best-3-of-8 out-of-market rotation) and `strategy_dynamicmacro.py` (Dynamic Macro Allocation — a labeled reconstruction whose rules are NOT public, do-not-attribute). No other library/sandbox file runs this 40/30/20/10-scored, best-4-at-halving-weights, 6-month-average-filter monthly rotation (dedup verified by filename + paper-map grep, 2026-11-18).
