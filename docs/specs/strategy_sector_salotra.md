# Implementation Spec — Momentum Benchmark (Salotra & Pinsky 2026)

**File:** `strategy_sector_salotra.py` (class `SalotraMomentum`)
**Source:** Salotra & Pinsky (2026), "Do RL Agents Improve Commodity Sector
Rotation?", MDPI Risks (risks-14-00188) —
https://mdpi-res.com/d_attachment/risks/risks-14-00188/article_deploy/risks-14-00188.pdf
(index)
**Replication status:** benchmark rule fully specified and REPLICATED on the
paper's evaluation window (independently re-implemented from scratch:
identical 6.54%/0.40/−53.08%). The RL agents (PPO ensemble, supervised
expert selector) are NOT implementable without the authors' code and are
NOT built.
**Spec scope:** the single mode `salotra_momentum_benchmark`. `main()` is a
validation/plot harness (out of scope).

## 1. Modes

| Mode | Rule |
|---|---|
| `salotra_momentum_benchmark` | Monthly rotation among 4 commodity ETFs: top-2 by compounded trailing 6-month momentum, inverse-trailing-12m-volatility weighted |

Per-mode parameters (`MODE_REGISTRY["salotra_momentum_benchmark"]`):

| Parameter | Value |
|---|---|
| tickers (roles) | energy → DBE, gold → GLD, agriculture → DBA, base_metals → DBB |
| label | "Salotra&Pinsky 6m momentum benchmark: rank by compounded trailing 6m return, top TWO, inverse-12m-vol weighted; monthly, 10bps on drift-adjusted turnover" |

Constants: `MOM_LB_M = 6`, `COST_BPS = 0.001` (10 bps, per the paper).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Description |
|---|---|---|
| energy | DBE | Invesco DB Energy Fund |
| gold | GLD | SPDR Gold Shares |
| agriculture | DBA | Invesco DB Agriculture Fund |
| base_metals | DBB | Invesco DB Base Metals Fund |

Fully invested across the 4 sleeves at all times; no cash leg. SPY appears
in `DATA_SOURCES["yahoo"]` but is benchmark-only in `main()`.

## 3. Data inputs and point-in-time timing

- **Commodity prices:** DBE/GLD/DBA/DBB daily closes via Yahoo
  (`load_commodity_prices`, cached in-process only, never written to disk),
  `auto_adjust=True` (total-return closes). In the runner these come from
  `DATA_SOURCES["yahoo"]`.
- **Ticker availability (checked 2026-10-10 via Yahoo):** GLD from
  2004-11-18; DBE/DBA/DBB all from 2007-01-05 — no substitution needed.
- **Signal calendar:** actual last trading day of each calendar month
  (groupby calendar month, `.tail(1)`).
- **Common-history gate:** `px.loc[me_idx].dropna()` — all four sleeves must
  be present; no picking GLD alone through the pre-2007 warmup.

## 4. Signal computation (per month-end dt)

On month-end closes (`pxm`), monthly total returns `rm = pxm.pct_change()`:

1. `mom6` = compounded trailing 6-month total return:
   `(1+rm).rolling(6, min_periods=6).apply(prod) − 1`.
2. `sig12` = sample std (ddof=1) of the prior 12 monthly returns:
   `rm.rolling(12, min_periods=12).std(ddof=1)`.
3. Valid month-ends: `mom6` and `sig12` non-NaN for all four sleeves.
4. **Top-2** by `mom6` descending (`sort_values`, head 2).
5. **Inverse-volatility weights** within the pair:
   `w_i = (1/σ_i) / Σ_j (1/σ_j)`, using `sig12` at dt.
6. Unselected sleeves receive zero. Weights sum to 1.0.

## 5. Portfolio construction

- Fully invested 2-sleeve book every signal month; weights held constant
  between month-ends (forward-filled to daily).
- `compute_valid_start_date()` returns the first month-end in `Bm`.

## 6. Warmup and start of track record

- DBE/DBA/DBB inception 2007-01-05 + 6-month momentum warmup + 12-month
  volatility warmup → **first position Feb 2008** (the 12m vol requirement
  binds; `mom6` and `sig12` both need full history with min_periods set).
- All four sleeves must be present before any signal fires.

## 7. Panel contract

- **Does NOT override `Algo.prepare_panel`.** `_prepare` uses the supplied
  panel if given, else self-loads via Yahoo. In runner use the panel must
  contain the 4 commodity tickers with full history; the common-history
  `dropna()` gate is the warmup mechanism, so the panel must not be
  pre-trimmed.

## 8. Rebalance schedule and execution timing

- **Monthly.** Month-end signal → effective from the next trading day
  (Convention A: `B_d[t]` = decision at t; the runner's `B.shift(1)`
  applies the lag; the file's own `port_rets_` uses `B_exec = B_d.shift(1)`).
- Turnover is computed on the **monthly** cadence and charged against the
  holding period of the new target — lumped onto the execution day (the
  first trading day after signal month-end t), not spread daily.

## 9. Costs (paper Sec 6.1)

- **10 bps on one-half DRIFT-ADJUSTED turnover** (per the paper, not the
  house 2 bps): at each rebalance, pre-trade weights are drifted through
  the state-month returns,
  `w⁺_i,t−1 = w_i,t−1·(1+r_i,t) / Σ_j w_j,t−1·(1+r_j,t)`;
  `TO_t = 0.5 · Σ_i |w_i,t − w⁺_i,t−1|`; first target's pre-trade weights
  are zero. `port = (B_exec·(X_d−1)).sum() − turnover·0.001`.

## 10. Reference figures (validation, 2026-10-11; file's own main(), monthly, 10bps)

- **Full sample (2008-02-01 → 2026-10-09):** 6.54% CAGR / 0.40 Sharpe
  (rf=0) / −53.08% MaxDD. Independently re-implemented from scratch:
  identical 6.54%/0.40/−53.08% — spec verified.
- **Paper's evaluation window** (72-mo holdout Jan 2019 → Dec 2024 + 17-mo
  frozen extension → May 2026): ours **18.88% CAGR / 1.127 excess Sharpe
  (T-bill)** vs paper claim 18.6% / 1.112 — near-exact match. (The headline
  gap is resolved as window-mismatch + Sharpe convention: full sample
  includes the 2011–2015 commodity bear market, −53% drawdown.)
- Context: the paper's headline is a negative result for RL — the plain
  6-month momentum benchmark (18.6%/1.112) BEAT their 10-seed PPO ensemble
  (9.6%/0.438) and supervised expert selector (16.0%/0.755).

## 11. Known deviations and ambiguity flags

1. **None on the benchmark rule** (per the docstring).
2. **FLAG — stale docstring text (code is authoritative):** the docstring's
   PAPER-UNIQUE ITEMS section still contains pre-correction text — "the
   max-momentum sleeve is held for the next month, 100% (no cash leg in
   the paper's benchmark)". The code (`build_monthly_targets`) implements
   the corrected spec: **top-TWO by 6m momentum, inverse-12m-vol weighted**,
   as the DRAWDOWN ANATOMY header explicitly states ("corrected spec:
   top-2 inverse-12m-vol … prior episodes derived under the pre-correction
   top-1 spec are SUPERSEDED"). Follow the code.
3. Execution: next-trading-day (house convention); the paper's own
   execution convention is not disputed in the docstring.

## 12. Pseudocode

```
INPUT: daily closes for DBE/GLD/DBA/DBB (total-return)
me = actual last trading day of each month
pxm = closes at me, rows with all 4 present        # common-history gate
rm = pxm.pct_change()
mom6 = compounded 6m return (min 6 obs)
sig12 = sample std (ddof=1) of 12m returns (min 12 obs)
for each month-end dt with mom6 and sig12 fully valid:
    top2 = 2 highest mom6
    w_i = (1/sig12_i) / sum(1/sig12) over top2
    w[others] = 0
forward-fill w to daily; effective from next trading day
TO_t = 0.5 * sum |w_t - drifted(w_{t-1})|          # paper Sec 6.1
charge 0.001 * TO_t on the execution day (first trading day after t)
```
