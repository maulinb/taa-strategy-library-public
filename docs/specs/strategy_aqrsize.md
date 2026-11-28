# Implementation Spec — AQR Size + Quality (Asness et al. 2018)

**File:** `strategy_aqrsize.py` (class `AQRSize`)
**Source:** Asness, C., Frazzini, A., Israel, R., Moskowitz, T. & Pedersen, L.,
"Size Matters, If You Control Your Junk", *Journal of Financial Economics*, 2018.
**Replication status:** rule-replicated (the paper's headline is a premium-existence
claim — size works once junk is controlled — not a single backtest figure; no
published CAGR/Sharpe to match).
**Spec scope:** all 3 modes in `AQRSIZE_MODE_REGISTRY` (= `MODE_REGISTRY`).

## 1. Modes

| Mode | `long_short` | Construction |
|---|---|---|
| `aqrsize_ls` | `True` | Long small-cap quality / short large-cap, dollar-neutral |
| `aqrsize_longonly` | `False` | Long-only small-cap quality, fully invested |
| `aqrsize_reframed` | `"gated"` | Regime-gated short: long-only in bull regimes, LS in defensive regimes |

All three modes share the same static long-leg targets (50% IJR + 50% QUAL).
They differ only in the short leg: `aqrsize_ls` always shorts SPY; `aqrsize_longonly`
never does; `aqrsize_reframed` shorts SPY only when the regime gate (§7) says
defensive. The long leg is byte-identical across modes in every month.

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (`_TICKERS`, read from each mode's config):

| Role | Ticker | Meaning |
|---|---|---|
| `small` | `IJR` | S&P SmallCap 600 — the small-cap leg |
| `quality` | `QUAL` | MSCI USA Quality — the quality-control leg |
| `large` | `SPY` | Large-cap short leg (embeds the "junk" the paper shorts against) |

Full traded universe = these 3 tickers. DATA_SOURCES: yahoo `[IJR, QUAL, SPY]`.
If any of the 3 is missing from the input panel, month-ends are computed only
over all-valid rows (§8) — there is no explicit missing-ticker raise; the
all-valid gate (`px.notna().all(axis=1)`) silently restricts the signal calendar.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner panel (`prices_daily`).
- **Signal calendar:** last valid trading day of each calendar month, computed
  as `px[valid].groupby(px[valid].index.to_period("M")).tail(1).index` where
  `valid = px.notna().all(axis=1)` — i.e. only months whose month-end has all
  three tickers valid. If the panel's final month is incomplete (its last
  trading day is not the calendar month-end), that trailing month is dropped.
- **No lookahead beyond the signal date:** weights are static targets; the only
  history-dependent input is the reframed mode's 200-day MA gate (§7), computed
  causally.

## 4. Signal computation (per signal date T = month-end)

**Static targets** (`_target_weights(short_on)`):

- Long leg (all modes, all months): `w[IJR] = 0.5`, `w[QUAL] = 0.5`.
- Short leg: `w[SPY] = −1.0` iff `do_short`, else `0.0`, where
  `do_short = (long_short is True) or (gated and short_on)`.

So the three modes' monthly target vectors are:

| Mode | IJR | QUAL | SPY | Net | Gross |
|---|---|---|---|---|---|
| `aqrsize_ls` | 0.5 | 0.5 | −1.0 | 0.0 | 2.0 |
| `aqrsize_longonly` | 0.5 | 0.5 | 0.0 | 1.0 | 1.0 |
| `aqrsize_reframed`, gate defensive | 0.5 | 0.5 | −1.0 | 0.0 | 2.0 |
| `aqrsize_reframed`, gate bull | 0.5 | 0.5 | 0.0 | 1.0 | 1.0 |

**Net-weight invariant** (hard error, not silent renormalize): every emitted
month must satisfy `sum(w) ≈ target` within `atol=1e-10`, where target is
`0.0` (ls), `1.0` (longonly), or `{0.0, 1.0}` (reframed, depending on the gate).

## 5. Portfolio construction (per signal date T)

The monthly target vector above IS the portfolio — no ranking, no sizing beyond
the static 50/50/±100 split. Dollar-neutrality of the LS mode (net 0.0, gross 2.0)
holds on every emitted month by construction.

## 6. Tie-breaking and comparison-edge summary (normative)

No ranking is performed, so there are no ties. The only comparison is the
reframed gate (§7): strictly `spy_close < ma200`; equality keeps the short OFF
(long-only).

## 7. Gates/filters (reframed mode only)

Defensive-regime gate on SPY, evaluated per month-end T:

1. `spy = prices_daily["SPY"].dropna().sort_index()`, filtered to weekdays
   (`index.weekday < 5`) — the comment notes the price panel carries
   weekend/holiday NaN rows, so the 200-observation window is 200 trading days.
2. `ma200 = spy.rolling(200, min_periods=200).mean()` (causal, PIT).
3. `gate[T] = (spy[T] < ma200[T])` if T is in the MA index and the MA is
   non-NaN, **else `True`** — i.e. when the 200-day MA is unavailable the gate
   defaults to defensive (short ON). In practice the MA is available for every
   emitted month (SPY history starts 1993; QUAL binds the window at 2013-07).

Effect: in defensive months the book is the LS book (net 0, gross 2×); in bull
months it is the long-only book (net 1×). The long leg is unchanged in both.

## 8. Warmup, validity, and start of track record

- **Warmup:** none beyond data availability — the targets are static. The
  reframed gate's 200-day MA is fully warmed for every emitted month (SPY
  history predates QUAL's 2013-07 inception by 20 years).
- **Validity:** a month-end is emitted only if all three tickers are valid on
  that day (`px[valid]` gate). QUAL (incepted 2013-07) is the binding ticker.
- **Track record start:** the first emitted month-end is 2013-07-31; positions
  take effect the next day, so the track record starts **2013-08-01**.
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner trims the panel to
  the common valid period (`Algo.prepare_panel` default). No pre-trim harm:
  the signal path uses no rolling indicator except the reframed gate's 200-day
  MA on SPY, and SPY is valid far before the binding ticker (QUAL) starts, so
  the pre-trim destroys nothing the strategy consumes. The strategy additionally
  self-restricts its signal calendar to all-valid month-ends. No code follow-up
  needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Every emitted month-end carries the full
  static target (the book is "rebalanced" to the same weights each month).
- **Signal → execution:** Convention A. `run_daily_direct` builds
  `start_date = first_month_end + 1 day`, forward-fills the monthly weights onto
  the daily index (`reindex(combined).ffill().reindex(px.index)`), and returns
  `B_d[t]` = weights decided at close t; the runner's `B.shift(1)` applies the
  one-day execution lag. Daily gross returns `X_d = pct_change().add(1).fillna(1)`.

## 10. Worked example

At month-end T = 2024-01-31 (all three tickers valid):

- `aqrsize_ls`: IJR 0.50, QUAL 0.50, SPY −1.00 (net 0.0, gross 2.0).
- `aqrsize_longonly`: IJR 0.50, QUAL 0.50, SPY 0.00 (net 1.0).
- `aqrsize_reframed`: if SPY's 2024-01-31 close < its 200-day MA → the LS
  vector; otherwise the long-only vector.

These weights are held (forward-filled) every trading day until the next
month-end signal.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by File):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `aqrsize_ls` | 2013-08-01 → 2026-10-16 | −1.78% | −0.30 | −26.94% |
| `aqrsize_longonly` | 2013-08-01 → 2026-10-16 | 11.82% | 0.66 | −38.19% |
| `aqrsize_reframed` | 2013-08-01 → 2026-10-16 | 6.27% | 0.47 | −26.68% |

The LS mode's negative full-window result is the honest 2013–2026 outcome
(nine-year mega-cap concentration bleed on the short leg) — a documented
contrary result for this window, not a replication failure of the paper's
long-horizon claim.

## 12. Known deviations from the paper

1. **ETF proxies:** the paper double-sorts individual stocks on size and its QMJ
   quality composite; we proxy with IJR (small), QUAL (quality control), SPY
   (large-cap short leg). No within-cap quality double-sort is possible with
   these ETFs.
2. **Static weights:** the paper rebalances monthly on fresh sorts; the ETF tilt
   is the through-time average of that idea.
3. **Window:** QUAL's 2013-07 inception binds the track record to 2013-08 →.
4. **`aqrsize_reframed`** is our Oct 2026 addition (approach B, regime-gated
   short), not in the paper.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for {IJR, QUAL, SPY}
valid = rows where all 3 tickers are non-NaN
M = last valid trading day of each calendar month in P[valid]
drop M[-1] if it is not the calendar month-end (incomplete trailing month)
if mode == aqrsize_reframed:
    spy = P[SPY].dropna(), weekdays only
    ma200 = spy.rolling(200, min_periods=200).mean()     # causal
    gate[T] = (spy[T] < ma200[T]) if MA available else True
for each signal date T in M:
    w = {IJR: 0.5, QUAL: 0.5, SPY: 0.0}
    do_short = (mode == aqrsize_ls) or (mode == aqrsize_reframed and gate[T])
    if do_short: w[SPY] = -1.0
    assert sum(w) in {0.0 or 1.0 per mode} (tol 1e-10)
    emit w
# Daily:
start = M[0] + 1 day
B_d = monthly weights forward-filled onto daily index from start
X_d[t] = P[t]/P[t-1] (gross returns, first row 1.0)
runner applies B.shift(1): signal at close t earns from t+1
```
