# Algorithm Strat Spec — newfoundmacromom (Newfound Macro + Momentum Factor Rotation)

Source: Yuling "Ivey" Zhang, Newfound Research, "Macro and Momentum
Factor Rotation", Flirting with Models blog, 2019-09-30
(https://blog.thinknewfound.com/2019/09/macro-and-momentum-factor-rotation/amp/).
Replication of MSCI's Adaptive Multi-Factor Allocation on US factors.
Sandbox file: `research/sandbox/sandbox_strategy_newfoundmacromom.py`
Literature: `docs/literature/web/newfound-macromom-factor-rotation/`
(page.html + page-text.md + source.md; no PDF — see the strategy
docstring SOURCE section for why).

HINDSIGHT-BIAS LABEL: the MSCI state baskets sit at the 98th
percentile of 160,000 possible state/factor configurations (the
post's own random-sampling test). Treat the macro arm as a
hindsight-flagged reconstruction, not out-of-sample evidence.

## 1. Universe and data

- Six factor roles, one ticker each (roles in
  `NEWFOUND_MODE_REGISTRY` / `_FACTOR_ROLES`, never literals in
  logic): Value VLUE, Size SIZE, Low Volatility USMV, High Yield
  HDV (high-dividend-yield proxy, NOT high-yield bonds), Quality
  QUAL, Momentum MTUM. Prices from `data/taa_prices.csv` via
  `ensure_cache`.
- DEVIATION D1 (labeled adaptation): the post uses MSCI USA
  factor INDEX returns, 1997–2019. No MSCI factor index series is
  in the repo, so liquid iShares ETFs stand in. Common window
  starts Jul 2013 (QUAL inception 2013-07-18 is binding; SIZE /
  VLUE / MTUM 2013-04-18; USMV 2011-10-20; HDV 2011-03-31).
  Absolute numbers are NOT comparable to the blog — only gaps
  vs the file's own `ew6` mode on the same window are.
- Macro data: `data/newfound_macro.csv` via `ensure_cache`
  (builder `data/pull_newfound_macro.py`, registered in
  `data/ensure_cache.py`): monthly CFNAI from FRED, 1967-03
  through 2026-08 at build time.
- DEVIATION D2 (partial implementation, labeled): only CFNAI
  is implementable. PMI (ISM) was deleted from FRED in June
  2016 with no free replacement; the Philadelphia Fed ADS
  download returns a bot-challenge page to headless fetches.
  The post's three-indicator blended portfolio therefore
  cannot be built here, and no substitute indicator is smuggled
  in under a PMI/ADS label.

## 2. Signal construction (per month-end rebalance)

Signal day = last trading day of the month (monthly closes =
last price-panel close in each calendar month; months missing
any factor close are dropped from the monthly grid).

MACRO (CFNAI only):
- Monthly CFNAI series (month-end). spread_t = trailing 3-month
  MA minus trailing 12-month MA (both including month t).
  slope_t = spread_t − spread_{t−1}.
- Classification (D4 tie-breaks: spread >= 0 counts as above
  zero, slope >= 0 counts as increasing):
  Expansion = spread >= 0 and slope >= 0; Slowdown = spread >= 0
  and slope < 0; Recovery = spread < 0 and slope >= 0;
  Contraction = spread < 0 and slope < 0.
- D3 publication lag (look-ahead guard): the state of CFNAI
  reference month m is usable at the month-end m+1 rebalance,
  implemented by shifting state dates forward one MonthEnd.
  The post states no lag; its backtest plausibly used final
  revised values. Residual caveat: the cache holds
  latest-vintage CFNAI, so a revision look-ahead remains and
  is disclosed, not denied.

MOMENTUM:
- Trailing total return over 1 / 6 / 12 months from monthly
  closes (month-end to month-end). Rank the six factors
  descending; D5 tie-break: factor-role name ascending.
  Hold the top 3.

## 3. Portfolio construction (per mode)

All weights are equal-weighted within the selected sleeve;
a month with no valid signal keeps prior weights (D6 fallback,
never a forced thin basket).

- `macro_cfnaI`: the MSCI basket for the lagged CFNAI state —
  Expansion: Momentum, Size, Value; Slowdown: Momentum,
  Quality, Low Volatility; Contraction: Low Volatility,
  Quality, Value; Recovery: Size, Value, High Yield — each
  at 1/3.
- `mom_1m` / `mom_6m` / `mom_12m`: top-3 factors by the
  respective trailing return, each at 1/3.
- `ew6`: all six factors at 1/6 (the post's naive benchmark).
- `macro_mom_blend`: 50% `macro_cfnaI` weights + 50% `mom_6m`
  weights (D7: OUR construction testing the post's closing
  proposal to blend the approaches; the post does not test
  a 50/50 blend).

## 4. Execution and costs

- Monthly month-end signals (library convention, D6): weights
  set at the signal close earn returns from the next trading
  day (`w.shift(1)` convention). Daily weights are the monthly
  rows forward-filled; days before the first signal carry no
  weights and are excluded from return series (zero weight x
  a real return is NOT counted as a 0.0 return day — see
  `_port_returns`).
- Weights are zeroed where a ticker has no price that day and
  renormalized over available holdings; a day with zero total
  weight sits in cash.
- Costs: none (post reports gross of all fees, transaction
  costs and taxes). No cost is invented here.

## 5. Validation (standalone run 2026-10-24, gross of costs)

Blog (MSCI indices, gross): macro blended 10.2% / 14.1% / 0.76
(Nov 1997–Aug 2019); momentum 6m 9.1% / 13.2% / 0.75 (Dec
1998–Aug 2019); MSCI US Index 7.3% / 15.0% / 0.55.
Macro rebalance frequency blog: 8.7/year; momentum 6m: 5.2/year.

Ours (ETF window, CFNAI-only macro, lagged; Sharpe = daily
mean/std x sqrt(252), no Rf subtraction):

| mode | window | CAGR | Sharpe | vol | MaxDD | signals | changes/yr |
| --- | --- | --- | --- | --- | --- | --- | --- |
| macro_cfnaI | Aug 2013–Oct 2026 | 12.82% | 0.83 | 16.74% | −37.36% | 159 | 6.6 |
| mom_1m | Sep 2013–Oct 2026 | 13.81% | 0.92 | 16.05% | −35.12% | 159 | — |
| mom_6m | Feb 2014–Oct 2026 | 14.14% | 0.93 | 16.24% | −34.90% | 154 | 6.5 |
| mom_12m | Aug 2014–Oct 2026 | 14.53% | 0.94 | 16.51% | −33.70% | 148 | — |
| ew6 | Aug 2013–Oct 2026 | 13.17% | 0.90 | 15.66% | −35.72% | 160 | — |
| macro_mom_blend | Feb 2014–Oct 2026 | 13.53% | 0.89 | 16.43% | −36.11% | 153 | — |

Same-window gaps vs ew6: macro_cfnaI −0.36pp CAGR
(−0.02%/mo, n=159); mom_1m +0.26pp; mom_6m +0.87pp
(+0.06%/mo, n=153); mom_12m +1.43pp; blend +0.26pp
(+0.02%/mo, n=153). SPY beats or ties every arm on its
window (e.g. macro 12.82% vs SPY 14.68%; mom_12m 14.53%
vs SPY 14.60%). Worst episode for every arm is the COVID
crash (Feb–Mar 2020); the macro arm's −37.36% is deeper
than ew6's −35.72%.

VERDICT: MIXED, leaning honest-NEGATIVE for the macro arm.
The blog's macro outperformance does not survive a
single-indicator, lagged, ETF implementation; momentum adds
a small edge over EW6 but nothing beats SPY, and the blend
adds nothing over momentum alone. Do not promote on this
evidence. What would change the verdict: vendored PMI + ADS
restoring the true three-indicator blend, or an MSCI-index
(pre-2013) window test.

## 6. How to run / extend

- Standalone: `python3 research/sandbox/sandbox_strategy_newfoundmacromom.py`
- Rebuild macro cache: `python3 data/pull_newfound_macro.py --force`
- To add PMI/ADS: vendor the series as columns in
  `data/pull_newfound_macro.py`, extend `_monthly_weights`
  with one mode per indicator plus a three-way blend mode,
  and update the docstring SOURCE / D2 / WHERE TO FIND
  RESULTS sections. Do not relabel a substitute indicator
  as PMI or ADS.
