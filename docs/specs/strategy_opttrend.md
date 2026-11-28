# Implementation Spec — Optimal Trend-Following Portfolios (Valeyre)

**File:** `strategy_opttrend.py` (class `OptimalTrend`)
**Source:** Sebastien Valeyre, "Optimal trend following portfolios",
arXiv:2201.06635 [q-fin.PM] (Jan 2022); Journal of Investment Strategies
2024, 12(3). DOI 10.21314/JOIS.2023.008.
**Replication status:** LABELED RECONSTRUCTION — theory from the open arXiv
text; the paper's 47-futures empirical setting is heavily adapted (10 ETF
proxies, monthly signals), so the numbers below stand alone and cannot
verify the paper's claims.
**Spec scope:** `OPTTREND_MODE_REGISTRY` (also aliased as `MODE_REGISTRY`)
and its single mode. `NM` (naive Markowitz) is computed only for
diagnostics and excluded from the blend, exactly as in the paper's
empirical optimum.

## 1. Modes

| Mode | Description |
|---|---|
| `opttrend` | Paper's optimal blend: 0.195 × ARP + 0.51 × RP + 0.30 × ToRP, each leg normalized to unit gross exposure, final portfolio re-normalized to gross 1.0. Long-short, monthly, next-trading-day execution. |

### Per-mode parameter table

| Parameter | `opttrend` |
|---|---|
| `w_arp` | 0.195 (paper's empirical optimum) |
| `w_rp` | 0.51 |
| `w_torp` | 0.30 |
| `eta` | 0.01 (= 1/100, causal EMA rate for signal AND vol) |
| `lw_weeks` | 260 (Ledoit-Wolf window, weeks of vol-normalized returns) |
| `min_history_months` | 14 (constructor) |

## 2. Universe (exact tickers and roles)

**Universe (10 ETF proxies for the paper's 47 futures, in declared order):**
`SPY, VEA, EEM, TLT, IEF, HYG, GLD, DBC, VNQ, UUP`

**Roles (per-algorithm, from `OPTTREND_MODE_REGISTRY["tickers"]`):**

| Role | Ticker | Meaning |
|---|---|---|
| `cash` | `BIL` | Declared cash leg; reserved in the columns. NOTE: code allocates only over `uni` (the 10 ETFs) — `BIL` columns exist in `B` but receive no explicit weight from the blend; the blend is normalized to gross 1.0 over the 10 ETF legs. (BIL is effectively unused; see §10.) |

**FX convention (paper rule):** UUP is the FX proxy → zero drift loading
and zero factor loading: `mu_i = 0` and `one_i = 0` for UUP; `mu_i =
sigma_i` and `one_i = 1` for the other 9.

## 3. Data inputs and point-in-time timing

- **Prices:** `data/taa_prices.csv` daily closes (self-loaded when
  `run_daily_direct(None)` is called, e.g. `main()`); under the runner,
  the supplied price panel `S` is used.
- **Signal calendar:** last trading day of each calendar month (`tail(1)`
  per month) on the common-history panel.
- **Signal (paper eq. 27):** causal EMA(eta=1/100) on daily
  volatility-resized returns. Vol: causal EMA(eta=1/100) of squared
  daily returns.
- **Covariance (labeled proxy for the paper's rotationally invariant
  cleaner):** Ledoit-Wolf shrinkage on the trailing 260 weeks of
  vol-normalized weekly returns (resampled `W-FRI`, vol forward-filled).
  All estimation is causal through the signal date.

## 4. Signal computation (per signal month-end T)

1. Take the common-history daily panel: all 10 ETFs must be present;
   truncate to start at the latest first-valid date across the universe.
2. Daily simple returns `rets`; vol `sig` = sqrt(EWMA(squared rets,
   alpha=eta)); trend signal `s_vol` = EWMA(rets/sig, alpha=eta).
3. Weekly resampled prices → weekly returns, normalized by daily sig
   forward-filled to weeks. Keep the last 260 weeks through T; require
   ≥ 200 weeks, else skip the month (zero weights).
4. Ledoit-Wolf fit on the correlation-normalized window → covariance;
   extract correlation matrix C̃, compute `Cinv = inv(C̃ + 1e-6·I)` and
   `Cinv_sqrt` via eigendecomposition (eigenvalues clipped at 1e-12).
5. Four legs (paper eqs. 12/13/14/25/26, vol-normalized form):
   - RP (drift only): `Cinv @ (mu/sig) / sig`, mu = sig·(1−is_fx)
   - NM (diagnostic): `Cinv @ s_vol / sig`
   - ARP: `Cinv_sqrt @ (s_vol/sig) / sig`
   - ToRP: `((one)′ Cinv s_vol) · (Cinv @ one) / sig`
6. Each of RP, ARP, ToRP normalized to unit gross exposure
   (`_gross1`); skip the month if any leg's gross < 1e-12.
7. Blend: `w = w_rp·RP + w_arp·ARP + w_torp·ToRP`, re-normalized to
   gross 1.0 (`_gross1`); skip the month if degenerate.
8. Monthly weights `Bm[T]` = the blend over the 10 ETFs (can be
   negative — long/short, no borrow costs). BIL column stays 0.

## 5. Portfolio construction

- Each leg is unit-gross before blending; the blend is re-normalized to
  gross 1.0. Net exposure is not targeted (long-short, paper-short).
- Months that fail any estimation check keep zero weights (no signal).

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (paper: daily → adapted to monthly).
- **Signal → execution:** decision-aligned (Convention A): month-end T's
  signal effective from the **next trading day** (runner `B.shift(1)`).
  No pre-shift inside the file.
- Between signals: weights forward-filled daily.

## 7. Warmup

- `min_history_months = 14` (constructor).
- Effective warmup: trailing 260 weeks (≈5 years) of weekly returns
  required, minimum 200 weeks; plus long EMA tails (eta=0.01). The first
  non-skipped month-end defines the start of the weights (`B = B.loc[first:]`).

## 8. Panel contract

- **No `prepare_panel` override.** Relies on the runner's default panel
  (trim-to-common-valid-period); `_compute_monthly_weights` additionally
  truncates to the common history internally.
- Not PIT_MANAGED, not SELF_LOADING. Under the runner it uses the
  supplied panel S; standalone it self-loads `data/taa_prices.csv`
  (csv listed in DATA_SOURCES).

## 9. Reference results (for validation, not for fitting)

**Our own results: NOT recorded in the docstring** — `main()` writes
`data/opttrend_validation.csv` but the docstring quotes no final
CAGR/Sharpe/MaxDD. Re-run before quoting any of our numbers. (The
DRAWDOWN ANATOMY notes a May–Oct 2013 episode with MaxDD −4.66%
(trough 2013-10-09) on a 2011–2026 backtest, but no headline figures.)

**Source's figures (not ours):** the paper's empirical optimum on 47
futures, 1993–2020, daily, no costs: 19.5% ARP + 51% RP + 30% ToRP →
**Sharpe 1.37**. Component Sharpes: RP 1.24–1.32, ToRP 1.13–1.19,
ARP 0.75–0.76, NM 0.51–0.52; ARP+ToRP-only optimum 28%/72% → 1.18.

## 10. Known deviations / ambiguity flags

1. **Adaptation deviations (all labeled):** (a) 47 global futures → 10
   ETF proxies; (b) daily → monthly rebalance; (c) paper's
   rotational-invariant covariance cleaner → Ledoit-Wolf proxy;
   (d) NM excluded per the paper's optimum; (e) legs vol-scaled to unit
   gross rather than the paper's conditional-volatility targeting.
2. **BIL cash leg is effectively unused:** the weight loop writes only
   the 10 ETF columns; `BIL` is a reserved column that stays 0. Do not
   describe this as a cash allocation. (Follow the code.)
3. **No borrow costs:** long-short legs are paper-short; gross figures
   overstate net.
4. Estimation failures (Ledoit-Wolf exception, degenerate legs) skip the
   month silently (zero weights) with only a log warning — a data
   wart could silently drop months. Flag for builder review.

## 11. Pseudocode

```
INPUT: daily close panel for SPY VEA EEM TLT IEF HYG GLD DBC VNQ UUP
truncate to common history (all 10 present)
rets = daily simple returns
sig  = sqrt(EWMA(rets^2, alpha=0.01))                 # causal vol
s    = EWMA(rets/sig, alpha=0.01)                      # trend signal
rn   = weekly returns / weekly-aligned sig             # vol-normalized
for each month-end T:
    hist = last 260 weeks of rn through T; skip if < 200 weeks
    cov  = LedoitWolf(hist); C~ = correlation(cov); Cinv, Cinv_sqrt
    is_fx = [ticker == UUP]; one = 1 - is_fx; mu = sig*(1 - is_fx)
    RP   = Cinv @ (mu/sig) / sig
    ARP  = Cinv_sqrt @ (s/sig) / sig
    a    = one' @ Cinv @ s
    ToRP = a * (Cinv @ one) / sig
    normalize RP, ARP, ToRP each to gross 1.0; skip if degenerate
    w = 0.51*RP + 0.195*ARP + 0.30*ToRP; normalize to gross 1.0
    Bm[T] = w over the 10 ETFs  (zero on failure)
# each signal effective next trading day, ffilled daily
```
