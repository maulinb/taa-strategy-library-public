# Algorithm Strat: EqER Carry — Rubaszek, Beckmann, Ca' Zorzi & Kwas (2025) (eqercarry)

Source: Rubaszek, Beckmann, Ca' Zorzi & Kwas (2025), Open Economies Review 36(4), DOI 10.1007/s11079-024-09795-0; free full text ECB Working Paper 2731 (Sep 2022).
Literature: `docs/literature/rubaszek_eqer_carry_2025/` (ECB WP 2731 PDF + source.md).
Build: `strategy_eqercarry.py`.
Status: promoted to root. LABELED RECONSTRUCTION (PPP variant only — BEER NOT BUILT; monthly cadence; 3M-rate forward proxy), verdict VALIDATED-STRUCTURAL — ranking and magnitudes replicate on the common window; MaxDD tail is ~2x the paper's (disclosed).

## Data

- `data/countrymom_fx.csv` (monthly spot month-end, USD per foreign, + 3M interbank rates % p.a., 1971–2026; EUR pre-1999 = DEM-derived; GBP/EUR 3M rates end Jan 2026; rates are ffilled(limit=1) panel-wide, covering the single interior US gap (Apr 2020) plus JPY gaps Jun 1985 and Jun 1986).
- `data/countrymom_macro.csv` (OECD MEI CPI, foreign G-10; EUR HICP from 1996-12, German CPI before; foreign CPI stale after Dec 2023; JPY CPI stops Jun 2021 — JPY drops out of the cross-section from Jul 2021).
- `data/eqercarry_us_cpi.csv` (FRED CPIAUCSL, monthly NSA, 1947–2026-09; built 2026-10-28 by `data/pull_eqercarry_us_cpi.py` via the public fredgraph.csv endpoint, no API key). The repo macro panel has no US CPI column, so the real exchange rate needs this cache; the strategy fails loudly naming the builder if it is missing.
- Cache registration: `data/ensure_cache.py` lines 181-185 register all three CSVs (`countrymom_macro.csv`, `countrymom_fx.csv`, `eqercarry_us_cpi.csv`); the strategy itself never calls `ensure_cache()` and loads the CSVs directly.

## Signals (formation at month-end t, held through month t+1)

- Log real exchange rate: q_it = log(S_it) + log(P_it) − log(P_US,t), S = USD per foreign; USD q = 0.
- PPP equilibrium (paper eq. 1): q_it^PPP = expanding mean of q_i with a 20-year (240-month) initial window; first formation Dec 1990. Misalignment mis_it = q_it^PPP − q_it (long undervalued).
- Forward premium proxy: xC_it = (r_i − r_US)/12 (monthly fraction of the 3M annual rate; the paper uses 1Q forward premia from Refinitiv — labeled deviation D3).
- Half-life signal (paper eqs. 6–7): xHL = δ·mis + xC, δ = 1 − 2^(−1/(12·HL)) per month; HL3 δ = 0.01907, HL10 δ = 0.00576 (paper's quarterly δ = 1 − 2^(−1/(4·HL))).
- Benchmarks: value xV = −(q_{t−1} − q_{t−61}) (paper: 5-year change, quarterly q_{t−1} − q_{t−20}); momentum xM = log S_t − log S_{t−1} (paper: quarterly change) — a 1-month lookback, i.e. a lookback shortening, not merely a rescaling to months.
- Half-life signal is additive: xHL = δ·mis + xC — high-yielding and/or undervalued, the sum deciding, not a both-conditions filter. The "small δ tilt" story is exact in return space and for linear weights, where signal magnitude carries through to weights; rank/MinMax weightings discard signal magnitude, so there the tilt acts only through ordering / basket membership.
- Same-month CPI: signals use month-t CPI with no lag and no publication delay — a backtest convention, not a claim that CPI was available at formation.
- Currency excess return (paper eq. 3, CIP proxy): R_i = (S_{t+1}/S_t)(1 + r_i/12)/(1 + r_US/12) − 1 for a long foreign currency; a short position earns −R_i; USD R = 0. Computed per currency — a currency with a missing input that month gets NaN, the rest of the cross-section still trades.
- Monthly cadence (paper: quarterly) — labeled deviation D2. A month trades only if ≥ 9 currencies have a signal and (nearly) all intended trades have a return; months with only the USD leg (missing rates/CPI) are skipped, never booked as 0.0%.

## Modes (one row per mode; modes are never collapsed)

| Mode | Signal | Weighting | Note |
|---|---|---|---|
| `eqer_ppp_rank` | EqER PPP | Rank (eq. 8) | Paper's EqER PPP |
| `eqer_ppp_lin` | EqER PPP | Linear (eq. 9) | Table 6 robustness |
| `eqer_ppp_minmax` | EqER PPP | MinMax (3 baskets) | Table 6 robustness |
| `hl3_ppp_rank` | HL3 PPP | Rank | Paper headline |
| `hl3_ppp_lin` | HL3 PPP | Linear | Table 6 robustness |
| `hl3_ppp_minmax` | HL3 PPP | MinMax | Table 6 robustness |
| `hl10_ppp_rank` | HL10 PPP | Rank | Paper headline |
| `hl10_ppp_lin` | HL10 PPP | Linear | Table 6 robustness |
| `hl10_ppp_minmax` | HL10 PPP | MinMax | Table 6 robustness |
| `carry_rank` | Carry | Rank | Paper benchmark C |
| `carry_lin` | Carry | Linear | Table 6 robustness |
| `carry_minmax` | Carry | MinMax | Table 6 robustness |
| `value_rank` | Value | Rank | Paper benchmark V |
| `momentum_rank` | Momentum | Rank | Paper benchmark M |

BEER modes are NOT built: the BEER equilibrium (paper eq. 2, q^BEER = μ_i + α1·gdp + α2·nfa + α3·tot, panel FMOLS) needs quarterly relative per-capita GDP (PPP), NFA/GDP and terms of trade, none of which exists in any repo cache. No BEER mode is shipped and no BEER number is claimed.

## Portfolio construction

- Rank weights (eq. 8): w = c·(rank(x) − mean rank); linear (eq. 9): w = c·(x − x̄); MinMax: top 3 long 1/3 each, bottom 3 short −1/3 each, middle flat (4 at 10 signals, 3 at 9 signals). In all three schemes c is scaled so the long side sums to +1 and the short side to −1 (gross 2) — and that +1/−1 includes the USD numeraire leg (signal 0, return 0) in the signal row, so traded foreign gross is < 2 whenever USD carries non-zero weight. The ≥ 9-signal trading rule counts the USD leg, so effectively 8 foreign + USD.
- EUR CPI splice (D4): HICP from 1996-12; before that, German CPI growth rates chained backwards onto the HICP level (no level jump). The paper uses a PPP-GDP-weighted 11-country average pre-1999.
- No transaction costs (paper's headline Sharpes are gross too; its Table 6 costs panel cuts Sharpe by ~0.03).

## Validation (2026-10-28, main() output)

Paper (1995Q1–2021Q1, quarterly, rank weights): C 3.38%/0.41; EqER PPP 1.61%/0.24; HL3 PPP 3.00%/0.39; HL10 PPP 4.03%/0.47; V 2.20%/0.28; M −0.72%/−0.10. 2010–2020: C 0.27; HL3 PPP 0.10; HL10 PPP 0.46.

Ours, COMMON window (formations Jul 1999–Dec 2020, N=258 — first full-10 month through the paper's end; the per-mode FULL rows use different samples and are not comparable):

| Mode | Ours mean | Ours SD | Ours Sharpe | Paper mean | Paper Sharpe |
|---|---|---|---|---|---|
| carry_rank | 2.68% | 7.17% | 0.373 | 3.38% | 0.41 |
| eqer_ppp_rank | 1.92% | 6.10% | 0.315 | 1.61% | 0.24 |
| hl3_ppp_rank | 2.77% | 5.88% | 0.471 | 3.00% | 0.39 |
| hl10_ppp_rank | 3.86% | 7.04% | 0.548 | 4.03% | 0.47 |
| value_rank | 1.22% | 7.51% | 0.162 | 2.20% | 0.28 |
| momentum_rank | 0.01% | 6.94% | 0.001 | −0.72% | −0.10 |

HL edge over carry: ours +0.10 Sharpe (HL3) / +0.18 (HL10) vs paper −0.02 / +0.06. Ranking preserved exactly: HL10 > HL3 > carry > EqER > value > momentum. MinMax weighting is the best HL3/HL10 variant here (COMMON Sharpe 0.574 / 0.552); linear is best for carry (0.477).

2010–2020 subsample (N=132): carry 0.085 (paper 0.27); HL3 PPP 0.051 (paper 0.10); HL10 PPP 0.325 (paper 0.46); EqER PPP −0.085 (paper −0.11). Weaker post-2010 in both, HL10 still the most stable — the same pattern as the paper.

Full-sample carry rank (Jan 1982–Feb 2026, N=529): mean 3.24%, Sharpe 0.431 (paper 3.38% / 0.41) — the closest single-number match in the build.

Verdict VALIDATED-STRUCTURAL: the construction (recursive PPP mean, calibrated half-life tilt, rank weights) replicates in direction and rough magnitude on the comparable window; exact numbers differ due to monthly vs quarterly cadence, the 3M-rate proxy, and the 1999–2020 vs 1995–2021 window. BEER unvalidated by design (not built).

## Results (FULL per-mode samples — not comparable across modes)

| Mode | Sample | N | Mean | CAGR | Sharpe | Skew | MaxDD |
|---|---|---|---|---|---|---|---|
| eqer_ppp_rank | Dec 1990–Dec 2023 | 397 | 1.39% | 1.22% | 0.229 | +0.01 | −17.65% |
| eqer_ppp_lin | Dec 1990–Dec 2023 | 397 | 1.50% | 1.29% | 0.227 | +0.06 | −17.43% |
| eqer_ppp_minmax | Dec 1990–Dec 2023 | 397 | 0.76% | 0.52% | 0.110 | +0.03 | −27.82% |
| hl3_ppp_rank | Dec 1990–Dec 2023 | 397 | 2.22% | 2.04% | 0.348 | −0.43 | −22.92% |
| hl3_ppp_lin | Dec 1990–Dec 2023 | 397 | 2.52% | 2.28% | 0.346 | −0.46 | −29.08% |
| hl3_ppp_minmax | Dec 1990–Dec 2023 | 397 | 3.09% | 2.90% | 0.453 | −0.39 | −19.96% |
| hl10_ppp_rank | Dec 1990–Dec 2023 | 397 | 3.37% | 3.13% | 0.449 | −0.75 | −30.43% |
| hl10_ppp_lin | Dec 1990–Dec 2023 | 397 | 3.11% | 2.79% | 0.373 | −0.91 | −30.87% |
| hl10_ppp_minmax | Dec 1990–Dec 2023 | 397 | 3.80% | 3.55% | 0.487 | −0.60 | −29.16% |
| carry_rank | Jan 1982–Feb 2026 | 529 | 3.24% | 3.00% | 0.431 | −0.92 | −29.74% |
| carry_lin | Jan 1982–Feb 2026 | 529 | 4.18% | 3.89% | 0.498 | −0.99 | −30.81% |
| carry_minmax | Jan 1982–Feb 2026 | 529 | 3.71% | 3.46% | 0.479 | −0.74 | −29.45% |
| value_rank | Jan 1982–Jan 2024 | 505 | 2.51% | 2.27% | 0.347 | +0.54 | −21.73% |
| momentum_rank | Jan 1982–Feb 2026 | 529 | 0.21% | −0.01% | 0.031 | +0.13 | −38.95% |

## Drawdown anatomy (observed)

- 2007-05 → 2008-12 dominates every mode (carry −29.74%, HL10 −30.43%): a slow grind into the GFC then the crash leg (worst month Sep 2008: carry −10.9%, HL10 −11.7%; worst quarter Q3 2008: carry −18.9% vs paper's worst quarter −16.74%). The paper's MaxDDs (−16.9% carry, −15.7% HL10) are roughly HALF ours — quarterly sampling was checked and does not explain it (−28.78% quarterly-sampled for carry). Plausible contributors: monthly vs quarterly rebalancing through 2007–08, and the 3M-interbank forward proxy during the late-2008 LIBOR-OIS blowout. Do not quote the paper's −15% MaxDD for this build.
- 1992-06 → 1995-02 is HL3's worst (−22.92%): ERM crisis + 1994 bond rout; worst month Feb 1995 (−7.9% HL3). HL10's slower loading rode through 1992–95 better.
- 1998-07 → 1998-11 (LTCM/Russia): worst month Sep 1998 (carry −7.5%); sharp V-recovery within ~2 quarters.
- Post-2010 drawdowns are shallower (2010–2020 MaxDDs −13% to −18%) but so are the returns — the edge compresses rather than crashes.

## Open items

- BEER build needs vendored fundamentals (quarterly per-capita GDP PPP, NFA/GDP, ToT for 9 economies, 1975–2020) + panel FMOLS estimation — a separate data project; not attempted here.
- Refresh stale CPI: foreign CPI ends Dec 2023, JPY CPI Jun 2021 — re-run `python3 data/pull_countrymom_macro.py --force` (repo builder; not run during this build because a full-library run was in parallel).
- Two bugs found and fixed during this build (both in the strategy file, before final numbers): (1) whole-row return skip fabricated USD-only 0.0% months wherever any rate was missing — now per-currency; (2) a CPI ffill extended stale CPI two months past its last valid month — removed.
