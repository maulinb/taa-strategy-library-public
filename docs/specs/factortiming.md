# Algorithm Strat: Factor Timing with Transaction Costs (factortiming)

Source: Lalwani & Gunturu (2026), revised manuscript for Borsa Istanbul Review (SSRN 7634558).
Literature: `docs/literature/lalwani_gunturu_factortiming_2026/`. Build: `research/sandbox/sandbox_strategy_factortiming.py`.
Status: sandbox only. PARTIAL — sample-covariance variant of the paper's QIS headline (see below).

## Data

- Chen & Velikov (2023) monthly long-short anomaly returns, `opt` variant (cost mitigation
  optimised in-sample), file `long-short-opt.csv` inside the authors' Google Drive zip
  (file id 1Qex8yiOVkdR9ekG0m0-82j9n4iD6phxY), cached as
  `research/sandbox/data/chenvelikov_opt.csv`.
- Panel: pivot month × signal on `net_ret`; months Jun 1964–Dec 2020; keep signals complete
  over that window → exactly 50 signals. (Base panel has 51; extra = CoskewACX, incomplete.)
- Cache: sandbox-local downloader in the strategy file (Drive direct download + unzip);
  on failure it raises loudly naming the manual step. No root `ensure_cache` entry
  (sandbox-only; no root file touched).

## Common construction

- Formation: each June, 1974–2020. Estimation window: 120 monthly net returns ending in
  the formation month June (May-ending sensitivity printed by main()).
- Expected returns: rolling sample mean over the window.
- Covariance: SAMPLE covariance (ddof=1) — the paper's Table 6 robustness variant. The
  paper's headline QIS estimator (Ledoit & Wolf 2022) could not be reproduced from the
  garbled typeset formula; five candidate shrinkers undershot QIS targets. QIS is a named
  follow-up; it is NOT silently substituted.
- Objective: tangency portfolio maximising estimated Sharpe with zero risk-free rate,
  implemented as min w'Vw s.t. w'mu = 1, then normalised to the constraint set.
- Holding: weights fixed at June formation, held 12 months (July–June) with buy-and-hold
  drift. Monthly return = Σ(pos·r)/Σpos for long-only, /Σ|pos| for long-short.
- Final cohort (June 2020) truncated at Dec 2020 (data end). Full series: 558 months
  (Jul 1974–Dec 2020); post-2000: 252 months.
- Costs: factor returns are already net of trading costs at the factor level; modes are
  gross of the paper's ADDITIONAL timing-portfolio cost (Table 1 basis). Table 8 at
  50 bps two-way: constrained 0.835, unconstrained 1.776, exdiv 0.894 (full sample).

## Modes (one row per mode; modes are never collapsed)

| Mode | Kind | Constraint set |
|---|---|---|
| `ft_constrained` | constrained | W_LO = {w ≥ 0, Σw = 1} |
| `ft_unconstrained` | unconstrained | W_U = {Σw = 0, Σ\|w\| = 1} |
| `ft_exdiv` | exdiv | W_U on 49 factors (excluding DivYieldST) |
| `ft_equalweight` | ew | 1/N over all 50 factors (benchmark) |

Unconstrained closed form: min w'Vw s.t. w'mu = 1 and Σw = 0, then normalised by Σ|w|.
Constrained solved with SLSQP (bounds w ≥ 0, equality w'mu = 1, then normalised by Σw).

## Validation targets

Paper Table 1 (QIS, before additional timing cost) vs ours (sample covariance):

| Mode | Paper (mean/vol/Sharpe/MaxDD) | Ours full | Ours post-2000 Sharpe |
|---|---|---|---|
| ft_constrained | 3.289% / 3.694% / 0.891 / −10.859% | 3.392% / 3.860% / 0.879 / −10.628% | 0.684 (paper QIS 0.651; sample-cov 0.629) |
| ft_unconstrained | 2.771% / 1.452% / 1.909 / −3.515% | 2.122% / 1.289% / 1.645 / −3.520% | 0.784 (paper QIS 0.921) |
| ft_exdiv | 1.239% / 1.170% / 1.059 / −2.314% | 0.984% / 0.944% / 1.043 / −2.003% | 0.890 (paper QIS 0.719) |
| ft_equalweight | 2.525% / 3.819% / 0.661 / −8.770% | 2.476% / 3.815% / 0.649 / −7.161% | 0.529 (paper QIS 0.478) |

Cross-checks: ex-DivYieldST top-5 long weights in paper order (DelFINL, BMdec, EntMult,
IdioVol3F, CBOperProf); unconstrained MaxDD matches to 0.005pp; EW vol matches to 0.004pp.
EW MaxDD gap (−7.16% vs −8.77%) unexplained by either drift or monthly-rebalanced
convention — noted, not hidden.

## Deviations and notes

- Sample covariance instead of QIS (headline gap; see above).
- Formation window ends June, not May (sensitivity: 0.863 / 1.638 / 1.022 — immaterial).
- This is a monthly factor allocation, not a daily portfolio: `run()` returns monthly
  returns + equity rather than forcing the series through `AlgoResult`'s daily weight
  engine. Documented in the file header.
- Stats use the paper convention (mean × 12, vol × √12), not runner `compute_stats`.
