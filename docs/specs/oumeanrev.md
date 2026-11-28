# Quanter Lab OU Mean Reversion — Builder-Grade Spec

**File:** `research/sandbox/sandbox_strategy_oumeanrev.py` (class `OuMeanRev`)
Source: Serhat Girgin (Quanter Lab), "Ornstein-Uhlenbeck Mean Reversion
Process Applied on S&P 500 Point-in-Time Constituents over 20 Years:
Short Half-Life Against Trending Assets",
https://quanterlab.com/research/ornstein-uhlenbeck-mean-reversion-process-applied-on-s-p-500-point-in-time
(study window 2006–2025; featured on Quantocracy 2026-10-24). Labeled
reconstruction: the article publishes the complete rule and headline
figures (see below); the implementation is built from that spec.

Published targets (2006→2025, prices EXCLUDE dividends, no costs,
Sharpe on joined daily path with no cash rate taken off):
- Short half-life: $1 → $2.78, 5.2% CAGR, Sharpe 0.55, −33% MaxDD (2008);
  win rate 67%, 913 trades, ~9 trades/stock/year, ~3/4 of money in cash.
- Trending: $1 → $1.90, 3.3% CAGR, Sharpe 0.29, −41% MaxDD; win rate 64%,
  844 trades.
- SPY: $1 → $5.38, 8.8% CAGR, Sharpe 0.51, −56% MaxDD.
- At SPY's risk (each share 1.88× bigger): short half-life $1 → $5.75
  (9.1%/yr, MaxDD 55%) vs SPY $5.38.
- Kelly: half Kelly $2.90, full Kelly $3.01; at SPY's risk full Kelly
  7.9%/yr (worse than equal shares). "Kelly changed little."
- Costs at 0.1% per purchase and sale: −1.8pp/yr from the short half-life
  portfolio as run, −3.4pp at SPY's risk.

## Panel contract

PIT_MANAGED_UNIVERSE. The strategy ignores the runner's panel and loads
its own data: `data/taa_prices.csv` via `ensure_cache` plus
`data/membership/sp500.csv`. No panel trimming is applied by the runner
(the PIT-managed exemption), because the strategy manages its own
universe, semiannual cadence, and validation window. DATA_SOURCES
declares both CSVs.

## Universe

- Article: S&P 500 members as they stood on each test date
  (point-in-time); every member "with a reliable price history" is ranked.
- This build (labeled deviations):
  - POINT-IN-TIME S&P 500 membership from `data/membership/sp500.csv` —
    a stock is a member at signal date s if `date_added <= s` and
    (`date_removed` is null or `> s`); a stock removed ON the signal date
    is already out (D4, matches the quanterlab_rocmom build; the article
    does not state its convention).
  - Candidates at signal date s must have ≥200 valid closes in the past
    252 trading days (MIN_VALID), after which scattered gaps are
    forward-filled up to 5 trading days, window-local (D6). A longer gap
    disqualifies the candidate.
  - D10 data-quality screen (repo-panel hygiene, not in the article):
    a candidate is disqualified if its RAW 252-day window has 5+
    consecutive unchanged closes (a run of five zero returns) or any
    one-day |return| > 100%. The repo panel carries broken series for
    some delisted names (CPWR, EP: price flat for weeks, then a jump to
    an exact multiple — a stale-vendor artifact). Without the screen
    CPWR was picked in 4 windows and produced +100–376% "trades" from
    the artifact. Measured: 26 candidate-selections disqualified across
    the 40 tests (EP 13, CPWR 8).
  - Coverage (D2): the repo panel has NO column at all for ~150 of the
    480 members on 2006-01-03 (delisted names the repo never carried),
    so only 279/330 in-panel members are measurable in 2006 vs the
    author's ~2/3 of members. Early selections are drawn from a
    survivor-tilted pool; coverage rises to 489/495 by Jul 2025.
    The 2006–2010 numbers are the least comparable.
- Prices: `taa_prices.csv` (1980+, Yahoo adjusted = total-return closes),
  daily closes, trading days only (market-holiday weekday rows, all-NaN,
  are dropped via the SPY-notna filter — without it the first trading
  day of January 2006 reads as 2006-01-02 instead of 2006-01-03 and
  252-row windows span fewer than 252 true trading days).
  Datetime keys normalized to datetime64[ns].
- LABELED DEVIATION (D1): the article's prices EXCLUDE dividends; ours
  include them via adjusted closes. Measured gaps vs the article
  (2026-10-25): SPY +2.0pp CAGR ($7.80 vs $5.38). The arms hold stocks
  only ~20% of days, so their dividend lift is small (~+0.4pp/yr);
  Sharpe/MaxDD/win-rate comparisons are the meaningful replication
  check, not the $1→ level.

## Signals (semiannual — article cadence, labeled deviation from the
library's monthly convention)

Every six months, on the first trading day of January and July
(2006-01 → 2025-07; 40 tests):

1. Half-life selection. For each candidate, take the past 252 trading
   days of daily closes INCLUDING the signal date; log the closes; fit
   the least-squares straight line (time index 0..251); take the
   residual; fit an AR(1) with intercept to the residual
   (r_t = c + b·r_{t−1} over the 251 consecutive pairs); apply Kendall's
   small-sample correction b_c = (n·b + 1)/(n − 3) with n = 251;
   half-life = −ln(2)/ln(b_c) in trading days when 0 < b_c < 1,
   otherwise 999 (the cap). The OLS slope of the same line is the
   trend slope (log points per day, used only for ranking).
   - Short arm: the five SMALLEST half-lives; ties broken by ticker
     ascending (deterministic; the article specifies no tie-break).
   - Trending arm: composite rank = 0.5 × percentile-rank(half-life)
     + 0.5 × percentile-rank(slope), both ascending (high half-life and
     high slope rank high); keep the top five. Ties broken by
     composite desc, then half-life desc, slope desc, ticker asc.
     (The article's composite is the same 0–100 percentile blend per
     its §3.4.)
   - If fewer than five candidates qualify, the period takes what is
     available and the missing fifths stay in cash (never happened in
     2006–2025: 5 picks in all 40 tests for both arms).
   - Diagnostic signature (article): median short half-life 4–9 trading
     days in every test. Build: 5.4d median, range 3.9–7.7d. Median
     trending half-life 413d (many at the 999 cap).
2. Daily OU trade (Avellaneda & Lee 2010 settings, fixed in advance for
   every stock in every test; the article's optimizer card held a single
   setting, so nothing was fitted). For each of the five, every trading
   day in the window:
   - Take the past 60 trading days of log closes ENDING at today
     (inclusive). OLS-detrend over those 60 days; fit an AR(1) with
     intercept to the residual; Kendall-correct the coefficient
     (n = 59) — the SAME corrected coefficient is used for the
     stationary SD (D5: the article specifies Kendall only for the
     half-life measurement; this build applies the same OU-model
     estimator to the daily z, since the z is the same model fit on
     60 days).
   - Stationary SD sigma_stat = sigma_e / sqrt(1 − b_c²), where sigma_e
     is the sample std (ddof=1) of the AR(1) innovations. If b_c is
     outside [0, 1), fall back to the residual std (ddof=1). If
     sigma_stat is 0/NaN, z is NaN and no action is taken that day.
   - z = residual[-1] / sigma_stat, where residual[-1] is today's
     detrended log-price residual (the close's distance from the OU
     mean, which is the trend line).
   - State machine, long only, fills at that day's close:
     - OUT → buy when −3.5 < z < −1.25.
     - IN → sell when z > −0.5 (exit) or z < −3.5 (stop).
     - After a stop, no re-buy until z is back above −3.5 (enforced by
       the buy condition itself).
     - NaN z: hold the current state (no buy, no sell).
   - A raw-price (non-detrended) z variant — z = (log close − 60d mean
     of log closes)/sigma_stat — was tested and REJECTED: win rate
     0.6%, CAGR ~0%, MaxDD −45–51%. The detrended reading of the
     article's §3.6 is confirmed by the experiment.
3. Sizing (D7): five INDEPENDENT fifths. At each window start the money
   is split into five equal sleeves, one per stock; a sleeve is either
   fully in its stock or fully in cash, and its value drifts
   independently (no rebalancing between sleeves, no cash cap on a
   later buy — its fifth was waiting in cash). The portfolio return is
   the drifting-weight average of the sleeve returns. Cash earns 0%.
   No costs are charged (D9, as in the article's tests).
4. Kelly variants NOT built (D3): the article's half/full Kelly modes
   changed little (half $2.90 vs $2.78; at SPY's risk full Kelly was
   worse, 7.9% vs 9.1%) and need a prior-year trade simulation per
   stock per window. Equal-share is the article's main record; Kelly
   is documented here for a later build.

## Execution / accounting

- Period partition and joined equity, exactly as coded: forward test
  windows are HALF-OPEN `[s_k, s_{k+1})` for all but the last period,
  which is `[s_last, 2025-12-31]`; the code builds ONE joined equity
  over `daily_idx` (first signal date 2006-01-03 through 2025-12-31).
  Each six-month test starts in cash and the day between tests is
  carried with what the portfolio held at the previous close (D8):
  the return ON a selection date is earned by the PREVIOUS window's
  final positions, not by the new sleeve. A builder concatenating
  per-window sleeve returns would differ on all 39 transition days.
- Sleeve accounting, exactly as coded: for window k, sleeve growth
  G_j(t) = cumprod over days u in (s_k, t] of (1 + sr_{j,u}), where
  sr_{j,u} is the stock's return on day u if the sleeve was IN after
  the decision at u−1, else 0; G_j(s_k) = 1. The window's local equity
  factor is L_k(t) = (Σ_j G_j(t) + (5 − n_picks)) / 5, so a missing
  pick's fifth stays in cash (growth 1.0). E[s_k] = E[prev last] ×
  (1 + rp_k), where rp_k is the boundary return: the previous window's
  final sleeve weights (0.2·G_j(last)/L(last)) times the old stocks'
  returns from the last decision day to s_k — but ONLY for sleeves
  actually HELD in the stock at the last decision day; a sleeve in cash
  earns 0 on the boundary day, not the stock's return. (An earlier
  version credited cash sleeves with the stock's boundary return and
  produced a spurious +134% year in 2011; the fix is verified by the
  B/X check below.)
- B matrix: B_j[t] = 0.2·E[s_k]·G_j(t)/E[t] if the sleeve is IN after the
  decision at t, else 0; CASH = 1 − Σ_j B_j[t]. B rows are post-decision
  weights as fractions of the portfolio value at t.
- Verification: the runner-style equity from B and X,
  (B.shift(1) × rets).sum() cumprod, matches the sleeve equity EXACTLY
  (max abs diff 0.000000 over 2006–2025), so the runner recomputation
  is exact. Missing returns are treated as 0.
- No look-ahead, stated per component: half-life selection uses closes
  ≤ the signal date s; the daily z uses closes ≤ each trade date;
  the boundary return uses closes ≤ s_k. PIT membership; the
  selection window is the 252 trading days ending at s inclusive.
- Validation window locked to the article's 2006→2025-12-31 (labeled);
  the data panel extends to 2026-10-22 but is not used past the
  article end.

## Modes

| Mode | Rule |
|---|---|
| ou_shorthl | Five shortest half-life S&P 500 (PIT), equal fifths, A&L z thresholds (−1.25/−0.5/−3.5), 60d OU window |
| ou_trending | Same rule on five trending S&P 500 (PIT, long half-life + rising slope composite), control arm |

## Validation checklist (article vs build) — measured 2026-10-25

- [x] 40 semiannual periods, 2006-01-03 → 2025-12-31
- [x] Short half-life $2.51 / 4.72% CAGR / 0.52 Sharpe / −25.26% MaxDD
      vs article $2.78 / 5.2% / 0.55 / −33% (level within 0.5pp/yr;
      MaxDD shallower because our 2008 was milder, −7.7% vs −20.2%)
- [x] Short half-life trade stats replicate nearly exactly: win rate
      68.6% vs 67%; avg win +3.19% vs +3.2%; avg loss −4.68% vs −4.7%;
      median half-life 5.4d (range 3.9–7.7d) vs article 4–9d in every
      test; H2-2006 five includes AXP (article: half-life ~6d)
- [x] Short half-life at SPY's risk (×1.97 vs article 1.88): $5.10 /
      8.49% / −45.74% vs article $5.75 / 9.1% / −55%
- [ ] Trending $3.10 / 5.83% / 0.52 / −30.27% vs article $1.90 / 3.3% /
      0.29 / −41% — our trending arm runs HOTTER. Trade stats are
      close (win 66.8% vs 64%; avg win +4.63% vs +4.2%; avg loss −6.53%
      vs −6.3%) and the most-picked names overlap (NVDA 5, AAPL 4, AMD 3,
      HAS 3 vs article AMD 6, NVDA 6, AAPL 4, META 4), so the gap is
      most plausibly the survivor-tilted early pool (D2): the delisted
      trending names that crashed are missing from the repo panel, so
      our trending arm avoids the article's −41% drawdown.
- [ ] Paired windows: short beat trending 20/40 vs article 23/40 —
      the CONTRAST does not replicate on our data (our trending arm
      ends higher, $3.10 vs $2.51). The short arm itself replicates;
      the head-to-head claim is a wash here.
- [x] SPY same window (total-return) $7.80 / 10.82% / 0.63 / −55.19%
      vs article ex-div $5.38 / 8.8% / 0.53 / −56% (the level gap is
      the labeled dividend deviation D1, +2.0pp CAGR)
- [x] Trade frequency: 722 short / 675 trending vs article 913 / 844
      (3.6 vs ~4.6 trades/stock/6 months); avg exposure 20.6% / 19.6%
      vs article ~25% — the rule is ~20% less active on our data;
      avg win/loss still match, so the mechanics are right and the
      gap is in trigger frequency (selection/coverage), not in the
      exit logic
- [x] AXP H2-2006: 3 trades in our run vs article 6 (all gains) —
      same direction as the overall trade-frequency gap
- [x] B/X-implied equity matches sleeve equity exactly (max abs diff
      0.000000)
- [x] Raw-price (non-detrended) z variant tested and rejected
      (win rate 0.6%, CAGR ~0%) — confirms the detrended reading

Year-by-year, short half-life (ours % vs article %): 2006 +11.1 vs +4.9;
2007 −3.7 vs +18.8; 2008 −7.7 vs −20.2; 2009 +8.9 vs −1.2; 2010 +1.1 vs
+5.4; 2011 +5.2 vs +7.1; 2012 +6.0 vs +2.3; 2013 +6.2 vs +11.6;
2014 −2.8 vs +0.6; 2015 +6.7 vs +5.8; 2016 +7.1 vs +5.8; 2017 +8.4 vs
+10.9; 2018 +9.5 vs +8.7; 2019 +15.1 vs +7.2; 2020 −1.5 vs +11.3;
2021 +7.7 vs +5.6; 2022 +1.9 vs +7.0; 2023 +0.4 vs −2.3; 2024 +10.1 vs
+19.4; 2025 +7.3 vs +2.8. Same sign in 15 of 20 years; the biggest
misses are 2007, 2020, and 2024 — all years where the five picked
names dominate the result.

## Verdict

VALIDATED-WITH-DISCLOSED-GAPS (partial). The short arm's mechanics
replicate nearly exactly; the level is within 0.5pp/yr and the Sharpe
within 0.03. The short-vs-trending contrast and the at-equal-risk SPY
edge do not replicate on our survivor-tilted, total-return data.
Promotion recommendation: HOLD — unlevered it trails SPY by ~6pp/yr and
the equal-risk edge does not replicate; it is a selective
mean-reversion sleeve, not a return engine. The practitioner lane's
recommendation (Oct 25) agrees: HOLD unless the build beats the author's
numbers.
