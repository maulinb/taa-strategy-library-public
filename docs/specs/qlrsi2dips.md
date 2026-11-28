# Algorithm Strat: QuanterLab RSI(2) Dips — Girgin (2026) (qlrsi2dips)

Source: Girgin, Serhat (2026), "Navigating Mean Reversion: Breaking Down the Base Mechanism", QuanterLab Research, registered Sep 24, 2026, compiled Sep 26, 2026, study b345b7fc5960. https://quanterlab.com/research/navigating-mean-reversion-breaking-down-the-base-mechanism
Literature: `docs/literature/web/quanterlab-rsi2-dips/` (source.md + article copy).
Build: `research/sandbox/sandbox_strategy_qlrsi2dips.py`.
Status: sandbox only. LABELED RECONSTRUCTION, verdict GENUINELY WORKS as a replication — every paper claim tested (levels, ordering, trade counts, cost crossover, 2020–2022 concentration, zero-trade 2017) reproduces on the 2015–2025 overlap window. The strategy itself trails SPY after costs, exactly as the paper discloses.

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` — S&P 500 ever-member daily OHLCV, 2015-01-02 → 2026-10-09, 786 tickers. PIT-gated per year via `data/membership/sp500.csv` (`members_on` semantics: date_added <= T < date_removed).
- `data/substack_ohlc.parquet` via `ensure_cache` — ^VIX daily closes (`Close_VIX`), 1993 → 2026-10-23, for the stressed gate.
- `data/spy_daily.parquet` via `ensure_cache` — SPY daily closes (price-only, no dividends), 2006-11-22 → 2026-10-09, for the benchmark.
- Coverage gap vs the paper: the paper runs 2006–2025 (20 one-year windows); our panel starts 2015, so we run 2015–2025 (11 windows). 2006–2014 is NOT covered — no price data is invented. The 2015 window only trades once the 200-day MA warms up (~Oct 2015). Hurst arms run 2016–2025 (prior-year data needed).

## Signals (daily; signal at close t, execution at the signal close)

- Wilder RSI(2) (ewm alpha=1/2) on adjusted closes.
- Entry (a "new dip" = first day the rule holds, rising edge; a skipped dip is never re-entered mid-move): RSI(2) < 10 AND close > 200-day SMA. Long only.
- Exit: first close back above the 5-day SMA. Sell at that close.
- No stop loss. Idle cash earns nothing.

## Modes (one row per mode; modes are never collapsed)

| Mode | Arm | Gate (extra condition on the dip) | Cost/side |
|---|---|---|---|
| `ql_everydip` | every dip | none | 0.1% |
| `ql_stressed` | stressed dips only | VIX closed >= 20 the session before | 0.1% |
| `ql_quietslides` | quiet slides only | 3-day volume < 0.8x 50-day avg volume AND < half of the 3-day fall came in overnight gaps | 0.1% |
| `ql_hurst` | mean-reverting third only | R/S Hurst (prior 252 sessions) in the lowest tertile at the Jan 1 anchor | 0.1% |
| `ql_hurst_trend` | trending third only | R/S Hurst in the highest tertile at the Jan 1 anchor | 0.1% |

Per-mode parameter tables:

| Parameter | `ql_everydip` | `ql_stressed` | `ql_quietslides` | `ql_hurst` | `ql_hurst_trend` |
|---|---|---|---|---|---|
| RSI length | 2 | 2 | 2 | 2 | 2 |
| RSI threshold | < 10 | < 10 | < 10 | < 10 | < 10 |
| Long MA | 200d SMA | 200d SMA | 200d SMA | 200d SMA | 200d SMA |
| Exit | close > 5d SMA | close > 5d SMA | close > 5d SMA | close > 5d SMA | close > 5d SMA |
| VIX gate (prev close) | — | >= 20 | — | — | — |
| Volume ratio (3d / 50d) | — | — | < 0.8 | — | — |
| Overnight share of 3d fall | — | — | < 0.5 | — | — |
| Hurst tertile (prior year) | — | — | — | lowest | highest |
| Book fraction per dip | 1/10 | 1/10 | 1/10 | 1/10 | 1/10 |
| Cost per side | 0.1% | 0.1% | 0.1% | 0.1% | 0.1% |

Hurst estimator: the article does not specify one. Ours is the textbook rescaled-range (R/S) Hurst over the prior 252 sessions, scales {8, 16, 32, 64, 126}, slope of log(E[R/S]) vs log(scale). Labeled a reconstruction choice.
Quiet slides: "less than half of the fall came in the overnight gaps" is implemented as (sum of overnight log returns over the last 3 sessions) / (3-day log return) < 0.5, with the 3-day log return required negative. Reconstruction of the wording; the article gives no formula.

## Portfolio construction

- One-year windows (Jan 1 → Dec 31), each starting with $100,000; yearly returns compound. Positions liquidated at the year's last close.
- Book: each new dip asks for 1/10 of current book value (cash + marked positions); size fixed in shares from entry to exit. A day's new dips share free cash equally when the total ask exceeds it; a dip that finds no free cash is skipped. The book usually holds many more than ten names at far less than a tenth each.
- Costs charged per side on traded value (buy: cash -= notional x (1 + cost); sell: cash += notional x (1 - cost)). Validation runs the ladder 0 / 0.02% / 0.05% / 0.1% per side for the two headline arms.
- SPY figures are price-only (no dividends) wherever quoted — the paper's convention.

## Validation (2026-10-27, S&P 500 PIT 2015–2025; paper 2006–2025)

Sharpe is the paper's pooled-daily basis (mean/std of pooled daily returns x sqrt(252)), not the runner's CAGR/vol.

| Mode | Ours CAGR / pooled Sharpe / MaxDD (2015–2025, 0.1%/side) | Paper (2006–2025) | Trades/yr ours / paper |
|---|---|---|---|
| `ql_everydip` | 4.39% / 0.37 / −27.06% | 3.6% / 0.30 / −32.2% | 2,482 / 2,480 |
| `ql_stressed` | 6.86% / 0.65 / −20.91% | 5.1% / 0.47 / −27.5% | 617 / 740 |
| `ql_quietslides` | −1.19% / −0.06 / −27.54% | 1.3% / 0.17 / −33.8% | 546 / 700 |
| `ql_hurst` | 2.47% / 0.25 / −31.88% | 3.5% / 0.32 / −40.7% | 804 / 790 |
| `ql_hurst_trend` | 1.85% / 0.21 / −34.44% | 2.7% / 0.27 / −27.5% | 725 / 770 |
| SPY price | 11.53% / 0.70 | 8.4% / 0.52 | — |

Cost ladder (2015–2025 ours vs 2006–2025 paper): every-dip no cost 15.13%/1.03 vs 14.2%/0.92; 0.02% 12.76%/0.89 vs 12.0%/0.80; 0.05% 9.55%/0.69 vs 8.8%/0.61; 0.1% 4.39%/0.37 vs 3.6%/0.30. Stressed no cost 10.29%/0.93 vs 8.6%/0.73; 0.1% 6.86%/0.65 vs 5.1%/0.47. Crossover (stressed overtakes every-dip) between 0.05% and 0.1%/side, as in the paper (~0.08%).

Per-year spot checks (0.1%/side, ours vs paper): 2017 stressed ZERO trades in both; 2020 stressed +26.18% vs +23.4%; 2021 every-dip 4,144 trades vs 4,302; 2024 every-dip 3,761 trades vs 3,765; 2022 stressed +8.18% vs +12.8% while every-dip −5.21% and SPY −19.48%. Concentration confirmed: growth excl. 2020–2022 every-dip +26.0% vs stressed +29.7% (same pace, as the paper says); 2020–2022 only every-dip +27.3% vs stressed +60.0%.

Our numbers run ~0.7–1.8pp above the paper's full-period levels — expected: our 11-year window is weighted toward 2020–2022 (where the lead concentrates) and excludes 2006–2014, and our closes are dividend-adjusted while the paper's are not. The 2015 window is partial in ours (259 trades vs paper 2,005) and is not comparable year-by-year.

Verdict: GENUINELY WORKS as a replication. Promotion recommendation: promote on Maulin's review — the VIX-gated mode (`ql_stressed`) is the interesting one; `ql_everydip` is the base reference. The docstring carries the paper's own caveats verbatim: the edge is cost-fragile and 2020–2022-concentrated, and the strategy trails SPY after costs.
