# Algorithm Strat: Expected Skewness and Momentum (MAX variant) — Jacobs, Regele & Weber (2016) (eskewmom)

Source: Jacobs, Heiko, Tobias Regele & Martin Weber, "Expected Skewness and Momentum", SSRN 2600014, Aug 2016 draft (first draft May 2014), 40 pp. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2600014
Literature: `docs/literature/jacobs_regele_weber_expected_skewness_2016/` (SSRN PDF ssrn-2600014.pdf + source.md).
Build: `research/sandbox/sandbox_strategy_eskewmom.py`.
Status: sandbox only. FAITHFUL RECONSTRUCTION of the paper's baseline MAX-variant rule; verdict honest NEGATIVE — the mechanism is inverted on S&P 500 PIT 2016–2026 (enhanced −0.57%/mo, weakened +1.15%/mo, the mirror image of the paper). Do NOT promote the enhanced modes on these numbers.

## Attribution correction

This is Jacobs, Regele & Weber — NOT Gulen & Petkova. Petkova is only thanked in the acknowledgements. The strategy file's docstring carries the correction.

## Data

- `data/sp500_ohlcv.parquet` (daily FMP closes, split-adjusted, NOT dividend-adjusted; 2015-01-02 → 2026-10-09; 786 tickers). Price returns only, vs the paper's CRSP total returns — small, roughly symmetric drag on a 1-month long-short.
- `data/membership/sp500.csv` (PIT membership spells; `date_added` / `date_removed`).
- `data/fundamentals_pit_q.csv` (quarterly `weightedAverageShsOutDil`, PIT by `acceptedDate`) — VW market caps only. Symbols use the dash convention (BRK-B); mapped to the price panel's dot convention (BRK.B). PIT panel built by forward-filling the wide shares panel BEFORE reindexing to month-ends (reindex-with-ffill alone takes exact filing-date matches verbatim, NaN included — that bug initially left ~37.6 of ~38.6 leg names without mcap; after the fix, avg missing-mcap is 0.3 names/formation).
- `data/french_ff5_monthly.parquet` (FF3/FF5 alphas; index is month-start, shifted to month-end for the join; n=126 — Sep 2026 has no FF row yet).

## Signals (monthly, month-end formation)

At each month-end m (first formation 2016-02-29; 128 formations to 2026-09-30):

- **MAX** = maximum daily return during month m (the skip month), Bali et al. (2011) eq. (1).
- **Formation return** = 12-month cumulative return over months m-12..m-1 = close(m-1)/close(m-13) − 1.
- **Eligibility:** PIT member at m; close at m ≥ $5 (paper's filter); valid closes at month-ends m-13 and m-1; ≥ 15 valid daily returns in the skip month. Avg 473 eligible names/formation.
- **Dependent 5×5 sorts:** quintiles on MAX first (rank-first assignment, deterministic), then quintiles on formation returns WITHIN each MAX quintile. Winners = return-Q5, losers = return-Q1.
- **Hold:** month m+1. Weights set at the month-end close, effective the next trading day (B.shift(1) convention); monthly rebalance; dollar-neutral $1 long / $1 short. A name that stops trading mid-hold contributes 0 thereafter (repo convention). No transaction costs, no borrow cost (paper likewise reports gross).

## Modes (one row per mode; modes are never collapsed)

| Mode | Long leg | Short leg | Weighting |
|---|---|---|---|
| `eskew_enh_ew` | winners, MAX-Q1 (lowest skew) | losers, MAX-Q5 (highest skew) | EW |
| `eskew_enh_vw` | winners, MAX-Q1 | losers, MAX-Q5 | VW (mcap at formation) |
| `eskew_weak_ew` | winners, MAX-Q5 | losers, MAX-Q1 | EW |
| `eskew_reg_ew` | winners, MAX-Q3 (mid-skew) | losers, MAX-Q3 | EW (plain-momentum benchmark) |

## Portfolio construction

- Legs average ~19.1–19.4 names each. EW: 1/n per name within a leg. VW: market-cap weights within a leg (close × latest PIT shares).
- Equity is the compounded daily long-short return in calendar time; monthly stats are compounded from daily within each hold month. The formation month's bucket (zero) and any trailing partial month are dropped: 127 hold months, 2016-11 → 2026-09.

## Validation (2026-10-28; S&P 500 PIT; 127 hold months)

| Mode | Ours avg/mo (t) / FF3 alpha (t) / FF5 alpha / CAGR / Sharpe / MaxDD | Published (1927–2011, Table 2) |
|---|---|---|
| eskew_enh_ew | −0.57% (−0.81) / +0.05% (0.09) / +0.03% / −10.12% / −0.25 / −74.25% | EW raw +1.90%, FF3 +2.55%, 5F +2.58% |
| eskew_enh_vw | −0.69% (−0.98) / −0.38% (−0.59) / −0.42% / −11.42% / −0.30 / −76.29% | VW raw +1.65%, alphas 2.14–2.36% |
| eskew_weak_ew | +1.15% (+2.03) / +0.49% (0.92) / +0.57% / +11.95% / +0.63 / −29.54% | EW raw +0.21% (CAPM 0.00%, FF3 0.12%) |
| eskew_reg_ew | +0.31% (+0.79) / +0.33% (0.94) / +0.35% / +2.60% / +0.24 / −40.00% | EW 0.93% / VW 0.81% raw |

Closest published comparator for a large-cap build is the paper's big-stock split: enhanced FF3 alpha +1.87%/mo (regular 0.97%, weakened 0.24%). Ours is nowhere near it on any metric.

## The 5×5 cell pattern (paper Table 2 Panels C/D analog; avg next-month EW return)

| MAX quintile | Winners | Losers | W−L |
|---|---|---|---|
| Q1 (lowest skew) | +0.94% | +0.53% | +0.41% |
| Q2 | +0.76% | +0.77% | −0.01% |
| Q3 | +0.91% | +0.61% | +0.30% |
| Q4 | +1.10% | +1.07% | +0.04% |
| Q5 (highest skew) | +1.66% | +1.44% | +0.21% |

The paper's pattern is the opposite: loser returns DECLINE monotonically across skewness quintiles (the short leg drives the profit). Ours RISE monotonically for both winners and losers — high-MAX stocks rebound/continue upward. Enhanced (W-Q1 − L-Q5) = −0.50%; weakened (W-Q5 − L-Q1) = +1.12%; regular (Q3) = +0.30%. Plain pooled momentum W−L = +0.09%/mo.

## Sensitivity checks (labelled; run as /tmp diagnostics, not committed)

- **MAX timing:** measuring MAX in the last formation month (m−1) instead of the skip month (m) does NOT flip the sign — enhanced −0.95%/mo, weakened +1.13%/mo, regular +0.29%. (Reevaluation audit 2026-10-28 re-implementation; the builder's /tmp diagnostic had recorded −0.88%/mo — 7 bp gap, same sign and conclusion, cause unidentified.) The inversion is not a timing-alignment artefact.
- **Independent sorts (paper Table 7, spec 2):** enhanced EW −0.35%/mo, VW −0.37%; weakened EW +1.14%/mo. Not a dependent-sort artefact.
- **Reverse sorts (paper Table 7, spec 1 — returns first, then MAX within):** enhanced EW −0.90%/mo, weakened +0.94%/mo. Not a sort-order artefact.
- **ESKEW-lite — Boyer-style predicted skewness instead of MAX (audit 2026-10-28):** 24-month rolling FF3 residual idiosyncratic vol/skewness, cross-sectional prediction from lagged ivi/isi only, no X characteristics (labelled simplification; faithful 60-month ESKEW needs 120 months of history — see Deferred). 92 formations 2019-01..2026-08: enhanced −0.61%/mo, weakened +0.93%/mo, regular +0.13%/mo on hold months 2019-02..2026-09, vs the MAX baseline −0.65%/mo and +1.53%/mo on the same window. Not a MAX-proxy artefact — the inversion survives a regression-predicted skewness sort.
- **5×5 cell table:** independently recomputed in the audit — matches the table above exactly.
- **Subperiods (paper timing):** enhanced −0.50% in 2016–2020 and −0.50% in 2021–2026; weakened +0.28% then +1.82%. The loser-return pattern rises with skewness in both subperiods. Not one episode.
- **MAX spot check:** AAPL Dec 2020 max daily return +5.01% on 2020-12-15 (22 valid days) — matches the manual computation.

## Deferred: Boyer et al. (2010) ESKEW variant

Expected skewness from 60-month rolling FF3 regressions (paper Table 7, spec 4; enhanced FF3 alpha 1.61%, weakened 0.32%, 1961+). NOT built. CORRECTION (reevaluation audit 2026-10-28): daily FF3 factors DO exist in the repo (`data/french_ff5_daily.parquet`, 1963-07-01..2026-08-31) — the earlier "not cached" reason was wrong. The real blocker is panel length: 60-month rolling idiosyncratic moments plus 60-month-lagged predictors need 120 months of daily history, and the price panel starts Jan 2015, so the first faithful formation would be Jan 2025 (~20 hold months — too thin to test anything). A simplified 24-month-window, no-X ESKEW-lite was run as an audit diagnostic (see Sensitivity checks) and does not restore the paper's pattern. Do not build the faithful 60-month version without a longer price panel.

## Drawdowns (observed, monthly equity)

- Enhanced EW: peak 31 Mar 2020 → trough 31 Aug 2026, −74.25%, not recovered (grinding bear after the +41.8% Mar 2020 COVID-crash month; worst months Apr 2020 −23.0%, Nov 2020 −26.4% vaccine-news momentum crash). Second: peak 31 Oct 2017 → trough 31 Dec 2019, −29.89%, recovered Mar 2020. Third: peak 31 Mar 2016 → trough 31 Jan 2017, −14.79%.
- Enhanced VW: peak 31 Oct 2020 → trough 31 Aug 2026, −76.29%, not recovered.
- Weakened EW: peak 31 May 2018 → trough 30 Jun 2022, −29.54%, recovered 30 Jun 2025 (7-year round trip). Single-month flash: −28.65% in Jul 2026 alone, recovered Sep 2026 (+19.0%).
- Regular EW: peak 30 Sep 2020 → trough 28 Feb 2023, −40.00%, recovered 30 Sep 2025.

## Caveats (do not remove)

- Honest NEGATIVE, not a failed build: the rule is implemented faithfully (dependent 5×5 sorts, 12-mo formation, 1-mo skip with MAX measured in the skip month, 1-mo hold) and the inversion survives the timing sensitivity and both subperiods. The plausible mechanism (labelled inference): in modern large caps MAX behaves like a short-term continuation/rebound signal (positive earnings surprises, oversold bounces), not the lottery-overpricing proxy of Bali et al. (2011); the MAX anomaly is documented to have decayed post-publication, and the S&P 500 universe excludes the small lottery stocks where the paper's effect concentrates.
- The weakened corner's +1.15%/mo (t=2.03) is the same inversion, not a standalone signal — do not trade it as "weakened momentum works"; it is momentum among high-MAX winners minus low-MAX losers, i.e. a bet that MAX predicts positive returns, which is the opposite of the paper's theory.
- Gross of transaction and borrow costs; price returns only (no dividends); S&P 500 PIT only (~473 eligible names vs the paper's whole CRSP cross-section with NYSE breakpoints and a ~50% firm-month exclusion).
- sandbox_strategy_maxreversal.py (Chen et al. 2025) uses Bali MAX only as a filter for weekly reversal — a different construction, not a duplicate.
