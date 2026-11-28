# Algorithm Strat: Absolute Strength Momentum — Gulen & Petkova (SSRN 2638004) (absmom)

Source: Huseyin Gulen (Purdue) & Ralitsa Petkova (Case Western), "Absolute Strength: Exploring Momentum in Stock Returns", SSRN abstract 2638004, first posted Aug 2015; July 2018 draft (73 pp).
Literature: `docs/literature/gulen_petkova_absolute_strength_2015/` (source.md + paper-extract.md + SSRN abstract page; NO PDF — the SSRN Delivery.cfm download now 302-redirects to the abstract page, the direct .pdf form 404s, and the only indexed mirror returns S3 AccessDenied; see source.md).
Build: `research/sandbox/sandbox_strategy_absmom.py` (sandbox-only; NOT promoted; no paper-map row).
Status: SANDBOX, 2026-10-28. **LABELED SHORT-HISTORY VARIANT, verdict MIXED** — the absolute-breakpoint classification validates structurally and beats relative momentum directionally on the variant window, but the paper's headline KS-D gate backfires in-window, the min-30 appendix variant is mostly cash, all alphas are insignificant, and no mode approaches the paper's 1965-2016 magnitudes. It is NOT a replication of the paper's 1965-2016 results and must never be presented as one: the paper's breakpoints pool 38 years of prior same-calendar-month returns (1927-1964 burn-in); this variant pools from panel start (2015) with a ~2-year burn-in, and only 2017-2026 overlaps the paper's window. Promotion is Maulin's call; the variant label and the MIXED verdict must travel with any promotion.

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (PIT S&P 500 daily closes, 2015-01-02 → 2026-10-09; 786 tickers), resampled to month-end closes. The partial final month-end (Oct 2026 — last daily close Oct 9) is dropped, so month-ends run Jan 2015 → Sep 2026 (141).
- PIT membership from `data/membership/sp500.csv` (~505-508 members/month) — the survivorship control, replacing the paper's CRSP common-stock universe (D1).
- Market cap = month-end close × latest PIT diluted shares outstanding (`weightedAverageShsOutDil`, `data/fundamentals_pit_q.csv`, `acceptedDate <=` formation month-end, built locally via `stock_pit.load_symbol_quarters()` + `merge_asof` so the shared `stock_pit_panels.pkl` cache is NOT touched). Stocks without shares data stay in the breakpoint/KS pools but are excluded from legs (55 leg-candidate exclusions across all formations; 490/507 members covered in Jan 2017, 504/505 by Dec 2024) (D4).
- T-bill leg: BIL monthly returns from `data/taa_prices.csv` (1-mo T-bill proxy, D6). SPY benchmark from the same file (SPY is not in the PIT stock panel).
- FF3 alpha: `data/french_ff5_monthly.parquet` (Mkt-RF/SMB/HML/RF, % units; panel ends Aug 2026, so the alpha regression uses 115 of 116 held months).
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored; the strategy self-loads all five sources above. If a registered file is missing/empty it fails loudly naming the manual rebuild step.
- Deviations (from the docstring): (D0) short history — cutoffs rest on ~1/20th of the paper's history, first classified formation Jan 2017; (D1) PIT S&P 500 instead of CRSP all-stocks; (D2) price-only, no dividends; (D3) window Feb 2017–Sep 2026 — the 2009 momentum crash is outside it; (D4) diluted-shares market cap, ~3% early coverage gap; (D5) no delisting returns, missing holding-month prices dropped with weights renormalized; (D6) BIL as T-bill proxy; (D7) KS-D gate needs ≥12 prior D values before arming (armed from Feb 2018 held months; before that `absmom` behaves as `nogate`); (D8) month-end-close execution, gross of costs.

## Signals (monthly, month-end formation)

- Formation month-end F = end of the skipped month (paper month t-1). Ranking window = the 11 monthly returns ending at F-1: r11 = close(F-1)/close(F-12) − 1, computed as the product of the available monthly returns in the window (≥8 of 11 required; a return spanning a missing month-end is NaN, never padded).
- Eligibility: PIT member at F, price at F ≥ $1, ≥8 valid monthly returns in the window. Average 478.3 eligible/month.
- Breakpoints: 10th/90th percentiles of the pooled distribution of all PRIOR same-calendar-month 11-mo cumulative returns (e.g. every January formation ranks against all prior January formations), recursively updated; the current formation joins the pools only after classification (no lookahead). Average winner cutoff +40.3% / loser cutoff −21.7% (paper: +63.8% / −43.1% — the variant's bar is much lower: large caps + short history + bull-market pool). Cutoffs drift up as the pool grows (winner 33.7% in 2017-19 → 44.8% in 2024-26).
- Classification: r11 ≥ P90 → absolute winner (P10); r11 ≤ P10 → absolute loser (P1). Legs unequal by construction (avg 72.7 winners / 57.2 losers).
- KS-D: D = max |F_ranking − F_historical|, two-sample KS distance between the current ranking cross-section and ALL prior 11-mo returns (all calendar months pooled — paper §2.3, NOT the same-calendar-month pool used for breakpoints). Gate threshold = 80th percentile of prior D values (expanding history, ≥12 values to arm). Mean D 0.179, max 0.542 (Apr 2021).
- Holding month = the calendar month after F; leg returns are value-weighted (weights = market cap at F) over close(F) → close(F+1). Hedge return = R_win − R_los (dollar-neutral, +1/−1). T-bill months earn the BIL monthly return.
- First classified formation Jan 2017; first held month Feb 2017; last held month Sep 2026; 116 held months.

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Per-mode parameters |
|---|---|---|
| `absmom` | Headline (paper Table 1): long P10 / short P1; T-bill when KS-D is in its highest quintile of its own history, else hedge | KS-D gate, armed after ≥12 prior D values (from Feb 2018 held months); T-bill months 17.2% (20/116) |
| `absmom_nogate` | Same legs, no gate: hedge every month | T-bill only if a leg is empty (feasibility) — 1 month (May 2021: 288 winners, 0 losers) |
| `absmom_min30` | Appendix variant (paper §2.5 + Table A1): hedge only when BOTH legs have ≥30 firms, else T-bill | Min-30 rule; T-bill months 60.3% (70/116) — the rule binds constantly in a ~500-stock universe |

Each mode carries its own `"tickers"` dict (panel/membership/tbill/factors roles); logic reads config, never literals. One leg-empty month (May 2021) forces T-bills in all modes.

## Portfolio construction

- Monthly rebalance at month-end closes; dollar-neutral long/short (value-weighted legs) or 100% BIL in gate months. Gross of transaction costs (paper Table 1 convention); no leverage beyond the 100%/100% hedge.
- RelMom analog (main() context only, NOT a mode): top/bottom decile of the CURRENT cross-section's r11, value-weighted, no gate — the paper's comparison strategy on the identical universe/window.

## Validation (2026-10-28, variant window Feb 2017–Sep 2026, 116 held months, monthly, gross)

| Mode | Ours mean / Sharpe(mo) / FF3 α | Ours CAGR / MaxDD / Final |
|---|---|---|
| absmom | +0.70%/mo (t 1.00) / 0.09 / +0.35% (t 0.54) | +5.22% / −58.85% / 1.64x |
| absmom_nogate | +1.39%/mo (t 1.89) / 0.18 / +1.01% (t 1.48) | +13.81% / −40.10% / 3.49x |
| absmom_min30 | +0.30%/mo (t 0.67) / 0.06 / −0.03% (t −0.06) | +2.23% / −34.82% / 1.24x |
| RelMom analog | +0.90%/mo (t 1.20) / 0.11 / +0.53% (t 0.75) | +7.10% / −55.55% / 1.94x |
| SPY (same window) | — | +15.12% / −23.93% / 3.90x |

Published (1965-2016 / 2000-2016 — DIFFERENT window and universe, directional reference only): AbsMom raw +2.27% / +1.69%/mo, FF3 α +2.50% / +1.86%/mo, monthly Sharpe 0.34 / 0.20, $1 → $317,194 vs RelMom $5,853. German replication (brief-supplied, not re-verified against the July 2018 text): mean 2.17%/mo, α 1.79% (t 3.51), Sharpe 0.20.

What validates structurally: cutoffs always positive/negative and stable-ish; legs unequal by construction; absolute beats relative directionally on the same window (nogate +1.39% vs RelMom +0.90%/mo; α +1.01% vs +0.53%) — the paper's core claim at ~1/3 its 1965-2016 spread, statistically insignificant. What fails in-window: the KS-D gate — in its 20 gated months the hedge would have earned +4.35%/mo (positive 16/20), so the gate cost −0.69pp/mo vs nogate and deepened MaxDD (−58.85% vs −40.10%); gated months cluster Apr–Nov 2021 (reopening rally), where the distribution shift signaled continuation, not reversal. The min-30 rule sat out months when the hedge earned +2.01%/mo on average. Worst months are all loser-rebound months: Feb 2021 −21.03% (win −2.48%, los +18.55%; KS-D 0.074 vs 0.217 threshold — gate did NOT fire, the paper's Jan-2001 blind spot reproduced), Jul 2024 −18.03%, Jul 2026 −15.26%, Nov 2020 −13.95%. Worst drawdowns: absmom peak 2020-07 → trough 2023-03, unrecovered at Sep 2026; nogate peak 2020-08 → trough 2021-03, recovered 2024-06; min30 peak 2020-08 → trough 2022-02, recovered 2026-04. Re-run reproduces all numbers exactly (deterministic; verified by the CI test's re-run check).

Reevaluation 2026-10-28 (genuine second look; auditor variants from /tmp, not committed): the gate backfire is robust, not threshold luck — top-decile gate (p90) +1.06%/mo (t 1.47), CAGR +9.60% (gated-month hedge +3.89%/mo, 9/11 positive); top-quartile (p75) +0.55%/mo (t 0.82), CAGR +3.64% (gated-month hedge +3.92%/mo, 20/27); rolling-60m D history, q80 +0.68%/mo (t 0.96), CAGR +4.86% (gated-month hedge +4.98%/mo, 15/18). Breakpoint-pool sensitivity on the same Feb 2017–Sep 2026 window: all-months pooled breakpoints nogate +1.11%/mo (t 1.51), CAGR +10.02% vs same-calendar-month +1.39%/mo (t 1.89); gated under the all-months pool +0.34%/mo (t 0.50). Paper's fixed cutoffs (+63.8%/−43.1%) nogate +1.14%/mo (t 1.07), vol 12.05%, MaxDD −68.01%, legs thin (24.1 winners / 9.3 losers). Min-stocks rescaled to universe size (min-5, ~1% of 500) +1.14%/mo (t 1.59), CAGR +10.69%, T-bill 11.2% — better than min-30 (+0.30%/mo) but still below nogate; min-10 +1.04%/mo. No code bug found; gate construction matches §2.3/§2.4 as written. Verdict MIXED STANDS, hardened: the KS-D gate is refuted on this window under every threshold, history, and breakpoint pool tried.

## Flags owed

- MIXED verdict — do not promote the headline `absmom` mode as validated: on this window the KS-D gate destroys value. The 2009 crash episode that motivates the gate is outside the window, so the gate is refuted on this window only, not in general; a longer-history test (pre-2015 data) is the only way to settle it.
- The min-30 threshold does not transfer across universe sizes (30 = 6% of a 500-stock universe vs 1% of CRSP's ~3,000); any promotion of `absmom_min30` would need a rescaled threshold (e.g. proportional to universe size) — not implemented, would be a new variant.
- Cutoffs (+40.3%/−21.7%) are far below the paper's (+63.8%/−43.1%): a large-cap, short-history, bull-market pool. If the panel ever extends back before 2015, the cutoffs should be re-checked for drift toward the paper's levels.
- No PDF in the literature folder (SSRN download blocked from this environment; mirror access-denied). A logged-in SSRN download can replace paper-extract.md with the PDF.
- Two appendix table captions in the July 2018 text state the KS-D gate inverted ("buys whenever D is large"); the main text is unambiguous the other way and that is what is implemented — noted in the docstring's PAPER-UNIQUE ITEMS.
