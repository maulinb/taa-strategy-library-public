# Implementation Spec — Anomaly Hedge (Elkamhi, Lee & Salerno 2022)

**File:** `strategy_anomalyhedge.py` (class `AnomalyHedge`)
**Source:** Elkamhi, R., Lee, J.-H. & Salerno, D., "Financial Anomalies as Portfolio Hedge", Journal of Portfolio Management, 2022 (doi: 10.3905/jpm.2022.1.422).
**Replication status:** RULE-REPLICATED (paywalled paper; rules from the authors' abstract/conference presentation — profitability and investment anomalies are countercyclical, hedging 60/40 drawdowns and NBER recessions; momentum is excluded).
**Spec scope:** both registry modes.

## 1. Modes

| Mode | Base | Overlay in stress | Overlay funding | Net / Gross |
|---|---|---|---|---|
| `anomalyhedge_longonly` | 60/40 SPY/IEF | 25% anomaly sleeve (QUAL/SPHQ/USMV equal-weight) | Base scaled to 75% | 1.0 / 1.0 |
| `anomalyhedge_longshort` | 60/40 SPY/IEF | 25% long anomaly sleeve | −25% SPY (short) | 1.0 / 1.5 |

Both share `overlay = 0.25` and the tickers dict; `short` is the only behavioral parameter. Outside stress months both modes are plain 60/40 (overlay = 0%).

## 2. Universe (exact tickers and roles)

Per-algorithm roles in `_TICKERS` (read from config, never literals):
- `equity` → **SPY** — 60/40 equity leg
- `bond` → **IEF** — 60/40 bond leg
- `profit1` → **QUAL** — profitability-anomaly proxy
- `profit2` → **SPHQ** — profitability-anomaly proxy
- `invest` → **USMV** — conservative-investment (CMA) proxy [D2: no pure CMA ETF exists; minimum-volatility = conservative, low-beta equity is the documented proxy]

All traded universe = SPY, IEF, QUAL, SPHQ, USMV. Binding inception: QUAL (2013-07).

## 3. Data inputs & point-in-time timing

- **Prices:** daily total-return closes of the 5 tickers. No external feeds.
- **NBER recession months:** hardcoded official NBER reference-date table `_NBER_RECESSIONS` (1948–2020, monthly, peak→trough inclusive). [D1: treating the flag as known at month-end is a mild lookahead the paper's own conditioning shares — NBER announces with a multi-month lag.]
- **Signal calendar:** month-ends of the daily panel, with a trailing partial month dropped (`me[-1]` must equal the calendar month-end, else it is excluded).
- **Pre-trim:** the runner hands a pre-trimmed panel under the default contract; `run()` does NOT self-strip — it computes on the passed panel directly.

## 4. Signal computation (per signal date T = month-end)

1. **Monthly closes:** `pxm = px.reindex(me).ffill()` on month-ends.
2. **60/40 base series [D4]:** r_6040 = 0.60·r_SPY + 0.40·r_IEF (monthly-rebalanced total-return series); eq_6040 = cumprod(1 + r); dd_6040(T) = eq_6040(T)/cummax(eq_6040)(T) − 1.
3. **Stress flag (PIT):** stress(T) = (dd_6040(T) < −0.10) OR (T is an NBER recession month). Uses only data through T.

**Weights at T:**
- Not stress: SPY 0.60, IEF 0.40, sleeve 0.
- Stress, long-only: SPY 0.60×0.75 = 0.45, IEF 0.40×0.75 = 0.30, QUAL/SPHQ/USMV 0.25/3 ≈ 0.0833 each.
- Stress, long-short: SPY 0.60 − 0.25 = 0.35, IEF 0.40, sleeve 0.0833 each (net 1.0, gross 1.5).

Every month's weights sum to 1.0 within 1e-10 (hard error otherwise). In the reference data the flag fired 52 months (NBER 2020-02..04; 60/40 DD < −10% in Mar 2020 and mid-2022 onward).

## 5. Portfolio construction

60/40 base with a regime-conditional 25% quality/conservative overlay: ON only in stress months, 0% otherwise. Long-only scales the base down to 75%; long-short keeps the full base and funds the sleeve by shorting 25% SPY.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Drawdown exactly −10% | Strict `< −0.10` → −10.00% does NOT arm the overlay |
| NBER boundary months | Table is inclusive on both ends; month-end T inside [peak, trough] counts |
| Trailing partial month | Dropped from the signal calendar (no signal emitted) |
| Months before QUAL inception | 60/40 series computed with ffill/NaN→0 handling, but the track record is trimmed to start at `compute_valid_start_date`, so they never enter the reported record |

## 7. Gates/filters

The stress flag IS the gate: overlay = 25% iff stress, else 0%. No other filters. Momentum is deliberately excluded from the sleeve (a paper result, not an assumption).

## 8. Warmup, validity, and start of track record

- **Warmup:** the 60/40 drawdown series is computed on the full passed panel (no explicit warmup months); early NaNs are filled as 0 return. `compute_valid_start_date` = (QUAL's first valid month, month-end) + 1 month-end → 2013-08-31; the daily track record therefore starts on the first trading day of September 2013 (2013-09-02 in the reference data).
- **Boundary analysis:** the first live signal (2013-08-31) is not a stress month (60/40 DD ≈ 0, no recession), and every actual stress episode (2020-03, 2022) begins ≥ 6 years inside the record — so the warmup history destroyed by a pre-trim cannot change any signal.
- **Panel contract:** DEFAULT — runner pre-trims to the common valid period; benign per the boundary analysis above. The strategy's design is warmup-correct (it computes the drawdown on the full given panel and trims its own track record), so a future full-panel override would also be consistent — but none is declared and none is needed today. No `prepare_panel` override exists.

## 9. Rebalance schedule & execution timing

- **Frequency:** monthly; the whole book is re-set every month-end (overlay toggles 0%/25%).
- **Execution:** Convention A — `B_d[t]` = weights decided at close t (no internal shift); the runner's `B.shift(1)` applies the one-day lag; positions effective from the next trading day and held all month.

## 10. Worked example

Month-end 2020-03-31: 60/40 drawdown = −11.2% < −10% (and NBER recession 2020-02..04) → stress = True.
- long-only: SPY 45%, IEF 30%, QUAL 8.33%, SPHQ 8.33%, USMV 8.33%.
- long-short: SPY 35%, IEF 40%, QUAL 8.33%, SPHQ 8.33%, USMV 8.33%.
Month-end 2017-06-30: dd = −1.3%, no recession → stress = False → SPY 60%, IEF 40%, sleeve 0 (both modes).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched on `File = strategy_anomalyhedge.py`), both 2013-09-02 → 2026-10-16:
- `anomalyhedge_longonly`: **9.60% CAGR / 0.92 Sharpe / −21.49% MaxDD**
- `anomalyhedge_longshort`: **9.48% CAGR / 0.96 Sharpe / −21.02% MaxDD**
Standalone validation (docstring, 2013-09-03→2026-10-14): long-only 9.64%/1.08/−21.49%; long-short 9.52%/1.13/−21.02% — consistent (Sharpe scale differs: standalone figures are monthly-based).

## 12. Known deviations

1. **[D1] NBER lookahead:** official ex-post NBER dates are treated as known at the month-end signal; the paper's own conditioning shares this.
2. **[D2] Factor proxies:** liquid factor ETFs (QUAL/SPHQ/USMV) stand in for the paper's characteristic-sorted stock portfolios; USMV proxies the investment (CMA) leg — documented, not silent.
3. **[D3] Overlay sizing:** 25% is from the build spec's 20–30% band; the paper gives no sizing rule. Long-short funding (short 25% SPY) is a labeled construction.
4. **[D4] Base definition:** SPY/IEF monthly-rebalanced 60/40; drawdown measured on that series.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel for SPY, IEF, QUAL, SPHQ, USMV (pre-trimmed by runner)
me = month-ends of the panel (drop trailing partial month)
pxm = month-end closes
r6040 = 0.60·r_SPY + 0.40·r_IEF  (monthly, rebalanced)
dd(T) = cumprod(1+r6040)(T) / cummax(...) − 1          # uses data ≤ T only
stress(T) = (dd(T) < −0.10) OR (T in NBER recession months)
start = month-end after QUAL's first valid month        # track-record trim
for each month-end T in me:
    if not stress(T):  w = (SPY 0.60, IEF 0.40, sleeve 0)
    elif longonly:     w = (SPY 0.45, IEF 0.30, QUAL/SPHQ/USMV 0.0833 each)
    else:              w = (SPY 0.35, IEF 0.40, QUAL/SPHQ/USMV 0.0833 each)
    assert sum(w) == 1.0
daily: forward-fill monthly weights from `start`; runner applies one-day execution lag
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
