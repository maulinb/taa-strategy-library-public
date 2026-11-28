# Implementation Spec — Ray Dalio All-Weather Portfolio (retail, unlevered)

**File:** `strategy_allweather.py` (class `AllWeatherPortfolio`)
**Source:** Ray Dalio / Bridgewater Associates All Weather framework (popularized in Tony Robbins' "Money: Master the Game", 2014, and Faber's "Global Asset Allocation", 2015); target allocation verified against the PortfolioDB card (https://www.portfoliodb.com/portfolios/ray-dalios-all-weather-portfolio).
**Replication status:** verified replication of the card's target weights.
**Spec scope:** the single registry mode.

## 1. Modes

| Mode | Target weights | Rebalance |
|---|---|---|
| `allweather` | TLT 40%, SPY 30%, IEF 15%, GLD 7.5%, DBC 7.5% | Monthly |

The registry keys weights by ROLE (`bond_long`, `equity`, `bond_inter`, `gold`, `commodity`) and resolves to tickers at construction; the constructor raises `ValueError` if the resolved weights do not sum to 1.0 within 1e-9.

## 2. Universe (exact tickers and roles)

- `bond_long` → **TLT** 40% (long-term Treasuries)
- `equity` → **SPY** 30% (US large-cap)
- `bond_inter` → **IEF** 15% (intermediate Treasuries)
- `gold` → **GLD** 7.5%
- `commodity` → **DBC** 7.5% (broad commodities)

No signals, no cash leg, no leverage. Missing tickers raise `ValueError` (fail loudly).

## 3. Data inputs & point-in-time timing

- **Prices:** daily total-return closes of the 5 tickers. No external inputs, no signals of any kind.
- **Signal calendar:** none — the "monthly weights" frame is a constant target tiled across month-ends (`groupby(to_period("M")).tail(1)` on rows with any valid data).
- **Pre-trim:** the runner hands a pre-trimmed panel (default contract); `run()` calls `strip_until_all_tickers_valid(S)` as a safety (no-op under the default contract).

## 4. Signal computation (per signal date T)

There is none. Every month-end row of the monthly frame carries the identical target vector: (TLT 0.40, SPY 0.30, IEF 0.15, GLD 0.075, DBC 0.075). This is a static buy-and-hold-with-rebalance portfolio, not a timing strategy.

## 5. Portfolio construction

Constant target weights; the portfolio is rebalanced back to target at each month-end. Daily weights are the monthly targets forward-filled; the daily frame is validated (every active row sums to 1.0 within 1e-10, hard error otherwise).

## 6. Tie-breaking and comparison-edge summary (normative)

No decisions, no ties, no comparisons. The only numerical edge: the constructor's 1e-9 sum check and the daily frame's 1e-10 sum check.

## 7. Gates/filters

None.

## 8. Warmup, validity, and start of track record

- **Warmup:** none needed — static weights are valid from the first all-tickers-valid date. (`min_history_months=2` is nominal.)
- **Valid start:** `compute_valid_start_date` = first date all 5 tickers are non-NaN: 2006-02-28 in the reference data (binding on DBC).
- **Panel contract:** DEFAULT — runner pre-trims to the common valid period; trivially benign for a static portfolio (no indicators consume history).

## 9. Rebalance schedule & execution timing

- **Frequency:** monthly. The full portfolio is rebalanced to target at each month-end close (whether or not positions drifted).
- **Deviation from source:** the PortfolioDB card's Technical Notes describe "only annual rebalancing"; this implementation rebalances MONTHLY per the project brief (flagged in the header; for a static portfolio the difference is small).
- **Execution:** Convention A (standardized 2026-10-12) — the monthly target frame is forward-filled to daily with no internal shift; the runner's `B.shift(1)` applies the one-day lag. Positions held between month-ends.

## 10. Worked example

Every month-end T (and every day until the next): TLT 40.0%, SPY 30.0%, IEF 15.0%, GLD 7.5%, DBC 7.5%. If SPY rallies intra-month so the portfolio drifts to 33% SPY, the next month-end rebalances back to exactly 30%.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched on `File = strategy_allweather.py`):
- `allweather`: **6.72% CAGR / 0.83 Sharpe / −23.37% MaxDD** (2006-02-28 → 2026-10-16).
Validation (standalone, vs PortfolioDB): ours 6.65%/0.81/−23.4% (2006-02-06→2026-10-08) vs PortfolioDB 9.02%/0.55/−21.2% (57y). 1Y(Aug-2026): ours +11.4% vs pub +13.4%. 2025 cal +13.6% vs ~+13%; 10Y 5.86% vs 5.56%.

## 12. Known deviations

1. **Rebalance frequency:** card says annual ("only annual rebalancing"); implemented monthly per the project brief — flagged.
2. **Execution timing:** Convention A (T+1) one-day lag; the source describes trading "at the close" — for a static portfolio the effect is negligible (post-fix numbers unchanged, per the header).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel for TLT, SPY, IEF, GLD, DBC (trimmed to common valid period)
target = (TLT 0.40, SPY 0.30, IEF 0.15, GLD 0.075, DBC 0.075)   # constant
for each month-end T:  emit target
forward-fill to daily; runner applies one-day execution lag
portfolio daily return: r(d) = 0.40·r_TLT(d) + 0.30·r_SPY(d) + 0.15·r_IEF(d)
                              + 0.075·r_GLD(d) + 0.075·r_DBC(d)
```
