# Can monthly-return rank order reveal a hidden dimension of momentum? — Pätäri, Ahmed, Luukka & Yeomans (2023)

- Authors: E. Pätäri, S. Ahmed, P. Luukka, J. S. Yeomans (2023), North American Journal of Economics and Finance 65, 101884, DOI 10.1016/j.najef.2023.101884.
- Upload verified 2026-10-24: `mainext.pdf` (28 pages, 1,168,649 bytes — filename carried no author/title, renamed on filing to `patari_ahmed_luukka_yeomans_mrro_2023.pdf`); byte-identical copy filed here (sha256 fef5d145e9f9090525011cac64e7f2a330671c00a98b70d83aa2805417702389).
- The PDF ends with a corrigendum (NAJEF 68 (2023) 101985) correcting only the acknowledgements (adds Tuomas Lankinen) — no results change.

## What was implemented

- §3.3 MRRO: T = [11..1], R = [r_{t−12}..r_{t−2}] (11 monthly returns, most recent month skipped), B = rank scores with highest return = 1, MRRO = Spearman(T, B) ∈ [−1, +1]. Unit-checked: monotonically rising returns → +1, falling → −1.
- Decile sorts, top-decile long-only, equal weight; holding periods 1/6/12 months (reformation frequency = holding length, per the paper's "monthly-/semiannually-/annually-updated" portfolios); Novy-Marx & Velikov cost mitigation (hold entrants until below top-30%); 11M-1M controls; EW benchmark of all investable stocks.
- Cost model (labeled simplification of Appendix A): Abdi-Ranaldo half-spread from the prior month's daily H/L/C + 0.12% commission + flat 10 bps impact; cost drag = one-way turnover × trade-weighted average one-way cost at each reformation.

## Deviations (labeled adaptation, not a CRSP replication)

- Universe: S&P 500 PIT members (paper: broad CRSP ordinary common, share codes 10/11). The NYSE bottom-quintile market-cap screen cannot be replicated (no market caps in the panel); S&P membership is stricter and replaces it.
- Price returns, not total returns (no dividends in the panel).
- Window Feb 2016–Oct 2026 (N=129 months) vs paper Jul 1963–Jun 2018 (660 months).
- 6M-1M control not built (11M-1M only); mitigated × holding-length interaction is a labeled reading (hold rule evaluated at reformation dates).
- Stats: standard convention (mean × 12, vol × √12) vs paper's geometric averages + Israelsen refined Sharpe.

## Validation (2026-10-24, S&P 500 PIT, paper stats convention)

MIXED — mechanism partially replicates; the headline annual edge does NOT:

| Mode | Ours CAGR / Sharpe / MaxDD | Paper Table 3 post-cost |
|---|---|---|
| mrro_pure_1m | 8.98% / 0.604 / −28.19% (turnover 53.99%) | pure monthly −1.02% / −0.010 / 54.44% |
| mrro_mitigated_1m | 9.07% / 0.616 / −29.79% (turnover 32.48%) | mitigated monthly 6.52% / 0.091 / 22.00% |
| mrro_pure_6m | 13.52% / 0.842 / −25.98% | pure semiannual 9.43% / 0.251 |
| mrro_mitigated_6m | 13.74% / 0.848 / −25.39% | mitigated semiannual 11.29% / 0.339 / 61.52% |
| mrro_pure_12m | 10.03% / 0.653 / −25.97% | pure annual 13.64% / 0.480 |
| mrro_mitigated_12m | 9.38% / 0.636 / −24.32% | mitigated annual 14.15% / 0.493 / 50.36% |
| mom11_1m / 6m / 12m | 12.87% / 0.733; 15.63% / 0.868; 13.27% / 0.754 | (controls; paper's annual MRRO gross 15.15% was the highest annual top-decile gross) |
| ew_benchmark | 10.81% / 0.715 / −27.36% | 11.86% / 0.377 (monthly); 11.60% (semi); 11.76% / 0.366 (annual) |

What replicates: longer holding beats monthly for MRRO (6m > 1m, as in the paper); mitigation cuts turnover at every horizon (53.99% → 32.48% monthly; pure monthly turnover matches the paper's 54.44% almost exactly); 6m MRRO beats the benchmark (13.52%/13.74% vs 10.81%).
What does NOT: annual MRRO trails the benchmark (10.03%/9.38% vs 10.81%) — the paper's headline (annual mitigated 14.15% significantly beating benchmark 11.76%, p=0.6%) fails on this universe/window; and 11M-1M beats MRRO at every horizon, opposite to the paper's annual ordering. The paper's CRSP result is NOT refuted (different universe/window); the S&P PIT adaptation is what fails at the annual horizon.

- Build: `research/sandbox/sandbox_strategy_mrro.py` (10 modes). Spec: `docs/specs/mrro.md`.
- Dedup: no MRRO/Pätäri build at root or sandbox (grep confirmed; only unrelated "rank order" phrase hits elsewhere).
