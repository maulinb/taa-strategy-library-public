# Source capture — Garcia Martin, Mases Campos & Prior Sanz, "Momentum, Breadth, and Correlation in Tactical Asset Allocation: A Rule-by-Rule Attribution" (GAT)

- **Source:** Garcia Martin, Mases Campos & Prior Sanz (IQS / Universitat Ramon Llull), "Momentum, Breadth, and Correlation in Tactical Asset Allocation: A Rule-by-Rule Attribution" — full manuscript (LaTeX) + replication code + vendored price data.
- **URL:** https://github.com/ignasigarciamartine-arch/systematic-taa-paper
- **Captured:** 2026-10-25 (repo cloned read-only; manuscript `main.tex` + `sections/` + `code/` + `data/prices/` read in full). No PDF version exists — the source is the LaTeX manuscript and code.
- **Surfaced via:** Community lane (GitHub quant-finance repos), Oct 25, 2026; repo last updated Oct 19, 2026.

## Rule (complete, from `code/lib.py` + `code/config.py` + `sections/03_methodology.tex`)

- Universe: 15 ETFs — SPY, QQQ, VGK, EWJ, SCZ, EEM, VNQ, REM, GLD, IEF, TLT, TIP, DBC, BWX, RWX; cash BIL. Monthly, 2004-02 → 2025-12 (263 months; 2003 is momentum warmup).
- R1 signal 13612U: per asset, mean of 1/3/6/12-month returns.
- R2: rank top 7 by signal. R3: eligible only if signal ≥ THETA = 0.02.
- If fewer than 3 eligible: defensive branch — hold the mean of TLT/IEF that month if the higher of their signals ≥ 0, else BIL.
- R4: from eligible assets pick the minimum-average-correlation triplet (K = 3) using trailing 12-month monthly-return correlations; hold equal-weight for the next month.
- Nested protocol: TRAIN 2004–2015, VAL 2016–2020, TEST 2021–2025 (frozen, evaluated once). Crash filter R5 eliminated in v2.

## Published numbers

Sharpe over 3-month T-bill (`sections/04_results.tex`):

- Locked TEST 2021–2025 (60m, primary claim): GAT 11.42% CAGR / 9.25% vol / 0.873 Sharpe / −7.06% MaxDD vs 1/N 5.09% / 0.206 / −23.79%, 60/40 6.88% / 0.367 / −21.05%, Faber 5.32% / 0.364 / −5.12%, SPY 12.77% / 0.659 / −24.80%.
- FULL 2004–2025 (263m): GAT 11.00% / 10.44% / 0.892 / −11.86% vs 1/N 6.18% / 0.436 / −38.3%, 60/40 6.75% / 0.585 / −30.6%, Faber 5.37% / 0.624 / −7.4%, SPY 8.53% / 0.519 / −52.2%.
- Authors' own caveat: TEST Sharpe-difference vs 1/N p = 0.079 (marginal), vs 60/40 p = 0.205, vs SPY p = 0.630 — the case is risk control (MaxDD ~1/3 of benchmarks), not Sharpe dominance. Spanning alpha vs 1/N is the significant leg.

## Frozen params

The post-validation parameter set lives in the source repo's GENERATED file `data/outputs/val_selected_params.csv` (not committed). Confirmed by re-running the authors' own protocol (`code/01_derive_train.py` + `code/02_validate_val.py`, Oct 25, 2026): TRAIN coordinate-descent optimum = literature set {13612U, top_n 7, theta 0.02, k 3}; VAL selection trivially the same. Theta is fixed ex ante at 2% (Antonacci theta ≈ risk-free rate), not optimised.

## Build

Sandbox build: `research/sandbox/sandbox_strategy_gat.py` (modes `gat_main`, `gat_topk`, `gat_k5`, `gat_theta0`). Spec: `docs/specs/gat.md`. Vendored data: `research/sandbox/data/gat_dataset_extended.csv` (+ `gat_dataset_metadata.csv`).

## Vendored source files (promotion, 2026-10-26)

The source repo's rule-defining files, copied verbatim from `main`
(fetched 2026-10-26; the dataset files match the Oct 25 vendored
copies byte-for-byte):

- `code/lib.py` — the single replication engine (`gat()`,
  `_defensive()`, `_get_corr()`, `_min_corr_triplet()`, benchmarks,
  metrics). **One redaction:** lib.py hardcodes a FRED API key in
  its TB3MS-fetch URL; the value was replaced with
  `<YOUR_FRED_API_KEY>` — no credential is stored in this repo.
  (config.py reads `FRED_API_KEY` from the environment, as intended.)
- `code/config.py` — universe, frozen parameters, TRAIN/VAL/TEST split.
- `sections/03_methodology.tex` — methodology section of the manuscript.
- `sections/04_results.tex` — results section of the manuscript.
- `main.tex` — manuscript wrapper.

Promoted library file: `strategy_gat.py` (4 modes). Data moved to
`data/gat_dataset_extended.csv` + `data/gat_dataset_metadata.csv`
with builder `data/pull_gat_inputs.py`.

Our numbers (run 2026-10-25): gat_main reproduces the published TEST and FULL numbers exactly on CAGR/vol/MaxDD (11.42% / 9.25% / −7.06% TEST; 11.00% / 10.44% / −11.86% FULL). Monthly returns match the authors' own engine to machine precision on all 263 months. Sharpe runs +0.014 (FULL) / +0.047 (TEST) above published — fully explained by the disclosed risk-free proxy (BIL monthly return vs the paper's FRED TB3MS).

Verdict: GENUINELY WORKS (verified replication). Ready for promotion review.
