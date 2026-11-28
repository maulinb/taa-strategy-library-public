# Algorithm Strat: Mispricing x IVOL Short — Stambaugh, Yu & Yuan (2015) (syyshort)

Source: Robert F. Stambaugh, Jianfeng Yu & Yu Yuan, "Arbitrage Asymmetry and the Idiosyncratic Volatility Puzzle", Journal of Finance 70(5), 2015.
Literature: paper-map row `data/paper_algorithm_map.csv` line 794 (search "syyshort").
Build: `research/sandbox/strategy_syyshort.py` (sandbox-only; QUARANTINED, not promoted).
Status: SANDBOX, 2026-11-14. **LABELED RECONSTRUCTION** — 9 of the paper's 11 anomalies, market-model IVOL (paper: FF3), S&P 500 PIT universe (paper: CRSP all-stocks), equal-weight cells (paper: value-weight). Promotion is Maulin's call; the Nov 2026 #40 verdict is that the drift vs the Oct 15 baseline is data vintage (see Validation) — the gate can only close by re-baselining on a frozen snapshot (§5.5) + review.

## Data

- `data/sp500_prices.parquet` via `ensure_cache` (PIT S&P 500 daily closes, 1995+) for prices, momentum, and IVOL residuals.
- `data/fundamentals_ttm_pit.parquet` via `ensure_cache` (monthly PIT fundamentals: ta, ni_ttm, gp_ttm, cfo_ttm, debt, equity, cash, ca, cl, shares) for the 9 anomaly inputs. Fundamentals joined with a 1-month PIT lag.
- `data/taa_prices.csv` via `ensure_cache` (SPY + BIL daily) for the 200d-MA gate and the gated mode's cash leg. (Nov 2026 #40: this was `HERE/data/taa_prices.csv` and every sandbox run died in `_load_panels` — the quarantine move broke it; now resolves via `ensure_cache` like the other two panels.)
- PIT membership from `data/membership/sp500.csv`.
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored; the strategy self-loads the three sources above. Missing/empty cache fails loudly via `ensure_cache` (never silently degrades).
- Deviations (from the docstring): 9 of the paper's 11 anomalies (composite equity issues dropped — subsumed by net issues; investment-to-assets dropped — no capex data); equal-weight cells (paper: value-weight); S&P 500 PIT universe (paper: CRSP all-stocks); IVOL vs SPY single-factor residuals (paper: FF-3); sample 2017-2026 (paper: 1965-2011); 0% borrow cost assumed, 0% interest on short proceeds (repo convention).

## Signals (monthly, month-end formation)

- Mispricing composite: average of rank percentiles across 9 anomalies, higher = more overpriced. The 9: (1) distress proxy = mean rank of debt/ta and -ni_ttm/ta; (2) simplified Ohlson O-score = -ni/ta + debt/ta - cash/ta - ca/cl; (3) net stock issues = 1y % change in shares; (4) total accruals = (ni_ttm - cfo_ttm)/ta; (5) net operating assets = (ta-cash)/ta - equity/ta; (6) 12-1 momentum, inverted (low momentum = overpriced); (7) gross profitability = -gp_ttm/ta; (8) asset growth = 1y % change in ta; (9) ROA = -ni_ttm/ta. Each anomaly is ranked so the highest rank = the value the literature associates with the lowest abnormal return (SYY Section II).
- IVOL: 21-trading-day standard deviation of SPY-regression residuals (daily).
- Independent 5x5 mispricing x IVOL sort each month-end; trade the extreme cells. A month needs >= 100 candidates for a valid 5x5 sort (MIN_CANDIDATES).
- The Oct 2026 month-end conversion is a value/label no-op for this file: month-end closes were already reindexed to last-trading-day labels by period before the change, so pre/post code are bit-identical on the same data on all 3 modes (verified Nov 2026, #40). The `main()` changes are diagnostics only.
- Gate (gated mode only): SPY vs its 200-day moving average at month-end; the short book runs only when SPY < 200d MA, else 100% BIL.

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Per-mode parameters |
|---|---|---|
| `syy_short` | Unconditional short book: short the most-overpriced x highest-IVOL cell, equal-weight, monthly | Fully invested short book; no cash leg |
| `syy_gated` | Short book ONLY when SPY < 200d MA at month-end, else 100% BIL (opportunistic gate — our addition) | cash role: BIL; gate = SPY < 200d MA |
| `syy_ls` | Long-short reference: long cheapest x low-IVOL / short most-overpriced x high-IVOL, 50/50 dollar-neutral | Long leg +0.5 / short leg -0.5; no cash leg |

Each mode carries its own `"tickers"` dict (cash role: none except `syy_gated` → BIL); logic reads config, never literals.

## Portfolio construction

- Monthly rebalance at month-end closes; equal-weight within each cell; no leverage beyond the 50/50 long-short in `syy_ls`.
- Gross of borrow costs throughout (net would be worse — Beneish et al.: net short returns often < 1/3 of gross).
- First position 2017-02-28; last close 2026-10-09.

## Validation (runner path, 2017-02-28 → 2026-10-09, re-measured Nov 2026)

| Mode | Ours CAGR / Sharpe / MaxDD | Oct 15 baseline | Δ vs baseline |
|---|---|---|---|
| `syy_short` | -23.36% / -0.77 / -92.88% | -25.92% / -0.836 / -95.18% | +2.56pp — vintage, gate NOT closed |
| `syy_gated` | -6.90% / -0.34 / -59.53% | -7.40% / -0.362 / -63.21% | +0.50pp — vintage (at the gate edge) |
| `syy_ls` | -2.84% / -0.24 / -39.05% | -5.03% / -0.415 / -51.04% | +2.19pp — vintage, gate NOT closed |

Published (1965-2011 CRSP, Table II): among the most-overpriced stocks, benchmark-adjusted returns fall monotonically in IVOL, and the most-overpriced x highest-IVOL cell is the worst performer.

What validates: nothing about the LEVEL on this window — the directional test FAILS: the unconditional short book bled through a historic large-cap bull market. This does not falsify SYY (their result is cross-sectional and regime-conditioned: the overpriced-IVOL effect is strongest when overpricing is being corrected / after high sentiment), but the raw short leg is not harvestable unconditionally on recent large-cap data, gross of borrow costs. The Oct 15 23:41 panel pull gives -21.32% / -6.85% / -1.28% — the three surviving panel vintages span `syy_short` -21.32% to -25.92%, so the baseline gap is data vintage, not code.

Gate verdict (re-measured Nov 2026): the 200d-MA gate as specified ANTI-works. It fires at the END of selloffs (2018-12, 2020-03, 2022-06/09, 2025-04 month-ends) and the short book is then held through the snap-back: worst held months Apr-2020 (-22.27%), Oct-2022 (-14.45%), Jan-2023 (-13.43%), Nov-2023 (-13.30%), Jun-2019 (-11.68%). Over the 20 months the book was actually held it compounded at -40.92% annualized vs +2.21% for BIL over the same months. A usable gate would need to fire BEFORE the breakdown (sentiment/credit leading indicators), not after.

Drawdown (`syy_short`, re-measured Nov 2026): one continuous bleed, peak 2017-05-03 → trough 2026-08-13, -92.88%, NOT recovered. The COVID crash payoff in Mar 2020 brought the book back to just below its 2017 peak, then the melt-up resumed. (On the older data vintage the Mar-2020 payoff did reach the 2017 peak, which split this into two episodes.)

## Flags owed

- The SYY short corner is a regime instrument, not an all-weather return stream: on 2017-2026 large-cap data it only made money in the single fastest crash on record, and gave it all back (and more) in the rebound.
- The 200d-MA gate anti-works as specified — do not present `syy_gated` as a fix for the unconditional bleed; it loses -40.92% annualized while held.
- Gross of borrow costs — net-of-borrow results would be worse. The short cell paid only in the Mar-2020 crash month (short cell -29.17% vs -16.79% for all candidates, Oct 12 vintage figure).
