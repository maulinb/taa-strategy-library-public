# Algorithm Strat: Lead–Lag (Lévy-area) Portfolio — Cartea, Cucuringu & Jin (JEF 89, Nov 2026) (leadlagcartea)

Source: Cartea, Álvaro, Mihai Cucuringu & Qi Jin, "Detecting lead–lag relationships in stock returns and portfolio strategies", *Journal of Empirical Finance* 89 (Nov 2026), Article 101775 (open access). SSRN 4599565 (2023 draft, last revised May 2026), https://ssrn.com/abstract=4599565. Full text verified verbatim from the authors' DPhil thesis (Qi Jin, University of Oxford, July 2025), Chapter 4, via the Oxford ORA repository — same Algorithm 1, Tables 4.1/4.5/4.7 and Section 4.4.1 as the published paper. Read Oct 28, 2026.
Literature: no PDF saved (sandbox only; on promotion, save the JEF open-access article + the ORA thesis chapter to `docs/literature/` per the paper-saving rule).
Build: `research/sandbox/sandbox_strategy_leadlagcartea.py`.
Status: sandbox only. LABELED RECONSTRUCTION (PIT S&P 500, 2016–2026; paper is CRSP 1963–2022), verdict HONEST NEGATIVE — mechanics replicate (turnover 117.0% vs paper 111.3%/day, sign flips 56.3% vs 50.4%, daily vol 0.63% vs 0.59%), but the gross edge is 0.96 bp/day vs the paper's 8.82 and dies at any realistic execution cost (break-even ~0.8 bp/dollar vs the ~3 bp industry standard).

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (FMP daily OHLCV, 2015-01-02 → 2026-10-09, 786 tickers; split-adjusted, price-only closes — no dividends; paper uses CRSP total returns).
- `data/membership/sp500.csv` (PIT S&P 500 add/remove dates, FMP change-log).
- `data/spy_daily.parquet` (SPY ETF close, split-adjusted, price-only, 2006-11-22 → 2026-10-09; the market leg that finances the portfolio, exactly as in the paper).

## Universe

- Each day, the universe is the S&P 500 **as it stood at that day's close** (PIT membership), restricted to members with **no missing returns in the prior 60 trading days** (the paper's rule, §4.3.1.1). The paper instead takes the top 25th percentile by market cap of ALL NYSE/Amex/NASDAQ stocks (~593 names in the 2010s); no shares-outstanding data exists in the repo, so market-cap ranking is impossible here. Direction of bias: the S&P 500 is the most liquid, most covered slice of the market — exactly where slow information diffusion should be weakest (paper §4.4.3 finds lower Sharpe on more-liquid subsets).
- Coverage in our build: 414 of 431 PIT members with complete 60-day returns on 2016-01-01, rising to 504 of 505 by 2026 (paper 2010s avg: 593). Average eligible: ~474 stocks/day.
- Windows: headline 2016-01-01 → 2026-10-09 (2,707 sessions). The panel starts 2015-01-02 and the 60-day lookback needs ~3 months of warmup, so 2015 is warmup only and 1963–2015 incl. the GFC, dot-com and 1970s–90s are NOT covered.
- Data hygiene: names whose 60-day return window has ZERO variance (frozen FMP price, e.g. post-acquisition/delisting — 170 of 195 sessions in 2026, max 2 names/day) are excluded from ranking, because their standardized returns are undefined. The paper's CRSP data has no such case.

## Signals (DAILY cadence by design; signal at close t−1, execution AT the signal close t−1, return earned on day t)

This strategy is daily by design — the paper's whole point is that the edge is a next-day slow-diffusion effect (Table 4.5: daily 24.87%/Sharpe 2.38 beats weekly 12.33%/1.22 and monthly 7.81%/0.86). This is a deliberate deviation from the repo's usual month-end-signal convention.

- Standardize: each stock's daily simple returns over the lookback window are z-scored to zero mean / unit variance over that window (per stock, per ranking day).
- Pairwise Lévy area on the standardized-return paths (trapezoidal / piecewise-linear form): A_ij = 1/2 · Σ_k (x^i_{k−1}·x^j_k − x^j_{k−1}·x^i_k). Computed as one matmul per day: M = Z[:-1]ᵀ·Z[1:], A = (M − Mᵀ)/2. A_ij > 0 means i leads j (paper Theorem 1: E[A] is proportional to the leader's factor loading × the follower's lagged loading, and zero when the lag is not 1).
- Leadership score: stock j's mean pairwise Lévy area against all others, L_j = mean_i A_{j,i}. Rank descending. (The paper says "column mean of C"; with a skew-symmetric matrix the two differ only by sign, and Theorem 1 pins the orientation used here. Verified on synthetic data with known lead-lag structure: ranking recovers 18.7/20 true leaders and 19.2/20 true followers, and flipping the signal flips the return sign exactly.)
- Signal: sign of the leaders' equal-weighted mean RAW return on day t−1 (≥ 0 → buy the followers). Portfolio return on day t = sign · (followers' mean raw return − SPY return).
- No stop loss, no volatility targeting. Sharpe is mean/vol · √252 with RF = 0 (the paper's basis).

## Modes (one row per mode; modes are never collapsed)

| Mode | Score | Lookback | Leaders / Followers | Rebalance |
|---|---|---|---|---|
| `levy60` | Lévy area | 60 days | top / bottom 20% | daily |
| `levy30` | Lévy area | 30 days | top / bottom 20% | daily |
| `levy40` | Lévy area | 60 days | top / bottom 40% | daily |
| `avgcorr60` | Avg Cross-Cor (C2) | 60 days | top / bottom 20% | daily |
| `levy_weekly` | Lévy area | 60 weeks | top / bottom 20% | weekly |

- `levy60` is the paper's headline (Algorithm 1, Table 4.1). `levy30` is the paper's "previous 30 to 60 days" range (§4.2.4). `levy40` is the Appendix A.6 alternative proportion (top/bottom 40%).
- `avgcorr60` uses the paper's C2 statistic: C2(A,B) = max_{ℓ=1..10} Corr(R_A,t, R_B,t+ℓ) − max_{ℓ=1..10} Corr(R_A,t, R_B,t−ℓ), lag 0 excluded (including it would make C2 ≈ 0 for most pairs because the contemporaneous market correlation dominates both maxima), lags capped at ±10 days (paper: T = lookback window = 60; at lag 60 the overlap is zero and the sample correlation is pure noise, so the cap is the only statistically sound reading). Labelled approximate — the thesis's eq. (4.3) is garbled in the PDF text layer.
- `levy_weekly` is the paper's Table 4.5 weekly variant: Friday-to-Friday compounded returns, 60-week lookback, ranked and rebalanced weekly, signal = leaders' prior-week mean return. The alternative reading (w = 12 weeks ≈ 60 trading days) is NOT implemented.
- NOT built: the paper's Market-Cap and Turnover benchmark portfolios (need market cap / shares outstanding / turnover data that do not exist in the repo); the clustered variant (12 blocks, spectral/Hermitian clustering); the intermediate Q1→Q2→Q3→Q4 chain (§4.4.4); the Max Cross-Cor (C1) ranking (its exact ranking use is ambiguous from the garbled text).

## Portfolio construction (the book)

- Zero initial value: $1 long / $1 short ($2 gross). When the signal is positive, long the equal-weighted followers and short $1 of SPY; when negative, short the followers and long $1 of SPY. Followers are equal-weighted (1/n each); the SPY leg is a single $1 position.
- Rebalanced at the close auction every day (weekly mode: every Friday close). The paper notes there is no bid-offer spread in the closing auction (§4.4.1).
- Turnover (paper eq. 4.7): TVR_t = Σ_i |d_i^t − d_i^{t−1}| / Σ_i |d_i^{t−1}| over dollar values held, both legs, with yesterday's weights drifted by the returns they earned. A sign flip gives TVR = 2 by construction.
- Costs: charged as (per-dollar execution cost) × (daily turnover ratio), the paper's §4.4.1 model. Cost ladder reported: 0 / 1 / 2 / 3 / 5 / 7 / 10 bp per dollar traded. The paper's cost accounting is ambiguous by a factor of 2 against a strict gross-exposure reading (return is quoted per $1 of long notional on a $1-long/$1-short portfolio); the conservative ×2 variant is reported alongside the headline net for every mode at 3 bp.
- Cash earns nothing; dividends are excluded (price-only, like the paper's SPY leg here — the paper itself uses CRSP total returns, so this is a small deviation, ~0.6 bp/day on the market leg, roughly cancelling since the signal flips ~56% of days).

## Validation (2026-10-28, PIT S&P 500, 2016-01-01 → 2026-10-09)

CAGR / Sharpe (mean/vol · √252, RF = 0) / MaxDD, gross unless stated. Paper figures are 1963–2022, gross.

| Mode | Ours gross | Paper gross | Ours net @ 3 bp | Paper break-even |
|---|---|---|---|---|
| levy60 | 1.94% / 0.24 / −28.64% (0.96 bp/day, vol 0.63%) | 24.87% / 2.38 / −24.67% (8.82 bp/day, vol 0.59%) | −6.69% / −0.65 / −55.55% | profitable ≤ 7 bp |
| levy30 | 3.86% / 0.43 / −25.14% (1.71 bp/day, vol 0.64%) | — (30d window in §4.2.4 range) | −5.27% / −0.48 / −51.80% | — |
| levy40 | −0.17% / 0.02 / −24.40% (0.08 bp/day, vol 0.54%) | — (App. A.6 alternative) | −8.50% / −0.99 / −64.51% | — |
| avgcorr60 | 0.99% / 0.15 / −24.34% (0.57 bp/day, vol 0.60%) | 27.97% / 2.21 / −28.64% (9.79 bp/day) | −7.08% / −0.72 / −56.00% | profitable ≤ 7 bp |
| levy_weekly | −4.41% / −0.42 / −45.38% (−7.77 bp/week, vol 1.34%/week) | 12.33% / 1.22 / −26.65% (weekly, Table 4.5) | −6.05% / −0.60 / −53.97% | — |

Full cost ladder (levy60, CAGR): 0 bp +1.94%, 1 bp −1.02%, 2 bp −3.90%, 3 bp −6.69%, 5 bp −12.04%, 7 bp −17.08%, 10 bp −24.11%. Break-even ≈ 0.8 bp/dollar (paper: ~7 bp). Conservative ×2 cost reading at 3 bp: levy60 −14.60%, levy30 −13.61%, levy40 −16.14%, avgcorr60 −14.52%, levy_weekly −7.66%.

Turnover diagnostics (ours vs paper): levy60 mean turnover 117.0% vs 111.3%/day, sign flips 56.3% vs 50.4% of days, composition change 16.5% vs 23.6%. avgcorr60: 110.3%, 51.4%, 24.0% — closest to the paper's turnover diagnostics.

Year-by-year gross, levy60 (ours): 2016 +12.9%, 2017 +1.0%, 2018 +3.8%, 2019 −7.7%, 2020 +20.1%, 2021 −7.7%, 2022 +3.7%, 2023 +13.1%, 2024 +2.7%, 2025 −1.3%, 2026 −14.6% (YTD thru Oct 9). Best mode by year is usually levy30 (2020 +22.8%, 2023 +16.3%).

Worst drawdowns, levy60 gross: peak 2025-04-22 → trough 2026-10-08, −28.64%, not recovered; peak 2021-06-03 → trough 2022-03-18, −15.37%, recovered 2023-06-02; peak 2019-02-01 → trough 2020-03-24, −14.93%, recovered 2020-05-27.

What replicates: the mechanics — turnover, flip rate, daily volatility (0.63% vs paper 0.59%), the frequency ladder's DIRECTION (daily beats weekly in our window too: +1.94% vs −4.41% gross), and the cost ladder's shape (net falls ~3pp per bp of cost). The 2020 stress year is positive in every mode.

What does not: the LEVEL of the edge — 0.96 vs 8.82 bp/day for levy60, 0.57 vs 9.79 for avgcorr60. Every mode is net negative at the ~3 bp industry-standard cost, and levy_weekly is negative even gross. The paper's Sharpe > 2 does not survive in the modern S&P 500 window.

Why it plausibly fails here (paper's own terms): (1) universe — the S&P 500 is the most liquid slice, where slow diffusion is weakest (§4.4.3); (2) era — 2016–2026 is the HFT era, in which the paper itself documents information diffusing within the day; (3) the paper's universe is broader (top-quartile market cap of all listed stocks, ~593 names incl. smaller names where the effect should be stronger). A faithful CRSP 1963–2022 replication is DATA-BLOCKED, so this verdict is about the feasible modern large-cap window, not about the paper's 60-year claim.

## Promotion recommendation

DO NOT PROMOTE. Honest negative in the feasible window: every mode loses money net of realistic costs, and the weekly variant loses money even gross. The file is worth keeping in the sandbox as a documented negative (mechanics validated, signal absent) so the candidate is not re-built. Revisit only if daily CRSP data (1963–2022, top-quartile market cap) becomes available for a faithful-window test.
