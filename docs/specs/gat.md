# GAT — Momentum, Breadth, and Correlation in Tactical Asset Allocation — builder-grade spec

Status: PROMOTED 2026-10-26 to `strategy_gat.py` (verified replication of
Garcia Martin, Mases Campos & Prior Sanz (IQS / Universitat Ramon Llull),
"Momentum, Breadth, and Correlation in Tactical Asset Allocation:
A Rule-by-Rule Attribution" (manuscript + full replication repo, updated
Oct 19, 2026).
Source repo: https://github.com/ignasigarciamartine-arch/systematic-taa-paper
Promoted build: `strategy_gat.py` (modes `gat_main`, `gat_topk`,
`gat_k5`, `gat_theta0`). Sandbox record:
`research/sandbox/sandbox_strategy_gat.py`. Literature capture:
`docs/literature/web/gat-tactical-allocation/`.

## Universe and data

- 15 ETFs: SPY, QQQ, VGK, EWJ, SCZ, EEM, VNQ, REM, GLD, IEF, TLT, TIP,
  DBC, BWX, RWX. Cash: BIL.
- Monthly month-end prices, 2003-01 → 2025-12. Backtest window 2004-02 →
  2025-12 (263 months); 2003 is the 12-month momentum warmup.
- Data file: the source repo's `data/prices/dataset_extended.csv`, vendored
  verbatim as `data/gat_dataset_extended.csv` (plus
  `data/gat_dataset_metadata.csv`, the per-ticker provenance table),
  re-downloadable via `data/pull_gat_inputs.py` (registered in
  `data/ensure_cache.py`; `--force` reproduces the vendored bytes
  exactly). Do NOT rebuild from repo `taa_prices.csv` — the vendored
  file is the paper's own dataset and the only way to reproduce its
  numbers. The sandbox record keeps its own copies at
  `research/sandbox/data/`.
- Provenance caveat (from the source repo's `dataset_metadata.csv`):
  several tickers have no real ETF history before inception, so pre-ETF
  months are proxy/underlying-index fills: SCZ (MSCI EAFE Small Cap index
  to 2007-01), VGK (country-ETF combo to 2005-03), DBC (S&P GSCI TR to
  2006-02), BWX (RPIBX fund to 2007-10), REM (mREIT basket/index to
  2007-04), RWX (DJ Global ex-US RESI to 2006-12), VNQ (MSCI US REIT to
  2004-09), GLD (gold futures to 2004-11), TIP (real-yield formula to
  2003-11, R² = 0.40 — the weakest proxy), EEM (MSCI EM price index, 2
  months only). The 12-month momentum warmup year (2003) is therefore
  largely proxy data; the backtest window itself (2004-02+) is mostly
  real ETF prices except SCZ/VGK/DBC/BWX/REM/RWX early years. BIL before
  2007-05 is FRED TB3MS/12, i.e. the T-bill rate itself.

## Signal and rules (complete — port of the source repo's `code/lib.py gat()`)

- R1 signal 13612U: per risky asset, the unweighted mean of its 1-, 3-,
  6- and 12-month returns, computed from month-end prices at the signal
  month t.
- R2: rank the 15 assets by signal, take the top 7. Ranking uses a
  stable sort, so signal ties break in canonical universe order
  (the `tickers` dict insertion order = the paper's RISKY order).
  (Stable sort is a deliberate deviation from the authors' engine,
  which uses pandas' default sort; no signal ties occur on the
  vendored data, so the numbers are unaffected.)
- R3: eligible only if signal ≥ THETA = 0.02. Assets below the floor are
  dropped, not ranked down.
- Defensive branch: if fewer than 3 assets are eligible, the holding
  month holds the mean of TLT/IEF returns if the higher of the TLT/IEF
  signals AT THE SIGNAL MONTH t is ≥ 0, else BIL. Both TLT and IEF
  signals must be non-NaN — if either is missing, the branch goes to
  BIL even if the other is ≥ 0. The decision uses signals at t, never
  the holding month's data (the source code carries an explicit
  comment that this look-ahead was found and corrected).
- R4: from the eligible set, pick the k-subset (K = 3) with the lowest
  mean pairwise correlation, using trailing 12-month monthly-return
  correlations. If k or fewer assets are eligible (but at least 3),
  hold ALL eligible assets equal-weight at 1/len(eligible) — so
  `gat_k5` holds 3 names at 1/3 or 4 names at 1/4 in those months
  (29 signal months on the vendored data), and 5 names at 1/5 when
  5+ are eligible. (When exactly k are eligible there is only one
  k-combination, so the min-corr search returns the same set at the
  same weight either way.) Correlation window: the 13 monthly-return rows
  ending AT the signal month t (rows `ip-12 … ip` in the return
  index — 12 trailing months plus the signal month itself, which is
  known at t, so no look-ahead). Correlation fallbacks (none trigger
  on the vendored data): if fewer than 4 return rows are available
  the correlation matrix is the identity; a ticker missing from the
  matrix is filled 0 off-diagonal, 1 on the diagonal; pair means use
  nanmean. Triplet ties on mean correlation: strict `<`, the first
  combination in `itertools.combinations` order (canonical universe
  order) wins. Hold the selected set equal-weight (1/k each, or
  1/len(eligible) under the sub-k rule) for the next month.
  Holding-month returns: the build sums the held legs' weighted
  returns, skipping any NaN leg without renormalizing (the authors'
  engine renormalizes by the count of available legs); no NaNs occur
  in monthly returns from 2004-02 onward, so the two agree on the
  vendored data.
- Execution: weights decided at month-end t earn the return of month
  t+1 (repo Convention A). No weights are emitted for months without
  sufficient data (no zero-filling through the warmup). First holding
  month 2004-02.
- Costs: none in the paper, none in the build (monthly rotation of 3
  ETFs; the paper reports gross numbers).

## Panel contract

SELF_LOADING: the strategy ignores the runner's panel entirely and loads
its own monthly dataset via `ensure_cache("gat_dataset_extended.csv")`
(`Algo.prepare_panel` returns the panel untrimmed for SELF_LOADING
strategies). No trimming is applied anywhere: the 12-month momentum
warmup (2003) and the trailing-12-month correlation window both read
pre-window months, so any pre-trim would delay signals. B is a MONTHLY
frame indexed by signal month (decision-date aligned, Convention A);
the runner evaluates it with its standard `B.shift(1) * (X - 1)`.
B carries one tail row — the 2025-12 signal, whose holding month
(Jan 2026) is out of sample — so the runner's shift can evaluate the
final holding month (2025-12). The tail row adds no holding month and
no return to the standalone track record (picks/W/equity identical to
the sandbox run, verified to 0.0 difference on all four modes);
runner accounting reproduces standalone equity exactly (max diff 0.0).

## Promotion changes (2026-10-26, vs the sandbox build)

- Ticker roles are declared per-algorithm in each mode's `tickers`
  dict (§2.5); the engine reads the universe from the mode config —
  no ticker literals in the Algo logic. The dict's insertion order is
  the paper's canonical order; ranking ties break in that order
  (stable sort) and the triplet search scans combinations in that
  order with strict `<` (first minimum wins) (identical to the
  sandbox's `RISKY` list).
- The `signal` registry field is read by the engine (`_momentum`
  dispatches on it; an unknown value fails loudly) — the sandbox's
  hardcoded 13612U formula is preserved for all four modes.
- `from_registry` copies the registry entry and its nested `tickers`
  dict (§2.6); the instance owns its config.
- `DATA_SOURCES` declared (`csv`: the two vendored files);
  `SELF_LOADING = True`.
- Data moved from `research/sandbox/data/` to `data/` with builder
  `data/pull_gat_inputs.py` (commshock precedent; sandbox copies kept
  as the record). `ensure_cache` resolves the dataset; the loader
  fails loudly if a universe member is missing from the file.
- The 2025-12 tail signal row (see Panel contract above).
- Docstring Maintenance Note set to the canonical §3.2 wording.
- Standalone numbers are IDENTICAL to the sandbox validation on all
  four modes (equity/B/X max diff 0.0); no logic, threshold,
  universe, rebalance, or data change beyond the items above.

- Nested 60/20/20 protocol: TRAIN 2004–2015 (derive), VAL 2016–2020
  (select), TEST 2021–2025 (frozen, evaluated once). Crash filter R5
  eliminated in v2.
- Frozen post-validation set: signal 13612U, TOP_N = 7, THETA = 0.02,
  K = 3. CONFIRMED by re-running the authors' own protocol
  (`code/01_derive_train.py` + `code/02_validate_val.py`, Oct 25, 2026):
  the TRAIN coordinate-descent optimum equals the literature set on
  every rule (each argmax equals the literature value or is
  statistically indistinguishable from it), and VAL selection is
  trivially the same set ("train_opt = literatura"). The frozen set
  lives in the source repo's GENERATED `data/outputs/val_selected_params.csv`
  (not committed) — it was reproduced, not assumed.
- Theta is NOT optimised: fixed ex ante at 2% (Antonacci theta ≈
  risk-free rate) because the train Sharpe profile in theta is
  flat-to-noisy and peaks higher (~5%); chasing it would be
  data-snooping. Theta is a risk floor (tail control), not a selection
  parameter. Lowering it below ~1.5% roughly triples the
  validation-window MaxDD (from −6.9% at 2% to −23.30% at 0%, the COVID
  drawdown the filter otherwise sidesteps). (The paper's methodology
  text says −21% at θ=0%; the authors' own engine `lib.gat(theta=0)`
  gives −23.30% on the VAL window, so the prose figure is
  approximate/stale — the number here follows the engine, verified
  2026-10-26.)

## Modes

| Mode | Signal | top_n | theta | k | min_corr | Purpose |
|---|---|---|---|---|---|---|
| `gat_main` | 13612U | 7 | 0.02 | 3 | true | Frozen strategy (primary) |
| `gat_topk` | 13612U | 7 | 0.02 | 3 | false | R4 ablation: top-3 by momentum rank, no correlation step |
| `gat_k5` | 13612U | 7 | 0.02 | 5 | true | Train-scan co-argmax the protocol considered and rejected in favour of k=3 |
| `gat_theta0` | 13612U | 7 | 0 | 3 | true | R3 ablation: no absolute floor |

## Validation (run 2026-10-25)

Monthly returns match the authors' own engine (`code/lib.py gat()`) to
machine precision on all 263 months (max abs monthly-return difference
1.4e-17). Benchmarks reproduce too (1/N FULL 6.18% / −38.34%, SPY
8.53% / −52.20% — the paper's tables to rounding).

Paper-style Sharpe uses excess over the risk-free rate; the paper uses
FRED TB3MS, the build uses the BIL column's monthly return (BIL IS the
1–3 month T-bill ETF; pre-2007 it is TB3MS/12 by construction). That
proxy is the ONLY source of deviation in the table below.

| Mode | Window | Ours CAGR | Publ. CAGR | Ours Sharpe | Publ. Sharpe | Ours vol | Publ. vol | Ours MaxDD | Publ. MaxDD |
|---|---|---|---|---|---|---|---|---|---|
| gat_main | TEST 2021-01 → 2025-12 | 11.42% | 11.42% | 0.920 | 0.873 | 9.25% | 9.25% | −7.06% | −7.06% |
| gat_main | FULL 2004-02 → 2025-12 | 11.00% | 11.00% | 0.906 | 0.892 | 10.44% | 10.44% | −11.86% | −11.86% |
| gat_main | VAL 2016-01 → 2020-12 | 9.86% | — | 1.064 | — | 8.29% | — | −6.86% | −6.86% |
| gat_main | TRAIN 2004-02 → 2015-12 | 11.30% | 11.30% | 0.867 | 0.865 | 11.70% | — | −11.86% | −11.86% |
| gat_topk | FULL 2004-02 → 2025-12 | 12.16% | — | 0.912 | — | 11.71% | — | −15.99% | — |
| gat_topk | TEST 2021-01 → 2025-12 | 14.93% | — | 1.198 | — | 9.75% | — | −8.30% | — |
| gat_k5 | FULL 2004-02 → 2025-12 | 10.01% | — | 0.839 | — | 10.16% | — | −14.59% | — |
| gat_k5 | TEST 2021-01 → 2025-12 | 9.55% | — | 0.703 | — | 9.66% | — | −9.89% | — |
| gat_theta0 | FULL 2004-02 → 2025-12 | 9.33% | — | 0.720 | — | 11.16% | — | −23.30% | — |
| gat_theta0 | TEST 2021-01 → 2025-12 | 11.00% | — | 0.897 | — | 9.03% | — | −7.06% | — |
| gat_theta0 | VAL 2016-01 → 2020-12 | 5.30% | — | 0.403 | — | 12.37% | — | −23.30% | — |

Vol matches exactly on every published window (TEST 9.25%, FULL
10.44%). Runner-style Sharpe (CAGR/vol): gat_main FULL 1.053, TEST
1.235.

Benchmarks, same windows (paper-style Sharpe; ours use BIL as the
risk-free proxy, published use FRED TB3MS — same proxy gap as the
GAT table above): FULL — 1/N 6.18% / 0.449 / −38.34%; 60/40 6.75% /
0.601 / −30.62%; SPY 8.53% / 0.528 / −52.20% (CAGR and MaxDD match
the paper's tables; published Sharpes 0.436 / 0.585 / 0.519, i.e.
ours read +0.009..+0.016 high). TEST — 1/N 5.09% / 0.235 / −23.79%;
60/40 6.88% / 0.399 / −21.05%; SPY 12.77% / 0.684 / −24.80% (CAGR
and MaxDD match; published Sharpes 0.206 / 0.367 / 0.659, i.e. ours
read +0.025..+0.032 high).

## What the ablations show

- Dropping the min-corr step (`gat_topk`) BUYS return (+1.16pp CAGR
  FULL, +3.51pp TEST) and PAYS in drawdown (−4.1pp deeper FULL). The
  paper's claim holds: min-corr sacrifices return for drawdown
  compression at roughly equal Sharpe.
- k=5 is worse than k=3 on every window, supporting the protocol's
  choice of k=3 over its co-argmax.
- Removing the floor (`gat_theta0`) costs little in TEST but destroys
  VAL (5.30% CAGR, −23.30% MaxDD vs 9.86% / −6.86%): the floor's value
  is entirely tail protection in the COVID window.

## Drawdown anatomy (observed, gat_main)

- Worst: −11.86% in a SINGLE month, April 2004 (peak 2004-03-31 →
  trough 2004-04-30). The triplet held was VNQ/REM/EWJ; April 2004's
  rate scare hit both real-estate names together. Trailing
  correlations had not flagged VNQ/REM as correlated — shared factor
  exposure the backward-looking screen cannot see.
- Second: −10.72%, peak 2015-01-31 → trough 2016-01-31 (grinding
  2015–16 growth scare; the defensive branch fired only in Sep–Oct
  2015 and Feb 2016, after most of the damage).
- COVID Feb–Apr 2020: −3.29% / +0.88% / +3.47% — stayed invested
  (TLT/IEF/QQQ, then IEF/GLD/TIP) and recovered in three months.
- 2022: defensive branch in BIL for 8 straight months (May–Dec),
  the longest defensive stretch in the sample.
- Defensive tally: 17 of 263 months — 11 BIL, 6 TLT/IEF. Clusters:
  2008-10→12, 2015-09/10 + 2016-02, 2018-11/12, 2022-05→12, 2023-03.

## Honest caveats (the authors' own, plus ours)

- TEST Sharpe-difference vs 1/N p = 0.079 (marginal), vs 60/40
  p = 0.205, vs SPY p = 0.630 (paper). The case is risk control
  (MaxDD ~1/3 of benchmarks), not Sharpe dominance. Spanning alpha
  vs 1/N is the significant leg (paper, Table tab:alpha: TEST
  +6.88%/yr, p = 0.0078; CAPM +4.46%, p = 0.088; two-factor
  +5.50%, p = 0.035).
- FULL includes TRAIN (in-sample) data; only TEST is inferential.
- The 2003 warmup year and early backtest years for SCZ/VGK/DBC/BWX/
  REM/RWX rest on proxy/underlying-index data, not real ETF prices
  (see Data section above).

## Verdict

GENUINELY WORKS (verified replication). The frozen strategy
reproduces the published TEST and FULL numbers exactly on CAGR/vol/
MaxDD; the only deviation is Sharpe (+0.014 FULL, +0.047 TEST),
fully explained by the disclosed rf proxy. PROMOTED 2026-10-26 at
Maulin's direction (strategy_gat.py, 4 modes; runner validation
numbers in the strategy docstring's WHERE TO FIND RESULTS and the
paper-map row).
