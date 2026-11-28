# Implementation Spec — Asness–Moskowitz–Pedersen Cross-Sectional Value + Momentum (long-only country ETFs)

**File:** `strategy_amp.py` (class `AMPCrossSectional`)
**Source:** Asness, Moskowitz & Pedersen (2013), "Value and Momentum Everywhere," Journal of Finance 68(3) (https://doi.org/10.1111/jofi.12021).
**Replication status:** LABELED RECONSTRUCTION — the paper is long-short across asset classes; this is a long-only adaptation on country ETFs, with value proxied by 5-year price reversal (labeled approximation A1).
**Spec scope:** all 3 registry modes.

## 1. Modes

| Mode | Signal | Selection |
|---|---|---|
| `amp_combined` | z(12-1 momentum) + z(5y-reversal value) | Top tercile (3 of 10), equal weight |
| `amp_momentum` | 12-1 momentum rank only | Top tercile (3 of 10), equal weight |
| `amp_value` | 5y-reversal value rank only | Top tercile (3 of 10), equal weight |

`signal` is the only per-mode parameter. `top_n = max(2, len(funds)//3)` = 3 for the 10-ETF universe.

## 2. Universe (exact tickers and roles)

10 liquid iShares country ETFs (in `AMP_UNIVERSE` order): **EWA** (Australia), **EWG** (Germany), **EWJ** (Japan), **EEM** (emerging markets), **EWC** (Canada), **EWS** (Singapore), **EWU** (UK), **EWP** (Spain), **EWI** (Italy), **EWL** (Switzerland). All are treated symmetrically — no separate roles; roles are identical long candidates. (A3: the paper uses a broader futures/index universe; 9 of these go back to 1996, EEM from 2003.)

## 3. Data inputs & point-in-time timing

- **Prices:** daily total-return closes.
- **Signal calendar:** month-end closes via `groupby(to_period("M")).tail(1)` (last observed row per month; NOT trading-day-filtered — matches the panel's calendar).
- **No external inputs.**
- **Pre-trim:** the runner's default contract hands a pre-trimmed panel; `run()` calls `strip_until_all_tickers_valid(S)` as a safety (no-op under the default).

## 4. Signal computation (per signal date T = month-end)

Let P_i(T) be the month-end close.

- **Momentum (12-1):** mom_i(T) = P_i(T−1)/P_i(T−13) − 1, implemented as `prices_m.shift(1).pct_change(12)` — the 12-month return SKIPPING the most recent month (avoids short-term-reversal contamination). Requires 14 valid month-end closes (13 for the return + 1 skip).
- **Value (5y reversal):** val_i(T) = −(P_i(T)/P_i(T−60) − 1) = −`prices_m.pct_change(60)` — negative of the trailing 60-month return; higher score = cheaper (bigger past loser). Requires 61 valid month-end closes. Labeled approximation A1 (the paper uses B/M for equities; we lack country-level B/M feeds, so the paper's own FX/commodity proxy is used).

**Ranking:**
- `amp_momentum`: rank by mom descending.
- `amp_value`: rank by val descending.
- `amp_combined`: z-score each signal cross-sectionally over the intersection of funds with both signals non-NaN — zm = (mom − mean)/ (std + 1e-12), zv likewise; require ≥ 3 common funds, else the month is skipped (zero weights); rank by (zm + zv) descending. Note the std uses pandas' default ddof=1 (sample std).

Each mode holds the top `top_n` = 3 funds equal-weighted (1/3 each); if the ranked list is empty the month gets zero weights (warmup).

## 5. Portfolio construction

Top tercile, equal weight: 1/3 in each of the 3 selected country ETFs; all other funds 0. Long-only, fully invested (no cash position) whenever a signal exists. Monthly weight rows are validated to sum to 1.0 within 1e-10 (hard error otherwise).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Rank ties | `sort_values(ascending=False)` default quicksort — NOT a defined deterministic rule; tie order is pandas-implementation-dependent (ambiguity — a future-proof spec would require a stable sort + ticker-order tie-break) |
| Fewer than 3 rankable funds | Holds all available (weight = 1/len(picks)) |
| Combined with < 3 common funds | Month skipped (zero weights) |
| Any month before the signal's history requirement | Zero weights (warmup) |

## 7. Gates/filters

None — no absolute-momentum gate, no volatility filter. Long-only means the strategy rides correlated global selloffs in full.

## 8. Warmup, validity, and start of track record

- **Warmup:** momentum-only modes need 14 month-ends; combined/value modes need 61 month-ends (5y value). `min_history_months` is set accordingly (14 or 61) but the effective gate is NaN propagation in the loop.
- **Valid start:** `compute_valid_start_date` = the need-th valid month-end of each fund, maxed across funds. Reference: `amp_momentum` 2004-05-31 (binding on EEM); `amp_combined`/`amp_value` 2008-04-30 (EEM + 61 months).
- **Track record:** monthly weights from the first rankable month, forward-filled to daily; positions effective next trading day (Convention A).
- **Panel contract:** DEFAULT — runner pre-trims to the common valid period; benign because the strategy self-trims again in `run()` and all signals are computed on the trimmed panel. No override needed.

## 9. Rebalance schedule & execution timing

- **Frequency:** monthly; fully rebalanced every month-end to the new top tercile.
- **Execution:** Convention A (standardized 2026-10-12) — `B_d[t]` = weights decided at close t (monthly frame forward-filled to daily, no internal shift); the runner's `B.shift(1)` applies the one-day lag. No intra-month trading.

## 10. Worked example

Month-end T, momentum-only mode, 12-1 returns: EWA +8%, EWG +3%, EWJ −5%, EEM +12%, EWC +1%, EWS −2%, EWU +4%, EWP −8%, EWI +6%, EWL +2%.
Top 3: EEM (+12%), EWA (+8%), EWI (+6%) → 33.33% each for the next month.
Combined mode: z-score the 10 momentum values and the 10 value values, sum, take the top 3 of the sums.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched on `File = strategy_amp.py`):
- `amp_combined`: **3.60% CAGR / 0.17 Sharpe / −55.93% MaxDD** (2008-04-30 → 2026-10-16)
- `amp_momentum`: **6.66% CAGR / 0.31 Sharpe / −62.06% MaxDD** (2004-05-31 → 2026-10-16)
- `amp_value`: **5.35% CAGR / 0.23 Sharpe / −59.26% MaxDD** (2008-04-30 → 2026-10-16)
Paper (1972–2011, long-short country indices): momentum 8.7%/yr Sharpe 0.73; value 6.0%/yr Sharpe 0.61; value–momentum correlation ≈ −0.49. The long-only adaptation earns roughly half the paper's Sharpe, as expected (A2). The standalone docstring line (3.70%/0.17/−55.93% etc., →2026-10-12) is consistent with the library run.

## 12. Known deviations

1. **Long-only vs long-short:** the paper is long-short; this holds the top tercile long only (A2) — expect ~half the paper's Sharpe.
2. **Value proxy:** 5y price reversal instead of book-to-market (A1) — the paper itself uses this proxy for FX/commodities.
3. **Universe:** 10 liquid country ETFs, not the paper's broader futures/index universe (A3).
4. **Execution timing:** month-end signal applied from the next trading day (Convention A, library standard).
5. **Tie-breaking:** undefined (pandas quicksort order) — see §6.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel for the 10 country ETFs (trimmed to common valid period)
prices_m = month-end closes (last row per calendar month)
mom = prices_m.shift(1).pct_change(12)     # 12-1 momentum, per fund
val = -prices_m.pct_change(60)             # 5y-reversal value proxy, per fund
top_n = 3
for each month-end T:
    if signal == "momentum":  ranked = funds by mom(T) desc (dropna)
    if signal == "value":     ranked = funds by val(T) desc (dropna)
    if signal == "combined":
        common = funds with both mom(T), val(T) finite; if < 3: emit zeros; continue
        zm, zv = z-scores over common; ranked = by (zm + zv) desc
    picks = ranked[:top_n]; if empty: emit zeros; continue
    emit weight 1/|picks| on each pick, 0 elsewhere
forward-fill monthly weights to daily; runner applies one-day execution lag
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
