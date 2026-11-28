# Echo Momentum (US-PIT adaptation of Eom & Park 2024) — Builder-Grade Spec

Source: Cheoljun Eom & Jong Won Park, "Echo effect in cross-sectional
momentum: Evidence from the Korean stock markets", revised March 2024,
41 pp., preprint. Paper's own SSRN footer id 4559807
(https://ssrn.com/abstract=4559807); the upload filename's 4775531
appears nowhere in the PDF and is treated as a mislabel — see
docs/literature/eom_park_echo_effect_korean_momentum_2024/source.md.
LABELED US-PIT ADAPTATION, not a Korean replication: no Korean
single-stock panel exists in the repo, so the same 78-combination echo
diagnostic is tested on the repo's PIT S&P 500 panel. Do not present
US numbers as the paper's Korean result.

## Universe

- POINT-IN-TIME S&P 500 membership from `data/membership/sp500.csv`
  (date_added / date_removed). At each formation month-end t,
  candidates = members with date_added <= t and (date_removed is null
  or > t), intersected with the price panel.
- Prices: `data/sp500_ohlcv.parquet` Close (2015-01-02 -> 2026-10-09),
  via ensure_cache -> pull_ohlcv.py. Trading days only; datetime keys
  normalized to datetime64[ns].
- Factors (IMOM only): `data/french_ff5_daily.parquet` (Mkt-RF, SMB,
  HML, RF), via ensure_cache -> pull_french_factors_daily.py.
- No new cache is created by this build; no ensure_cache registry
  entry is added.
- Paper universe (for contrast): all KOSPI+KOSDAQ incl. delisted,
  Jul 2000–Jun 2022, avg 1,286 stocks, with financial/fiscal/volatility/
  micro-cap screens. None of those screens are applied here (no
  fundamentals series attached to the panel) — labeled deviation D1.

## Signals (month-end)

Notation: formation month-end t is the last trading day of month M;
the holding month is M+1. Lag k = k-th month back from the holding
month, so lag 1 = month M, lag 12 = month M-11. A window (lo,hi) =
lags lo..hi inclusive, written R(-hi,-lo). Hence R(-12,-2) = lags
2..12 = the 11 months ending the month before last (skips M).
First formation needs 12 months of history and a following holding
month; holdings run Feb 2016 -> Sep 2026 on this panel (128 months).
A trailing partial month is dropped (panel ends 2026-10-09 mid-month).
A formation month with fewer than 100 candidates is skipped (cash).

Per candidate at formation t, for the mode's window:

1. CMOM: compounded monthly return over the window months,
   prod(1+r)-1. Stocks missing any window month are dropped.
2. WMOM (windowed generalisation, D5): close at t / max daily close
   over the window months' trading days. (Paper: 52-week-high ratio.)
3. IMOM: FF3 residuals. Per formation t, OLS of daily excess returns
   on [1, Mkt-RF, SMB, HML] over the trailing 252 trading days ending
   at t (stocks with <80% residual coverage in the window are
   dropped); signal = prod(1+residual)-1 over the window months'
   trading days (missing days treated as 0 residual after the
   coverage gate). (Paper: residuals from daily returns over 12
   months, beta window unstated — D6.)
4. RMOM: mean cross-sectional rank percentile of monthly returns over
   the window months. (Paper averages DAILY-return ranks — D4.)

Sort candidates into deciles on the signal (pandas qcut, ties dropped
via duplicates="drop"; if fewer than 10 distinct bins, the month is
skipped for that mode).

## Modes

| Mode | Measure | Window | Note |
|---|---|---|---|
| echomom_cmom_trad | CMOM | R(-12,-2) | Traditional Jegadeesh-Titman |
| echomom_cmom_exp | CMOM | R(-12,-5) | Paper experimental window |
| echomom_cmom_distant | CMOM | R(-12,-7) | Novy-Marx distant |
| echomom_cmom_near | CMOM | R(-6,-2) | Novy-Marx near (echo control) |
| echomom_wmom_trad | WMOM | R(-12,-2) | Windowed high ratio |
| echomom_wmom_exp | WMOM | R(-7,-2) | Paper experimental window |
| echomom_imom_trad | IMOM | R(-12,-2) | FF3-residual momentum |
| echomom_imom_exp | IMOM | R(-6,-1) | Paper experimental window (includes R(-1)) |
| echomom_rmom_trad | RMOM | R(-12,-2) | Average rank |
| echomom_rmom_exp | RMOM | R(-12,-9) | Paper experimental window |

All modes: dollar-neutral long top decile / short bottom decile,
+0.5 / -0.5 (gross 1.0), equal weight within decile, monthly rebalance,
1-month holding. Book return in a month = 0.5 x (top-decile mean minus
bottom-decile mean) = half the reported H-L spread; Sharpe is invariant
to that scaling. The paper reports value-weighted as well; this build
is equal-weight only (no market-cap series — D3).

## Execution / accounting

- Weights follow Convention-A with buy-and-hold drift: B[t] is the
  post-decision weight at signal date t; within a month, weights drift
  by daily returns (no daily rebalancing); B.shift(1) x daily returns
  reproduces the book. Signal uses only closes <= t; PIT membership;
  no zero-filling through IPO warmup; no look-ahead (holding-month
  returns never enter the signal).
- Stocks missing a holding-month price contribute 0 after their last
  valid price in the daily book (no delisting return — D10). The
  diagnostic spread, by contrast, requires a valid holding-month
  return, matching the paper's complete-data selection.
- Gross of transaction costs (the paper estimates no cost model;
  only Novy-Marx–Velikov winner-characteristic discussion). Monthly
  decile turnover is high by construction; net figures would be lower,
  especially for the short leg.

## 78-combination diagnostic (the actual echo test)

`diagnostic_78()` in the strategy file computes, per measure, the
mean monthly H-L decile spread for every contiguous (start,end) pair
with start in 12..1 and end in 1..start (78 combos; Goyal–Wahal had 55
because they excluded R(-1)). Summary per measure: mean spread over
distant-start combos (start >= 10) vs near-start combos (start <= 6),
the gap in percentage points, share of combos with positive mean
spread, and share with t > 1.96. Echo verdict rule (paper's Fig. 4
logic, quantified): echo if the distant-start mean clearly exceeds
the near-start mean with significance concentrated at distant starts.
Full table: `data/echo_uspit_validation.csv`.

## Paper numbers to compare against (Korea, NOT a level target)

Table 1 traditional R(-12,-2) H-L monthly mean excess, EW/VW:
CMOM 0.90%/1.72%; WMOM 1.10%/1.10%; IMOM 1.78%/1.73%; RMOM 1.46%/1.72%.
Table 3 experimental: CMOM R(-12,-5) 1.22%/1.74%; WMOM R(-7,-2)
1.57%/1.33%; IMOM R(-6,-1) 2.08%/1.77%; RMOM R(-12,-9) 1.49%/1.64%.
Echo verdict in Korea: CMOM yes, RMOM weakly yes, WMOM no, IMOM no;
R(-2)-reversal hypothesis rejected for all measures; R(-12)
seasonality rejected. US-PIT results (in the strategy file's WHERE TO
FIND RESULTS) must be compared on the echo PATTERN per measure, not
on return levels — different universe (500 large caps vs 1,286 incl.
small/micro), period (2016–2026 vs 2000–2022), and price-only data.

## Maintenance

Modifying logic/thresholds/universe/rebalance/data MUST update the
matching sections in the strategy file docstring and this spec; stale
docs are worse than no docs. If in doubt, mark a section "needs
review" rather than leaving it wrong.
