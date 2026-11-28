# Source — Dynamic Factor Allocation via Momentum-Based Regime Switching

## Citation

Tai, Jim, Stephanie Leung & Justin Jimenez, "Dynamic Factor Allocation
via Momentum-Based Regime Switching", SSRN 6224058, 28 pp.
(Working draft, March 3, 2026; Stashaway, Hong Kong.)
Uploaded PDF: `~/workspace/user/files/6224058.pdf` — verified complete:
28 pages, 11,735,047 bytes, clean text extraction
(`pdfinfo`/`pdftotext`, text runs through p. 28 References),
md5 `b147208ebafe4986248ff7a852ba7821`.
This folder's copy is byte-identical (same md5).

## Why this paper was previously rejected — and what changed

The library previously REJECTED this paper as rules-not-published:
only the abstract + a tradingstrategy.ai summary were available, and
the two hyperparameters, z-score lookbacks, trend-signal definition,
Bull/Bear thresholds, Black-Litterman math, and ETF universe were
undisclosed. The full text now discloses all of those EXCEPT the
Black-Litterman internals (see "Still undisclosed" below). The
build in `research/sandbox/sandbox_strategy_dynfactorregime.py` is
therefore a paper-faithful signal with a LABELED Black-Litterman
reconstruction, not a verbatim replication of the optimizer.

## What the paper claims

- **Signal (§4.2, fully disclosed):** for each of five factors,
  active return = factor return − market (S&P 500) return, using a
  beta = 1 assumption (estimated betas 0.96–1.06, Table 1).
  1. Trend: EWMA of daily active returns, halflife 60 trading days.
  2. Z-score: Z_t = (mu_t − expanding mean of mu) / (expanding SD
     of mu) — expanding window, no rolling lookback parameter.
  3. Smooth Z again with EWMA halflife 60 days.
  4. Regime: Bull if smoothed Z ≥ 0, Bear if smoothed Z < 0.
  Both hyperparameters are 60 days ("roughly 3 months"), identical
  across all five factors (no per-factor tuning).
- **Universe (§4.1, Table 1):** tradeable US equity factors via
  MSCI-index proxies / ETFs: Value VLUE, Size SIZE, Momentum MTUM,
  Quality QUAL, Growth IWF (Russell 1000 Growth). Headline backtest
  uses the underlying MSCI/Russell indices (history to the 1990s);
  the ETF backtest uses the ETFs themselves.
- **Portfolio construction (§5.3):** long-only factor exposures.
  Black-Litterman views of +5% annualized return in Bull regimes
  and −5% in Bear regimes (NOT fitted historical regime means —
  a deliberate stabilizer). Regularization: tracking-error
  constraint vs the equal-weighted factor portfolio and a 50%
  maximum weight per factor. Optimization is re-run whenever any
  factor's regime changes.
- **Backtest assumptions (§5.4):** one-way transaction costs 5 bps,
  execution lag 1 trading day, rebalance lag 5 trading days.
- **Headline result (Table 4, 1998–2025):** factor timing
  12.98% annualized return, 19.54% vol, Sharpe 0.66, Sortino 0.84,
  Calmar 0.25, MaxDD −52.17%, profit factor (monthly) 1.80,
  monthly win rate 64.67%, time to recovery 40.3 months, average
  annual turnover 3.12x — vs equal-weighted factors 11.26%,
  19.20%, Sharpe 0.59, Sortino 0.74, Calmar 0.21, MaxDD −53.79%.
  Monthly outperformance vs EW 54.9% of months; calendar-year
  outperformance 78.6% of years.
- **Alternative hyperparameters (Table 5, 20/20 days, 1998–2025):**
  11.42% return, 19.47% vol, Sharpe 0.59, MaxDD −55.30%,
  turnover 10.86x — i.e. no better than EW once turnover bites.
- **Regime statistics (Table 2, 1-day lagged signals):** Bull vs
  Bear annualized active returns — Value +0.43% vs −0.54%
  (p = 0.0184), Size +2.11% vs −2.09% (p = 0.0004), Momentum +3.47%
  vs +1.62% (p = 0.0239), Quality +1.74% vs +0.71% (p = 0.0374),
  Growth +2.28% vs −1.12% (p = 0.0001). All significant at 5%
  (Mann-Whitney U). Cross-sectional Bull forward return +1.11%
  annualized, t = 1.98, p = 0.047; Bear +0.15%, p = 0.742
  (Table 3) — the asymmetry motivating long-only overweighting
  of Bull factors and only conservative underweighting of Bear.
- **ETF implementability (§5.4, Fig. 7):** ETF portfolio broadly
  matches the index model; annual drag roughly in line with ETF
  expense ratios (~15–20 bps/yr), plus a COVID price/NAV
  dislocation in early 2020.
- **Narrative (§5.4, §6):** outperformance concentrated when
  factor momentum is strong (2020 post-COVID recovery; recent
  growth/momentum overweight on AI/Mag-7 strength);
  underperformance when factor momentum chops sideways, notably
  2021 (value factor whipsaw → regime misidentification and
  larger relative drawdowns).
- **Limitations (§6.1, paper's own):** expanding-window z-scores
  adapt slowly to structural change; binary Bull/Bear oversimplifies
  sideways periods; US-only; 1998–2025 window may not repeat;
  no market impact / slippage / capacity modeling.

## Still undisclosed (gaps the sandbox build labels, not fills silently)

- Black-Litterman internals: tau (view uncertainty scale),
  covariance estimator and window, risk-aversion coefficient,
  implied prior returns construction, and the NUMERIC tracking-error
  limit vs EW (only its existence is stated). The sandbox build
  uses textbook defaults for these (tau = 0.05, delta = 2.5,
  trailing-252-day covariance, Omega = tau × diagonal variance)
  and applies NO numeric TE cap — realized TE is reported instead.
- The exact MSCI/Russell index series behind the 1998–2025 headline
  (the ETFs themselves only exist from 2013, so no ETF build can
  cover 1998–2025).
- Expanding-window burn-in / first-signal date, and the precise
  treatment of the 5-day rebalance lag vs the 1-day execution lag
  (the sandbox uses month-end signals effective next trading day).
- Whether the ±5% views are absolute factor views or views vs the
  market/EW benchmark (read here as absolute views on each factor,
  P = identity — the natural reading of §5.3).

## What was extracted

Full construction (§§4–5, Tables 1–5) and the two published
performance rows (60/60 headline, 20/20 alternative) used for
validation. Appendices A–C are regime charts and per-factor
stability grids only; no additional rules are hidden there.
