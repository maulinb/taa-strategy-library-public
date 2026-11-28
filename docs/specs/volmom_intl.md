# Algorithm Strat: Volatility-Managed / Dynamic International Momentum (volmom_intl)

Source: Feng, Huang & Su (2026), Applied Economics, DOI 10.1080/00036846.2026.2749703 (SSRN 7612298).
Literature: `docs/literature/feng_huang_su_volmom_intl_2026/`. Build: `research/sandbox/sandbox_strategy_volmom_intl.py`.
Status: sandbox only. VERIFIED — Table 6 Panels A and C reproduced exactly (see source.md).

## Data

- Four CSVs from the authors' replication package (202604 Bloomberg vintage):
  `Developed_MOM_Factor.csv`, `Developed_5_Factors.csv`, `Emerging_MOM_Factor.csv`,
  `Emerging_5_Factors.csv`, in `research/sandbox/data/`.
- French-format files: preamble lines, then a `Date,` header row; monthly `YYYYMM` rows only
  (annual summary rows appended by French files are dropped, as in the authors' notebook).
- Missing values are `-99.99` → NaN. Returns converted from percent to decimals.
- Total market return `MKT_total = Mkt-RF + RF`.
- Cache: sandbox-local downloader in the strategy file (raw.githubusercontent.com URLs);
  on failure it raises loudly naming the manual clone step. No root `ensure_cache` entry
  (sandbox-only; no root file touched).

## Common construction (both market groups)

- `WML`: French international momentum factor (monthly).
- Lagged WML variance `σ²_{t-1}`: sample variance (ddof=1) of WML over months t−12..t−1.
- Bear state `Bear_{t-1}`: 1 if the 24-month cumulative total market return through t−1 is
  negative, else 0.
- Lagged market vol `Vol^M_{t-1}`: std (ddof=1) of monthly Mkt-RF over t−12..t−1.
- All signals use only data through month t−1; the month-t weight is applied to month-t WML.

## Modes (one row per mode; modes are never collapsed)

| Mode | Market | Rule |
|---|---|---|
| `dev_static` | Developed | Static WML (weight 1). N=426. |
| `dev_volmanaged` | Developed | Vol-managed (Eqs. 11–12). N=414. |
| `dev_dynamic` | Developed | Dynamic market-state (Eqs. 6, 13–15). N=342. |
| `emg_static` | Emerging | Static WML (weight 1). N=436. |
| `emg_volmanaged` | Emerging | Vol-managed (Eqs. 11–12). N=424. |
| `emg_dynamic` | Emerging | Dynamic market-state (Eqs. 6, 13–15). N=352. |

### Vol-managed (all volmanaged modes)

- Raw signal: `1 / σ²_{t-1}`.
- Expanding normalisation: `c^vol_t = [ (1/N_t) Σ_{s≤t} 1/σ²_{s-1} ]^{-1}`, where the sum
  includes the current month's signal (it uses only data through t−1, so this is ex-ante).
- Weight: `w_t = min(3, c^vol_t / σ²_{t-1})` (raw signal is positive, so the lower clip is 0
  by construction). Return: `r_t = w_t · WML_t`.

### Dynamic (all dynamic modes)

- Expanding-window OLS, re-estimated before each month t on all valid observations
  strictly before t (WML on Bear, market vol, Bear × vol); at least 60 complete observations.
- Fitted mean `μ̂_t` from Bear_{t-1}, Vol^M_{t-1} and their interaction.
- Raw exposure: `μ̂_t / σ²_{t-1}`.
- Expanding scale: `c^dyn_t = [ (1/K_t) Σ_{s≤t} |μ̂_s / σ²_{s-1}| ]^{-1}`.
- Weight: `w_t = clip(c^dyn_t · μ̂_t / σ²_{t-1}, −3, 3)`. Return: `r_t = w_t · WML_t`.
- Burn-in: 24 months (bear state) + 60 (regression) = 84 months; dynamic N is exactly
  84 below static N in both groups.

## Parameters (fixed by the paper; nothing tuned)

| Parameter | Value |
|---|---|
| WML variance window | 12 months |
| Market vol window | 12 months |
| Bear window | 24 months cumulative market return |
| Min regression observations | 60 |
| Leverage cap | 3 (both groups, all subperiods) |
| Costs | None (factor-level gross experiment) |
| Rebalance | Monthly (factor return applied monthly) |

## Validation targets (paper Table 6, paper stats convention: mean × 12, vol × √12)

| Mode | Mean | Vol | Sharpe | MaxDD |
|---|---|---|---|---|
| dev_static | 6.85% | 12.85% | 0.533 | −43.61% |
| dev_volmanaged | 6.52% | 7.54% | 0.865 | −10.74% |
| dev_dynamic | 10.03% | 12.21% | 0.821 | −26.18% |
| emg_static | 10.24% | 10.45% | 0.980 | −37.26% |
| emg_volmanaged | 15.65% | 12.14% | 1.289 | −15.45% |
| emg_dynamic | 11.31% | 9.24% | 1.224 | −11.66% |

Post-2010 (months ≥ 2010-01, N=196 per mode): Dev vol-managed Sharpe 0.715 vs static 0.674;
Emg vol-managed 1.290 vs static 1.356 (managed BELOW static — the paper's own decay flag,
confirmed, not hidden).

## Deviations and notes

- None in the rules. Paper-convention stats (not runner `compute_stats` annualisation).
- Dynamic OLS without Newey-West errors: point estimates identical (NW affects inference only).
- This is a factor-timing strategy, not a daily portfolio: weights are leverage exposures
  (up to 3, or negative), so `run()` returns monthly returns + equity rather than forcing
  the series through `AlgoResult`'s daily weight engine. Documented in the file header.
