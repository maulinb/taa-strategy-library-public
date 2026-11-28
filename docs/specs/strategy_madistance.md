# Implementation Spec — Moving-Average Distance (21d/200d cross-sectional sort)

**File:** `strategy_madistance.py` (class `MaDistanceAlgo`)
**Source:** Aligrithm (practitioner, 2026), "10.20 Moving Average
Distance: The Technical Indicator That Passed the Cross-Section"
(https://aligrithm.com/...) — reporting Avramov, Kaplanski &
Subrahmanyam: the 21-day / 200-day MA ratio over 13,828 US firms
(July 1977 – Dec 2018). Value-weighted hedge portfolio: **9.05%
annual ALPHA vs the five Fama-French factors + momentum + a crisis
dummy (t = 3.02)**; the entire alpha sits on the LONG leg (short-leg
alpha −0.05%/yr, t = −0.02); $1 in the top decile (Jul 1977) →
$959.69 vs $92.47 for the CRSP value-weighted market.
**Replication status:** LABELED RECONSTRUCTION. The article pins down
the signal (21d/200d ratio) and the top-decile long leg, but not
rebalance frequency, weighting, or universe filters — we assume
monthly rebalance, equal-weighting, and an S&P 500 PIT universe (all
flagged as ours below).

## 1. Modes

| Mode | `top_frac` | Construction |
|---|---|---|
| `madist_topdecile` | 0.10 | long the top decile by 21d/200d MA ratio, equal-weight (paper's long leg) |
| `madist_topquintile` | 0.20 | ROBUSTNESS: long the top quintile — less concentrated, lower turnover; no separate paper claim |

Both are **long-only**. Registry entries carry
`{"tickers": {"cash": None}, "label", "citation", "top_frac"}` — the
`cash` role is `None`: there is no cash leg; uninvested weight sits in
0 (months with no picks are NaN rows and ffill carries the prior
portfolio forward, so the book stays fully in stocks).

## 2. Universe (exact tickers and roles)

- **Stock panel:** `data/sp500_prices.parquet` — daily closes from
  1995+, loaded internally (`ensure_cache`); columns dotted-tickers
  normalized to dashes.
- **Eligibility:** point-in-time S&P 500 membership via
  `data.investable_universe.members_on("sp500", m.date())` at each
  month-end.
- **Roles:** per-mode tickers dict is `{"cash": None}` only; the
  traded names are the selected S&P 500 members (equal-weighted).
  `required_tickers()` returns `["SPY"]` — a benign ticker so the
  runner's non-empty panel gate passes; the runner's frame itself is
  unused.

**Coverage caveat (in-file, direction ambiguous, likely upward for a
winners-tilted sort):** the panel holds ~503 tickers (survivors +
current members); delisted historical constituents without price
history cannot be picked, so missing bankruptcies = dodged losers,
which flatters the long-leg sort.

## 3. Data inputs and point-in-time timing

- **Signal:** per stock, MA-distance = 21-day MA / 200-day MA of the
  close (`rolling(21, min_periods=21).mean() /
  rolling(200, min_periods=200).mean()`), computed from closes through
  t (no lookahead). 1.0 = short trend exactly on the long trend; >1 =
  extended above the long-run average (persistent uptrend); <1 = in a
  drawdown vs own history.
- **Signal calendar:** month-ends = last tradable days of each month
  (`trading_calendar.last_trading_days`).
- **Sort (per month-end m):** drop NaN ratios; restrict to PIT S&P 500
  members that day; sort descending by ratio; picks = top
  `max(1, round(top_frac × N))` names, **equal-weight 1/len(picks)**;
  the full ticker row is written (picks weighted, others 0.0 — a
  partial row would let ffill stack the prior portfolio underneath).
  Months with no eligible candidates are left as NaN rows and ffill
  carries the last portfolio forward.
- **Signal → execution:** monthly weights at month-end m are
  forward-filled onto daily rows; the runner's `(B.shift(1) × (X −
  1))` makes them effective from the next trading day (Convention A).
- **Warmup:** the 200-day MA is computed on the FULL internal panel —
  the first signal is the first month-end on/after the first date with
  a valid 200-day MA (`compute_valid_start_date`); the daily track
  record starts there (`prices_daily.loc[start:]`, intersected with
  the runner panel's first month).

## 4. Position sizing and rebalancing

- **Sizing:** equal-weight among the picked names; fully invested
  (each signal month row sums to 1.0 by construction).
- **Rebalance:** monthly, full re-sort every month-end. Between
  signals, weights are held constant (forward-filled daily); no
  intra-month trading.

## 5. Costs

No transaction-cost model in the code. Results are gross of costs —
monthly turnover across ~50 names (decile) / ~100 names (quintile) is
material; net figures would be lower.

## 6. Panel contract

The runner calls the default `prepare_panel` (common-period trim) on
its sub-panel, **but this strategy ignores the runner panel entirely**:
`run(S)` calls `self.run_daily_direct(px)` where `px` is the
internally loaded `sp500_prices.parquet` (full, UNTRIMMED).
Behaviorally this is **SELF_LOADING** (indicators computed on full
history, track record trimmed internally at `compute_valid_start_date`),
though the class does NOT set the `SELF_LOADING` flag — ⚠️ REVIEWER:
confirm whether to add the flag so the runner's self-loading exemption
is triggered rather than relying on the panel being ignored.

Note: `_compute_monthly_weights` does NOT trim pre-history from its
own monthly frame — pre-warmup month-end rows remain NaN and are
excluded via `start` in `run_daily_direct` (deliberate: a 0.0 row
would wrongly zero the book; NaN rows ffill the prior portfolio).

## 7. Reference results (for validation, not for fitting)

**No measured CAGR/Sharpe in-file** — run `python3
strategy_madistance.py` for the per-mode printout (Convention A via
`B.shift(1)` there). Observed drawdown anatomy for `madist_topdecile`
(1995-10-31 → 2026-10-09):

- 2007-12-26 → 2009-03-09: **−55.00%**, recovered 2012-09-13. GFC +
  2009 momentum crash — top decile held pre-crisis winners into the
  crash, then missed the March-2009 rotation into prior losers (the
  slow 200-day denominator kept 2008 leaders ranked top deep into
  the rebound).
- 2020-02-19 → 2020-03-23: **−35.97%**, recovered 2020-08-04. COVID
  crash — cross-sectional dispersion collapsed; the sort had no
  defensive information.
- 2000-12-28 → 2002-07-23: **−35.95%**, recovered 2003-10-09. Dot-com
  unwind — maximum extension = maximum vulnerability when the trend
  breaks.

Source's claimed figures (for directional validation only — our
window cannot reproduce 1977–2018): 9.05% annual alpha (t=3.02),
long-leg-only; $959.69 vs $92.47 terminal wealth. Our deviations: (a)
S&P 500 PIT universe vs CRSP all-firm; (b) equal-weight vs
value-weighted hedge leg; (c) long-only (justified by the article's
finding that the short leg pays nothing); (d) monthly rebalance
assumed; (e) no factor regression.

## 8. Known deviations from the source

As in §7(a)–(e), plus: the article sorts on monthly returns but does
not state a rebalance cadence — monthly is our assumption. The
`madist_topquintile` mode is purely our robustness check.

## 9. Pseudocode

```
INPUT: internal sp500_prices.parquet (full, untrimmed), 1995+ daily closes
ma_fast = rolling_mean(close, 21); ma_slow = rolling_mean(close, 200)
ratio = ma_fast / ma_slow            # through t, no lookahead
M = last tradable day of each calendar month
for each month-end m in M:
    r = ratio.loc[m].dropna()
    cand = [c for c in r.index if c in members_on("sp500", m.date())]  # PIT
    if none: leave NaN row (ffill carries prior portfolio)
    s = r[cand].sort_values(descending)
    n = max(1, round(top_frac * len(s))); picks = top n
    B[m, picks] = 1/n; B[m, others] = 0.0
start = first month-end with a valid 200-day MA (intersected with runner panel's first month)
B_d = monthly B ffilled to daily from start; X_d = daily gross returns
# Runner applies B.shift(1) for next-day execution.
```
