# HQM (High Quality Momentum) — Builder-Grade Spec

**File:** `strategy_hqm.py` (class `HQMMomentum`)
Source: luram94/momentum_trader (GitHub, 2026-01-18, MIT). Qullamaggie-inspired
multi-timeframe percentile momentum for single stocks. Labeled reconstruction:
the source publishes complete scan/backtest rules but no headline performance,
so there is no replication target — validation is internal (ours vs SPY).

## Panel contract

PIT_MANAGED_UNIVERSE. The strategy ignores the runner's panel and loads
its own data: `data/taa_prices.csv` via `ensure_cache` plus
`data/membership/sp500.csv`, and `data/fred_cache.csv` (DTB3) for the
synthetic TBILL cash leg (Nov 20, 2026 — see below). No panel trimming
is applied by the runner (the PIT-managed exemption), because the
strategy manages its own universe and warmup. DATA_SOURCES declares
all three files.

## Universe

- Author: FinViz scan of NYSE+NASDAQ, mid-cap+ (>$2B).
- This build (labeled deviation): POINT-IN-TIME S&P 500 membership from
  `data/membership/sp500.csv` (date_added / date_removed). At each month-end
  signal date t, candidates = members with date_added <= t and
  (date_removed is null or > t), intersected with the price panel.
- Prices: `taa_prices.csv` (1980+) ONLY — no `sp500_ohlcv.parquet` fill
  is applied (that cache is a (field, ticker) MultiIndex panel and is
  not used here). Daily closes, trading days only. Datetime keys
  normalized to datetime64[ns].
- Candidate validity (exactly as coded, NOT a full-history rule): a
  candidate needs valid closes only at the five price points the
  returns need — t and t−21, t−63, t−126, t−252 trading days. Each lag
  point is taken as the last valid close at or before the lag date,
  looking back at most 5 trading days (this handles all-NaN
  market-holiday rows, e.g. 2026-07-03, without look-ahead, since all
  data used is <= the lag date). Scattered single-day NaN gaps
  elsewhere in the window do NOT disqualify a stock. Candidates also
  need a signal-date index position >= 253 (`_hqm_picks` returns []
  if `loc < 253`); the binding first-signal threshold is the run
  filter below (`px.index[257]`), which dominates it for real signals.
- Panel loading, exactly as coded: `taa_prices.csv` via `ensure_cache`,
  index deduplicated (keep first), sorted, timezones stripped,
  normalized to datetime64[ns], filtered to weekdays (`dayofweek < 5`);
  membership read DIRECTLY from `data/membership/sp500.csv` (not via
  `ensure_cache`); duplicate membership spells collapse via
  `ticker.unique()` (membership-file order preserved into ranking).

## Signals (month-end)

Signal dates are CALENDAR month-end dates that are themselves trading
days in the panel — NOT the last trading day of each month. The code
takes `resample("ME").last().index` (calendar month-end timestamps)
and keeps only those present in the panel index, so a month whose
month-end falls on a weekend or holiday gets NO signal and NO
rebalance that month; weights just drift an extra month.
On top of that, a staleness guard: a signal date is kept only if that
day's valid-column count — over ALL panel columns, not just members —
is at least half of the trailing-252-panel-row maximum valid-column
count (rolling window INCLUDING the signal date, `min_periods=1`;
this drops partial-pull rows without penalizing early years when the
panel itself was sparser). The first signal is the first such month-end at or
after `px.index[257]` (the 258th panel row — i.e. 252 + 5 trading days
of panel history, stated as an explicit index so no builder has to
guess between 256 and 257); measured equity starts 1981-03-31 (the
valid-count guard drops earlier month-ends).
For each candidate at signal date t:

1. Compute trailing returns from daily closes:
   - r1m = P(t)/P(t-21d) - 1
   - r3m = P(t)/P(t-63d) - 1
   - r6m = P(t)/P(t-126d) - 1
   - r1y = P(t)/P(t-252d) - 1
2. DROP any candidate missing ANY of the four horizon returns FIRST
   (the code builds the return DataFrame and calls `dropna()` BEFORE
   ranking), then percentile-rank (0-100) each horizon
   cross-sectionally over the surviving intersection only (pandas
   rank(pct=True)*100, average ties). Ranking per-horizon over all
   candidates (skipping NaNs per horizon) gives different percentile
   denominators, different gate outcomes, and different top-8 picks.
3. Quality gate: DROP any stock below the 25th percentile on ANY horizon.
4. HQM Score = mean of the four percentiles.
5. Select the top 8 by HQM Score (pandas default descending sort over
   membership-file-order candidates — the code states NO tie-break, so
   exact cutoff ties, most plausible in sparse early years, are not
   reproducible from this spec beyond the sort call).
   Weight rule, exactly as coded (NOT "1/8 each" in general): each
   selected stock gets `expo / n` where `n = len(sel)` and `expo` is
   the regime exposure (1.0 for base). So 1–7 picks are still FULLY
   exposed (e.g. 1 pick gets 100% of exposure), not under-invested.
   Empty picks (`n = 0`): the whole book sits in CASH = 1.0 (the
   uninvested remainder, `1.0 − sum(stock weights)`, is recorded as
   an explicit CASH weight on EVERY row — Nov 20, 2026; before, the
   CASH assignment was `max(0, 1.0 − expo)`, so empty base months and
   empty regime-Uptrend months were all-zero rows earning 0% and
   under-charging cash-round-trip slippage by half). The CASH weight
   earns the synthetic TBILL return (see Regime overlay). Rows sum
   to 1.0 from the first signal. Slippage turnover on the
   next/empty transition is charged on the full notional (a builder
   who leaves empty months all-zero charges half).
Deliberately excluded (repo scanner UI defaults, not backtest rules):
RSI(14)<70, SMA10-distance<=15%, ATR%<10, max-3-per-sector, min avg volume
500k, FinViz mid-cap filter. Documented in-file as labeled deviations.

## Regime overlay (hqm_regime only)

QQQ comes from the SAME `taa_prices.csv` panel (`px["QQQ"]`), not a
separately fetched series. At each signal date, simple moving averages
over the last 10/20/50/200 PANEL ROWS including the signal date (pandas
`.mean()` skips NaNs — i.e. NOT the last N valid closes):
- Uptrend: close > ALL four SMAs -> 100% equity exposure.
- Downtrend: close < ALL four SMAs -> 0% (all cash).
- Else (Caution): 50% equity, 50% cash.
Labeled interpretation: the repo publishes only the banner concept, not the
exact mapping. Cash leg (Nov 20, 2026, library cash principle): the
repo's README and backtest description say NOTHING about what
uninvested cash earns, so cash earns the 3-month Treasury rate via a
synthetic TBILL series from FRED DTB3 (same PIT-fixed construction as
strategy_ivy.py / strategy_kalmantrend.py: monthly DTB3/12 spread
geometrically across the month's trading days at the prior month-end
rate; BIL the fund starts 2007-05-30 and would truncate the 1981
start). The CASH column in B carries the weight and X["CASH"] carries
the TBILL relatives, so the runner's B.shift(1)*(X-1) credits cash
days identically. Edge cases, exactly
as coded:
- The code's `loc < 200` early-window branch tests the signal date's
  POSITION in the full panel (from ~1980), not a count of valid QQQ
  closes, and it can never fire for a real signal (the first signal is
  at panel index >= 257) — it is dead code, not a rule a builder
  should implement as an early-window behavior.
- The regime step is skipped (exposure stays 1.0) ONLY if the QQQ
  column is entirely absent from the panel. If the column exists but
  has no valid closes yet (QQQ pre-~1999 inception, NaN signal-date
  close), the code does NOT skip: the NaN close compares False to all
  SMAs, so exposure is Caution 0.5, not 1.0. The same NaN-skipping-mean
  rule applies whenever QQQ has NaNs inside a 10/20/50/200 panel-row
  window.
- The README also mentions SPY as a "secondary check" on the regime
  banner; no rule for it is specified, so no SPY check is implemented
  (labeled omission).

## Execution / accounting

- Weights follow Convention-A: the daily post-decision weight series B[t] set
  at signal date t earns the return from t to t+1; portfolio return =
  (B.shift(1) * rets).sum(axis=1), with the first day's return = 0
  (`B.shift(1)` NaN filled). B covers `daily_idx`, which starts at the
  first signal date — there are no B rows before the first signal.
  On a signal date the row is the new weights (selected stocks
  `expo/n` each, CASH = `1.0 − sum(stock weights)`, i.e. `1.0 − expo`
  with picks, 1.0 without); between signals rows drift with their sum
  preserved (except the wipeout reset). Rows sum to 1.0 from the first
  signal (Nov 20, 2026 — before, base rows were all-zero until the
  first non-empty pick and empty regime months summed to 0/0.5/1.0 by
  exposure; the CASH column then earned 0%). The CASH weight earns the
  synthetic TBILL return in both the standalone path (`rets_full`) and
  the runner path (`X["CASH"]`), so the two agree.
  Buy-and-hold drift between month-ends:
  each day the carried weights are drifted by that day's returns
  (weight * (1 + return) / (1 + portfolio return)) before any signal-day
  rebalance, with a denominator guard: if `1 + portfolio return <=
  1e-12`, weights reset to 0. `B` includes a `CASH` column and `X`
  carries it too, with the synthetic TBILL relatives (Nov 20, 2026 —
  before, `X` had no CASH column and the runner synthesized CASH=1.0);
  `HQMMomentumResults.equity_cash` is never populated.
- Slippage, exact formula: `turnover = (new_w − cur_drifted).abs().sum()
  / 2.0` where the sum is over ALL B columns INCLUDING CASH, cost =
  `0.001 × turnover`, deducted from the signal date's
  portfolio return (which itself is computed from the pre-signal
  weights via B.shift(1)). The `/2` matters: in sum-changing
  transitions (regime flips, empty picks) `sum|diff|/2` equals neither
  buys nor sells, so a builder using an economic one-way definition
  charges different slippage. (Repo backtest default: 0.1% slippage,
  0 commission.) NOTE for runner accounting: the runner recomputes
  returns from B/X only and does NOT re-apply this slippage, so runner
  equity runs higher than standalone equity by the cumulative cost
  drag — a disclosed convention difference, not a bug.
- No look-ahead at the PRICE level: pct_change(fill_method=None);
  signals use only closes <= t; PIT membership; no zero-filling
  through IPO warmup. At the RETURN level, however, accounting fills
  zeros: drift uses `rets.loc[t].fillna(0.0)`, portfolio-return sums
  skip NaNs (effectively 0) with a final fillna(0), and `X = 1.0 +
  rets.fillna(0.0)`. A builder propagating NaNs literally would
  diverge whenever a held stock has a missing price — the spec's
  "no zero-filling" is a price-level rule, not a return-accounting
  rule.

## Modes

| Mode | Top-N | Regime filter |
|------|-------|---------------|
| hqm_base | 8 | no |
| hqm_regime | 8 | yes (QQQ SMA ladder 100/50/0) |

## Validation

No published target exists (source ships no headline numbers). Structural
checks: per-mode CAGR/Sharpe/MaxDD vs SPY buy-hold over the same window,
signal cadence sanity (~1/month — last-trading-day rule since the
2026-11-14 fix; before, ~0.7/month because calendar-month-end-only
dates skipped weekend/holiday month-ends), picks recorded in `res.picks`
(one entry per signal month, including empty pre-2000 months),
row-sum of B == 1.0 on every row from the first signal (Nov 20, 2026 —
before, 1.0 on invested months and empty Downtrend months; 0.0 on empty
base months, 0.5 on empty regime-Caution months, 0.0 on empty
regime-Uptrend months).
Cash-leg change (Nov 20, 2026): CASH earns the synthetic TBILL return
and the uninvested remainder is recorded as an explicit weight. Runner
trial Nov 20, 2026 (Nov-20 panel, 0 omitted): hqm_base 11.97% / 0.55 /
-61.25% (1981-01-30 -> 2026-11-20), hqm_regime 8.85% / 0.59 / -46.05%
(same window); BEFORE on the same panel: base 14.36% / 0.54 / -61.25%
(1996-01-31 -> 2026-11-20), regime 5.70% / 0.38 / -46.05%. The base
window start moved 1996 -> 1981 because cash is now a recorded
position, so the runner no longer trims the 1981-1996 mostly-cash
stretch (it now compounds at T-bill rates instead of being dropped).
Measured (standalone convention, mean/std Sharpe): full window
1981-01-30 -> 2026-11-20: hqm_base 11.30% / 0.59 / -61.87%,
hqm_regime 8.31% / 0.59 / -46.08%. The docstring's honest evaluation
window is 2000+ (hqm_base 11.56% / 0.53 / -61.87%, hqm_regime 7.87% /
0.48 / -46.08%; the Nov-10-panel 2000+ SPY comparison was 8.39% / 0.51 /
-53.54% and is NOT re-measured on the Nov-20 panel here — full-window
SPY on the Nov-20 panel is 7.56% / 0.54 / -53.54%): the 1981-1999 period is
mostly cash because its signal months are empty (few/no candidates
clearing the return/gate history in that era — the relative
valid-count guard itself does not penalize sparse early years), so
the full-window CAGR blends ~19 cash years compounding at T-bill
rates with the momentum record, while MaxDD is unchanged. Quote the 2000+ window as the honest evaluation, with the
full window disclosed alongside. Cash shares (standalone): mean CASH
weight 32.6% base (3,890 full-cash days, mostly pre-1996) and 58.0%
regime; synthetic TBILL averaged 3.90%/yr over 1981-2026. 2000+ slice
definition (VERIFIED 2026-10-24 for the two modes; re-verified
2026-11-14 after the signal-date fix): calendar window starting
2000-01-01 (first trading day 2000-01-03), equity renormalized
to 1.0 at the slice start, CAGR by `(last−first).days/365.25` as in the
code's `__main__._stats()` — this reproduces both modes' 2000+ figures
exactly. PROVENANCE GAP CLOSED 2026-11-14: the SPY 2000+ comparison
figure is now 8.39% / 0.51 / −53.54%, re-derived from `X["SPY"]`
cumprod — the previously recorded 6.87% / 0.45 could NOT be re-derived
2026-10-24 (panel SPY closes under the same slice rule give 8.32% /
0.51 / −55.19%, and the code's old `__main__` SPY construction —
pct_change of the already-gross `X["SPY"]` series — gave 0.04% / 0.14
/ −22.23% and printed SPY only over the full window, not 2000+).
The `__main__` SPY construction is fixed (now `X["SPY"].cumprod()`),
and the SPY figure is now a verified benchmark claim.
