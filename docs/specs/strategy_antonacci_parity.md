# Implementation Spec — Antonacci Parity Portfolio with Absolute Momentum (2014, Appendix B)

**File:** `strategy_antonacci_parity.py` (class `AntonacciParity`)
**Source:** Gary Antonacci, "Dual Momentum Investing" (2014), Appendix B — "Parity Portfolio with Absolute Momentum"; rules per TuringTrader's published summary (https://www.turingtrader.com/portfolios/antonacci-dual-momentum/), which matches Antonacci's Appendix B description.
**Replication status:** verified replication (rule set per the published summary; ticker proxies per library convention).
**Spec scope:** the single registry mode.

## 1. Modes

| Mode | Tranches | Gate | Defensive destination | Lookback |
|---|---|---|---|---|
| `antonacci_parity_base` | 5 × 20% | Each tranche vs T-bills | AGG | 12 months |

No parameters vary by mode; the registry exists for the standard interface.

## 2. Universe (exact tickers and roles)

Per-algorithm roles in `MODE_PARAMS[...]["tickers"]` (logic reads from config, never literals):
- `us_stocks` → **SPY**, `treasuries` → **IEF**, `reits` → **VNQ**, `corp_bonds` → **LQD**, `gold` → **GLD** — the five 20% tranches (`ASSET_ROLES`)
- `fallback` → **AGG** — aggregate bonds; the destination of any failed-gate tranche
- `bills` → **BIL** — T-bills; the absolute-momentum hurdle

All traded universe = SPY, IEF, VNQ, LQD, GLD, AGG, BIL. Binding inception: BIL (2007-05-30), then the 12-month lookback.

## 3. Data inputs & point-in-time timing

- **Prices:** daily total-return closes.
- **Signal calendar:** trading-days-only (`weekday < 5`), then `trading_calendar.month_end(px, "last")`, forward-filled across months (`.ffill()` AFTER the month-end aggregation — a month with no trading data inherits the prior month-end close; §6).
- **No external inputs.**
- **Pre-trim:** `run()` calls `strip_until_all_tickers_valid(S)` (no-op under the runner's default contract).

## 4. Signal computation (per signal date T = month-end)

Let R_i(T) = P_i(T)/P_i(T−12m) − 1 = `px_m.pct_change(12)` (trailing-12-month total return, NO skip month).

For each of the 5 asset roles, independently:
- If R_asset(T) > R_BIL(T) (both finite): that role's 20% tranche stays in the asset.
- Else (asset return ≤ bills, or either NaN): that role's 20% tranche goes to AGG.

Comparison is STRICT (`>`); a tie with T-bills, or any NaN, sends the tranche to AGG (conservative default). Each tranche keeps its 20% slot regardless — no re-concentration into the invested tranches. Relative momentum is never used: this is NOT a momentum rotation, only absolute momentum vs T-bills gates each tranche.

**First signal:** the first month-end where every leg has a full 12-month return history: `first_valid.cumsum() >= 13` (12-month return needs 13 closes). In the reference data: 2008-05-30 (BIL inception 2007-05-30 + 12 months).

## 5. Portfolio construction

Fixed 5 × 20% tranches. At each month-end, each tranche is either its asset (gate passed) or AGG (gate failed). Typical books: e.g. 3 passed + 2 failed → SPY 20%, IEF 20%, GLD 20%, AGG 40%. Weights always sum to exactly 1.0 (5 tranches × 0.20; validated within 1e-10, hard error otherwise). BIL itself never receives weight — it is only the hurdle.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Asset 12m return == BIL 12m return | Strict `>` fails → tranche to AGG |
| NaN on either side | `pd.notna` check fails → tranche to AGG |
| Month with no trading data | `month_end(...).ffill()` carries the prior close forward (stale-price month) |
| Daily panel slicing | `prices_daily.loc[px.index >= start_month.replace(day=1)]` — X/B include days from the 1st of the first signal month |

## 7. Gates/filters

The per-tranche absolute-momentum gate vs T-bills IS the strategy. No other filters, no volatility targeting, no regime overlay.

## 8. Warmup, validity, and start of track record

- **Warmup:** 13 month-end closes (12-month return needs 13 closes); `min_history_months=13`.
- **Valid start:** first month-end with a full 12m history for all 7 tickers = 2008-05-30 in the reference data (binding on BIL).
- **Track record:** monthly weights from 2008-05-30, forward-filled to daily; positions effective next trading day (Convention A). Leading pre-signal rows are zero (trimmed by the runner).
- **Panel contract:** DEFAULT — runner pre-trims to the common valid period; benign: the strategy self-trims again in `run()`, and its 12-month lookback is computed entirely on the trimmed panel. No override needed.

## 9. Rebalance schedule & execution timing

- **Frequency:** monthly; all five tranches are re-evaluated and the book re-set every month-end.
- **Execution:** Convention A — `B_d[t]` = weights decided at close t (monthly frame forward-filled to daily, no internal shift); the runner's `B.shift(1)` applies the one-day lag. No intra-month trading.

## 10. Worked example

Month-end T, trailing-12m returns: SPY +14%, IEF +3%, VNQ −12%, LQD +5%, GLD +22%, BIL +4.5%.
- SPY +14% > +4.5% → SPY 20%
- IEF +3% < +4.5% → AGG 20%
- VNQ −12% < +4.5% → AGG 20%
- LQD +5% > +4.5% → LQD 20%
- GLD +22% > +4.5% → GLD 20%
Book: SPY 20%, LQD 20%, GLD 20%, AGG 40%.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched on `File = strategy_antonacci_parity.py`):
- `antonacci_parity_base`: **6.36% CAGR / 0.81 Sharpe / −19.58% MaxDD** (2008-05-30 → 2026-10-16).
No published strategy-level figures exist to validate against (the source describes the rule set, not a backtest).

## 12. Known deviations

1. **Ticker proxies:** SPY/IEF/VNQ/LQD/GLD/AGG/BIL per library convention; TuringTrader's original C# code uses its own data series, but the rule set is identical — no material deviation.
2. **Execution timing:** month-end signal applied from the next trading day (Convention A, library standard); the source describes trading at the signal close.
3. **Month-end ffill:** `month_end(...).ffill()` can carry a stale close into a data-less month — a data-hygiene choice, not in the source.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel for SPY, IEF, VNQ, LQD, GLD, AGG, BIL (trimmed to common valid period)
px = panel[weekday < 5];  px_m = month_end(px, "last").ffill()
R = px_m.pct_change(12)                                   # trailing 12m total return, no skip
start = first month-end with full 12m history for all tickers (13 closes)
for each month-end T ≥ start:
    bills = R_BIL(T)
    for each role in (us_stocks, treasuries, reits, corp_bonds, gold):
        if R_asset(T) finite and bills finite and R_asset(T) > bills:  w[asset] += 0.20
        else:                                                          w[AGG]   += 0.20
    assert sum(w) == 1.0
forward-fill monthly weights to daily (from the 1st of the start month)
runner applies one-day execution lag; r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
