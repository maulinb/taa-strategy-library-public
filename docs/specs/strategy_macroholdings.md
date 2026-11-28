# Implementation Spec — Macro-Aware Thinking Selector + Holdings-Based Reasoner ("Macro SATzilla")

**File:** `strategy_macroholdings.py` (class `MacroHoldingsThinker`)
**Source:** Original research (Maulin, 2026), "Macro-aware SATzilla".
**Replication status:** original research; in-file status is "verified
replication" (i.e. the code replicates the in-house spec). ⚠️
CRITICAL HISTORY: the Oct 10 2026 audit found and fixed TWO lookahead
bugs — (1) the Ridge selector was fit in-sample on all months
(including future months relative to each prediction date), and (2)
`holdings_think` banked a month's return selected at that same
month-end. Both fixed to proper walk-forward; the honest numbers
below are post-fix. The earlier 19.87%/1.54/−13.56% figures are
WITHDRAWN — do not quote.

## 1. Modes

| Mode | Selector | Tickes (MODE_PARAMS) | Roles (MODE_PARAMS) |
|---|---|---|---|
| `macro_think` | Ridge(macro features → next-month return), hold argmax prediction | `SPY, TLT, BIL, GLD, HYG, IEF, QQQ` | `equity=SPY, longbond=TLT, credit_risky=HYG, credit_safe=IEF, gold=GLD` (BIL, QQQ have no role entry) |
| `holdings_think` | holdings-overlap diversification reasoner | `SPY, TLT, BIL, GLD, QQQ, SH` | `equity=SPY, longbond=TLT, credit_risky=None, credit_safe=None, gold=GLD` |
| `holdings_think_ext` | holdings-overlap diversification reasoner | `SPY, TLT, GLD, QQQ, SH` (TBILL injected under the `BIL` column name for the pool) | `equity=SPY, longbond=TLT, credit_risky=None, credit_safe=None, gold=GLD` |

Both modes select monthly among the SAME fixed 3-strategy pool
(`STRATEGY_POOL`):
1. `strategy_adaptive` / `adapt_lookback` ("Adapt Lookback")
2. `strategy_adaptive` / `adapt_volregime` ("Adapt VolRegime")
3. `strategy_dmbear` / `dm_bear_dynamic` ("DM Bear")

Each pool strategy's monthly returns and monthly holdings (its `B`
matrix at month-end) are produced by calling its `run_daily_direct`
on the input panel. A pool strategy that raises is skipped with a
warning (not a hard failure).

⚠️ REVIEWER — the file's ASSUMPTIONS list says "A3: Overlap = cosine
similarity of holdings vectors", but the code computes overlap as
**sum of min weights** over the common tickers (`sum(min(h1[t],
h2[t]))`), not cosine similarity. The docstring and the code disagree;
one of them should be corrected.

## 2. Universe (exact tickers and roles)

Per-mode tickers and roles are exactly as in the `MODE_PARAMS` table
above. Ticker roles live in config and the logic reads them from
`self.roles` (never ticker literals) — e.g. the stress feature uses
`roles["equity"]`, bond momentum `roles["longbond"]`. For
`holdings_think`, `credit_risky`/`credit_safe` are `None`, so the
credit feature is hardcoded 0.0 for that mode. The strategy needs
`sklearn` (`Ridge`, `StandardScaler`) — no other strategy file
dependency besides the pool strategies and `trading_calendar`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner's panel (the
  strategy does NOT self-load; see §8). `run_daily_direct` keeps only
  its mode's tickers and drops all-NaN rows.
- **Macro features** (`_get_macro_features`, PRICE PROXIES — no FRED
  feed, per the corrected Oct 2026 docstring):
  - `stress`: 63-day SPY realized vol, annualized (×√252).
  - `bond_mom`: TLT 3-month total return (`loc[date]/iloc[idx-63] − 1`).
  - `credit`: HYG 3m − IEF 3m (0.0 for `holdings_think`).
  - `growth`: SPY 12-month total return (0.0 if `idx < 252`).
  - `fear`: GLD 3-month total return.
  Features are point-in-time: computed at month-end `date` from history
  through `date`. Calendar month-end labels that fall on weekends fall
  back to the last trading day ≤ date (fixed Oct 2026 — previously
  those months were silently skipped). Returns `None` if `idx < 63`.
- **Strategy returns/holdings:** pool `run_daily_direct(px)` →
  portfolio daily returns → `month_end(1 + rets, "prod") − 1` monthly
  returns; holdings = month-end "last" rows of the pool strategy's `B`
  matrix (positive weights > 0.01 kept).

## 4. Signal computation (per month-end t)

**macro_think (walk-forward SATzilla, fixed Oct 2026):**
1. Build the feature series at every month-end; for prediction at
   month-end t, the training set is months j = 0..t−1 with features at
   j and target = the strategy's return in month j+1.
2. Require ≥ `MIN_HIST = 24` training months; standardize features
   with a `StandardScaler` fit on history only.
3. Fit one `Ridge(alpha=1.0)` per pool strategy (skip a strategy if it
   has < 12 non-NaN targets), predict next-month return from the
   features at t, and hold the argmax strategy through month t+1,
   banking its realized return. (Before the fix, the model was fit
   in-sample on all months and banked month t's return — the withdrawn
   numbers.)

**holdings_think (fixed Oct 2026):**
1. At month-end t, read each pool strategy's month-end holdings
   (positive weights > 0.01); if the exact date is missing, use the
   closest prior date. If no holdings exist, hold the equal-weight
   pool average through t+1.
2. Overlap matrix: `overlap[l1,l2] = Σ min(h1[t], h2[t])` over common
   tickers.
3. Start with the best trailing-6-month Sharpe (through month-end t;
   pool order if < 6 months of history), then greedily add the next
   candidate whose max overlap with the selected set is < 0.5 (max 2
   strategies selected).
4. Equal-weight the selected strategies and bank their pooled return
   through month t+1. (Before the fix, the selection at month-end t
   banked month t's own return — lookahead.)

## 5. Portfolio construction

Both modes return monthly portfolio returns, which `_monthly_to_daily`
spreads geometrically over the month's own trading days
(`(1+mret)^(1/days) − 1` per day in `(prev month-end, month-end]`).
The result is a single-column `X_meta = 1 + daily_rets` ("META") with
`B_meta = 1.0` on every day — the portfolio return is baked into X
directly, so there is no separate weight matrix and no execution-shift
subtlety: month t+1's realized return is attributed to month t+1's
days (inherently T+1).

## 6. Rebalance schedule and execution timing

Monthly: one selection decision per month-end, held through the next
calendar month. No intra-month trading. (Daily Sharpe computed on the
day-split returns is ~4.6× inflated — the file reports monthly
Sharpe instead; see §9.)

## 7. Costs

No transaction-cost model in the code. Results are gross of costs;
monthly strategy-hopping has material turnover, so net figures would
be lower.

## 8. Warmup, validity, and start of track record

- **Warmup:** `macro_think` needs ≥ 24 months of history before its
  first prediction (features need 63 days, growth needs 252 days).
  `holdings_think` produces selections from month 1 (Sharpe ranking
  kicks in after 6 months).
- **Panel contract:** DEFAULT — the strategy does **not** override
  `Algo.prepare_panel`, so the runner trims to the common valid period
  (`dropna(how="any")`) before the base `run()` delegates to
  `run_daily_direct`. The pool strategies are re-run on that same
  trimmed panel. The macro-feature indices (`idx−63`, `idx−252`) are
  computed on the trimmed panel; nothing reaches into pre-trim
  history.

## 9. Reference results (for validation, not for fitting)

**Honest post-fix numbers** (Oct 10 2026, proper walk-forward,
`__main__` standalone runs over a 2010+ download window; Sharpe is
MONTHLY, not daily — daily was ~4.6× inflated by the geometric
day-split):

- `macro_think`: **9.91% CAGR / 0.89 Sharpe (monthly) / −28.74%
  MaxDD (2010+)**
- `holdings_think`: **8.31% CAGR / 0.97 Sharpe (monthly) / −20.43%
  MaxDD (2010+)**

⚠️ STALE / WITHDRAWN — do not quote: 19.87% CAGR / 1.54 Sharpe /
−13.56% MaxDD (in-sample Ridge lookahead, withdrawn Oct 10 2026).
The file's DRAWDOWN ANATOMY section is marked "needs review" — its
episode text describes a breadth/Zweig-timing strategy and is
copy-pasted from another file; the only firm drawdown figures are the
MaxDDs above.

## 10. Known deviations from the spec

The in-house spec is implemented as written ("no documented
deviations" in-file), modulo the Oct 10 2026 walk-forward fixes above
and the overlap-metric doc/code mismatch flagged in §1.

## 11. Pseudocode

```
INPUT: daily adjusted-close panel P (common-period trimmed), mode's tickers
pool = [adapt_lookback, adapt_volregime, dm_bear_dynamic] run on P
strat_rets[label]  = monthly (month_end prod) returns of each pool strategy
strat_holdings[label] = month-end "last" holdings rows of each pool strategy's B
features[t] = [63d SPY vol, TLT 3m, HYG 3m - IEF 3m, SPY 12m, GLD 3m] at month-end t (PT)
macro_think:
  for each month-end t (except the last):
    train on months j < t with features[j] -> return[j+1], |train| >= 24
    scaler = StandardScaler fit on train features only
    per strategy: Ridge(1.0).fit(train_X, train_y) (needs >= 12 valid targets)
    best = argmax predicted return with features[t]
    bank strat_rets[best] for month t+1
holdings_think:
  for each month-end t (except the last):
    h = pool holdings at t (positive > 0.01; closest prior date if missing)
    overlap[l1,l2] = sum of min weights over common tickers
    ranked = trailing-6m Sharpe order (pool order if < 6 months)
    selected = [ranked[0]] + first later candidate with max overlap < 0.5 vs selected (max 2)
    bank equal-weight pooled return of selected for month t+1
monthly -> daily: geometric split of each month's return onto its own trading days
X_meta = 1 + daily_rets (single column), B_meta = 1.0
```

## _ext modes (Nov 25, 2026 — low-drawdown batch D2)

Held BIL cash legs are replaced by the synthetic DTB3-accrued T-bill series
(`TBILL`, built from FRED DTB3 via `load_fred_with_fallback(force_local=True)`,
monthly rate DTB3%/12 spread geometrically across trading days, PIT-fixed;
same construction as `strategy_shu_jump.py`). Signals, thresholds and
allocations are identical to the originals; the only changes are the cash
leg (and, where noted, same-index fund swaps). Originals untouched.
All figures are total-return legs from the trial-2 FILE_FILTER grading run
(end 2026-11-23); overlap is the overlap-window (original's window) CAGR
difference vs the original's throttled runner figure.

| Mode | Window | CAGR / Sharpe / MaxDD-d | Overlap dCAGR | Notes |
|---|---|---|---|---|
| `holdings_think_ext` | 2006-06-21->2026-11-23 | 9.81% / 1.0455 / -14.50% | -0.83pp (-0.47pp post-warmup) | KNOWN DISCREPANCY: expected meta-selector divergence (2007 selection year added, DM Bear dropped 2009). |
