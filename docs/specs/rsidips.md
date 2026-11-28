# Algorithm Strat: RSI(2) Dips — QuanterLab / Girgin (Sep 2026) (rsidips)

Source: QuanterLab Research, Serhat Girgin, "Navigating Mean Reversion: Breaking Down the Base Mechanism" (registered Sep 24, 2026), https://quanterlab.com/research/navigating-mean-reversion-breaking-down-the-base-mechanism. Underlying rule: Connors & Alvarez (2008), *Short Term Trading Strategies That Work*.
Literature: QuanterLab web source (no PDF — practitioner web page; rule verified from the live page Oct 28, 2026).
Build: `research/sandbox/sandbox_strategy_rsidips.py`.
Status: sandbox only. LABELED RECONSTRUCTION (PIT S&P 500, 2016–2025 windows; paper is 2006–2025), verdict PARTIAL — mechanism, cost ladder, trade counts, and the VIX gate's edge at 0.1%/side all replicate; quiet slides fail in our window and the Hurst ordering reverses.

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (FMP daily OHLCV, 2015-01-02 → 2026-10-09, 786 tickers; split-adjusted, price-only closes — no dividends, matching the paper).
- `data/membership/sp500.csv` (PIT S&P 500 add/remove dates, FMP change-log).
- `data/vix_cache.csv` via `ensure_cache` (daily VIX closes, 1990 → present).
- `data/GSPC_daily.csv` (S&P 500 index price — the SPY-price benchmark; price-only, no dividends).

## Universe

- Per one-year window (Jan 1 – Dec 31), the universe is the S&P 500 **as it stood on Jan 1** of that year (PIT membership), fixed for the window — members removed mid-year stay tradeable ("members included whatever became of them later"). A member counts only when the vendor has its prices.
- Coverage in our build: 416 of 431 members priced in 2016, rising to 500 of 500 in 2025 (paper's vendor: 345 in 2006 → 498 in 2021). Same missing-name flavour as the paper's own data.
- Windows: headline 2016–2025 (10 full years). The panel starts 2015-01-02 and the 200-day SMA needs ~10 months of warmup, so 2016 is the first full window (2015 is warmup only) and 2006–2015 incl. the GFC are NOT covered. 2026 is partial (panel ends 2026-10-09) and excluded.

## Signals (daily; signal at close t, execution AT the signal close t)

- Wilder's RSI(2) on daily closes (ewm alpha = 1/2).
- 200-day SMA and 5-day SMA on close.
- A **dip** is the FIRST day the entry rule fires (RSI(2) newly below 10) — a dip skipped for lack of cash is never bought mid-move.
- Entry: close > 200-day SMA AND RSI(2) < 10.
- Exit: close > 5-day SMA (first close back above it).
- Long only. No stop loss. Average hold ~4.0 days (every-dip), ~3.7 days (stressed).

## Modes (one row per mode; modes are never collapsed)

| Mode | Gate on top of base entry | Trades/yr (ours) | Trades/yr (paper) |
|---|---|---|---|
| `everydip` | none | 2,734 | 2,480 |
| `stressed` | VIX closed ≥ 20 the session before the dip | 689 | 740 |
| `quietslides` | 3-day mean volume < 0.8× 50-day mean volume AND overnight-gap share of the 2-day fall < 0.5 | 571 | 700 |
| `hurst_mr` | dip on a ticker in the most mean-reverting Hurst third | 885 | 790 |
| `hurst_tr` | dip on a ticker in the most trending Hurst third | 870 | 770 |

- VIX gate level 20 fixed from 1990–2005 (mean 19.45), not tuned on the walk years. One-session lag because the VIX settles after the stock market closes.
- Quiet-slide definitions are INFERRED (the paper gives prose only): fall = close[t−2] − close[t]; overnight part = sum of the downward overnight gaps into t−1 and t; volume means are trailing, including the last 3 days.
- Hurst: rescaled-range (R/S) Hurst on daily log returns over the prior 252 sessions, scales 8/16/32/64/126, ranked at each Jan 1 into thirds; tickers with < 200 valid returns are excluded from the thirds. The paper's exact estimator is not stated.

## Portfolio construction (the book)

- Each window starts with $100,000 cash, flat. Each new dip asks for **1/10 of the book** (cash + positions marked at that close, after exits) and **keeps its size to exit** (fixed share count).
- Same-day new dips share free cash equally when it is short; a dip that finds no free cash at all is skipped. The book usually holds many more than ten names (avg ~43 concurrent positions in every-dip); most positions end up far smaller than a tenth.
- Positions are liquidated at the last close of each window (with cost), so yearly returns are self-contained and compound like the paper's.
- Costs: charged per side on every buy and sell. Cost ladder reported: 0 / 0.02 / 0.05 / 0.10% per side; a round trip pays twice. Every 0.01%/side costs the every-dip book ~1pp of growth a year; the gated book only ~1/3pp.
- Cash earns nothing; dividends are excluded (price-only, like the paper).

## Validation (2026-10-28, PIT S&P 500, 2016–2025)

CAGR / pooled Sharpe (pooled over daily returns of all windows, RF = 0) / MaxDD on the chained yearly windows. Paper figures are 2006–2025.

| Mode | Ours 0 cost | Paper 0 cost | Ours 0.1%/side | Paper 0.1%/side |
|---|---|---|---|---|
| everydip | 15.59% / 1.02 / −19.35% | 14.2% / 0.92 / −24.9% | 3.90% / 0.33 / −29.50% | 3.6% / 0.30 / −32.2% |
| stressed | 10.71% / 0.93 / −19.17% | 8.6% / 0.73 / −25.0% | 6.89% / 0.63 / −20.96% | 5.1% / 0.47 / −27.5% |
| quietslides | 4.40% / 0.45 / −22.28% | 8.2% / 0.72 / −23.4% | −2.12% / −0.15 / −33.81% | 1.3% / 0.17 / −33.8% |
| hurst_mr | 10.04% / 0.75 / −24.53% | 11.6% / 0.87 / −22.1% | 1.45% / 0.17 / −33.04% | 3.5% / 0.32 / −40.7% |
| hurst_tr | 11.59% / 0.88 / −22.30% | 10.6% / 0.82 / −22.1% | 2.84% / 0.28 / −31.45% | 2.7% / 0.27 / −27.5% |
| SPY price (benchmark) | 12.96% / 0.77 / −33.92% (our window) | 8.4% / 0.52 / −57.4% | — | — |

Per-trade (0.1%/side): every-dip win 63.9%, avg trade +0.09%, avg hold 4.0d, invested 97.9% of days; stressed win 69.7%, avg trade +0.56%, avg hold 3.7d, invested 38.9% of days (zero trades in 2017, as in the paper).

Year-by-year at 0.1%/side (ours vs paper), stressed: 2020 +21.5% vs +23.4%, 2021 +17.6% vs +19.3%, 2022 +8.0% vs +12.8%, 2017 +0.0% vs +0.0%. Every-dip: 2020 +14.3% vs +12.3%, 2021 +13.7% vs +13.0%, 2022 −4.5% vs −1.8%, 2024 +22.2% vs +18.6%.

Event bounce (paper Table 3 analogue, next-open entry, 20 days after a dip): stressed +1.80% (+0.38 vs SPY) vs paper +2.13% (+0.49); calm +0.46% (−0.25) vs +0.53% (−0.08); all +0.79% (−0.10) vs +0.94% (+0.06). Up-after-5-days share: stressed 57.7% vs paper 57.5%; calm 53.5% vs 54.2%. 33,697 dips (paper: 65,205 over 20 years).

What replicates: the bounce is real and concentrated in stressed dips; the cost ladder (every-dip matches SPY at ~0.05%/side, keeps 3.9% at 0.1%); the VIX gate flips the order above ~0.08%/side (ours: stressed 6.89% vs every-dip 3.90% at 0.1%); trade counts; the 2020–22 concentration (excluding 2020–22 the two books grow ~3.4% vs ~2.4%/yr — gap narrows sharply, as the paper says); the gated book sitting idle in calm bull years.

What does not: quiet slides are negative at 0.1%/side in our window (−2.12% vs paper +1.3%) and never recover their worst drawdown (−33.81%, peak 2018-01-26, not recovered by 2025-12-31); the Hurst ordering reverses (trending third beats mean-reverting at every cost, by +1.6pp CAGR at 0 cost and +1.4pp at 0.1%; paper has MR ahead by +1.0pp / +0.8pp). Both books lag buy-and-hold SPY price at 0.1%/side in our window (3.90% / 6.89% vs 12.96%), as in the paper (3.6% / 5.1% vs 8.4%).

Distinct from `strategy_rsi2.py` (Krueger index-level RSI(2) holdout) and `sandbox_strategy_connorsrsi.py` (Connors RSI(4) on SPY/QQQ ETFs): this is the stock-level PIT S&P 500 RSI(2)-dip rule with the VIX gate and the 1/10-of-book sizing.
