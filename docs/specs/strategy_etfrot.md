# strategy_etfrot — Monthly ETF Rotation Strategy (QuantifiedStrategies, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_etfrot.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_etfrot.py`.

## 1. Source

- **Site / author:** QuantifiedStrategies.com, "Monthly ETF Rotation
  Strategy", published 2026-03-02.
  URL: https://quantifiedstrategies.substack.com/p/monthly-etf-rotation-strategy
- **Replication status:** RULE REPLICATION of the author's stated
  rules. The page published an equity curve (2006 → early 2026) for
  two lookback choices, not per-trade logs.
- **Author's published numbers (2006 → early 2026):** 3-month
  lookback 11.5% CAGR / −32% MaxDD; 1-month lookback 9.5% CAGR /
  −44% MaxDD.
- **Promotion:** 2026-10-22 at Maulin's direction (the
  promote-genuinely-work set), after the recalibration ledger marked
  the sandbox build VALIDATED with a caveat (3m CAGR exact vs source;
  MaxDD deeper than published on both modes). Promotion changes were
  plumbing only — data via `ensure_cache`, `SELF_LOADING` /
  `DATA_SOURCES`, per-mode `tickers` dicts, `from_registry` copy,
  datetime64[ns] normalization, Convention A + runner encoding
  (§§8–9) — plus the one convention-compliance correction in §7
  (month-end values), whose isolated effect is measured there. The
  signal rule itself (§5) is unchanged.

## 2. Modes

| Mode | Lookback | Meaning |
|---|---|---|
| `etfrot_3m` | 3 calendar months | Headline mode — the page's best variant. |
| `etfrot_1m` | 1 calendar month | Variant — the page's weakest variant (whipsaw-prone). |

Registry: `ETFROT_MODE_REGISTRY` in `strategy_etfrot.py`, aliased as
`MODE_REGISTRY`. Both modes share every parameter except
`lookback_months`.

### Per-mode parameters — `etfrot_3m`

| Parameter | Value |
|---|---|
| lookback_months | 3 |
| tickers.us_equity | SPY |
| tickers.long_bonds | TLT |
| tickers.em_equity | EEM |
| winner rule | argmax of trailing 3-month total return (§5); ties → first maximum in column order (SPY, TLT, EEM) via pandas `idxmax` (§5 step 3) |
| allocation | 100% to the single winner; fully invested, no cash gate |
| rebalance | monthly, month-end closes (§7) |
| execution | next close (T+1) |
| cost | 0.001 (0.1%) × executed turnover (§6) |
| min_history_days (Algo) | 3 × 22 + 10 = 76 |

### Per-mode parameters — `etfrot_1m`

Identical to `etfrot_3m` except:

| Parameter | Value |
|---|---|
| lookback_months | 1 |
| min_history_days (Algo) | 1 × 22 + 10 = 32 |

## 3. Universe and ticker roles

Fixed 3-ETF universe (per-mode `tickers` dict in the registry;
per-algorithm ticker-role convention):

| Role | Ticker | Asset |
|---|---|---|
| us_equity | SPY | S&P 500 |
| long_bonds | TLT | Long-term US Treasuries |
| em_equity | EEM | Emerging-markets equities |

The author's rationale for EEM over a developed-ex-US fund: most
developed markets are highly correlated, so EM adds diversification.
There is no cash ticker and no alternative asset: the book is fully
invested at all times (outside the warmup, §8). All three ETFs exist
for the whole signal window (TLT from 2002-07-30, EEM from
2003-04-14 on the current cache), so there is no point-in-time
universe issue inside the traded window.

## 4. Data

- One file: `data/taa_prices.csv` — the repo's Yahoo adjusted-close
  panel (total-return closes). Only the `Date`, `SPY`, `TLT`, `EEM`
  columns are read.
- Builder: `data/pull_taa_prices.py`, already registered in
  `data/ensure_cache.py` as `"taa_prices.csv": "pull_taa_prices.py"`
  (no new registration was needed for this promotion). The strategy
  calls `ensure_cache("taa_prices.csv")` inside `_load_panel()`.
- Panel assembly (`_load_panel`): read the 4 columns → sort by date →
  drop duplicate index rows (first kept) → drop weekend rows →
  zeros → NaN → index normalized to `datetime64[ns]`.
- **Panel-calendar caveat (drives §7):** the CSV index is a union
  calendar — it contains US-holiday rows on which all three ETFs are
  NaN (e.g. every Memorial Day). Those rows remain in the daily
  index; §6's return construction treats them as no-price-change
  days.
- First valid closes on the current cache: SPY 1993-01-29,
  TLT 2002-07-30, EEM 2003-04-14. Last valid close 2026-10-21 (the
  panel's final row, 2026-10-22, is all-NaN on the current cache).

## 5. Signal pipeline (monthly, month-end closes only)

Notation: `px` = daily panel (§4); `mc` = month-end frame (§7);
`L` = the mode's `lookback_months`.

1. **Month-end frame.** `mc = trading_calendar.month_end(px, "last")`
   — one row per calendar month (§7 for label/value semantics).
2. **Momentum.** `mom[T] = mc[T] / mc[T−L] − 1` per ETF (element-wise;
   T−L = L rows back in `mc`). This is a calendar-month total return
   (labeled deviation D1 in the file docstring: the author says
   "performance over the previous 3 months" without specifying
   trading-day counts).
3. **Validity.** A month T is a signal month iff `mom[T]` is defined
   for ALL THREE ETFs (`notna().all(axis=1)`). Winner = `idxmax` of
   `mom[T]` over the three ETFs; ties resolve to the first maximum
   in the frame's column order (SPY, TLT, EEM) — deterministic.
4. **Weights.** Monthly weight row at T: 1.0 on the winner, 0.0 on
   the other two. Non-signal months carry a 0.0 row in the monthly
   frame (see §8 for why, after the first signal month, there are
   none on current data).
5. **Daily expansion.** Monthly rows forward-filled onto the daily
   index (`reindex(idx, method="ffill")`): each day inherits the
   most recent month-end decision. The result is sliced from the
   first signal month (§8). These are DECISION-date weights
   (Convention A — no shift applied to them in the returned
   weights).

## 6. Accounting

- Daily gross returns per ETF: `Xg = px.ffill().pct_change() + 1`,
  NaN → 1.0. The explicit pre-`pct_change` forward-fill is
  intentional (library convention): isolated NaN days (holiday
  rows, §4) are no-price-change days and the gap return lands on
  the resumption day. (Sandbox-verified: computing `pct_change`
  without the fill would drop gap returns and cost ~0.9pp CAGR on
  assets with sparse early history.)
- Executed weights: `Be = B.shift(1)` (weights decided at close t
  earn returns from t+1 — next-close execution).
- Turnover on day t: `Σ_i |Be_i,t − Be_i,t−1|` (a full winner switch
  = 2.0; the initial entry = 1.0). Cost = turnover × 0.001,
  subtracted from the day's portfolio return.
- Net daily return: `Σ_i Be_i,t (Xg_i,t − 1) − cost_t`.
  Equity = cumprod(1 + net daily return).
- Sharpe (in `__main__` / CI test): mean/std of daily net returns
  × √252. CAGR from equity over n/252 years.

## 7. Month-end semantics — the promotion fix (S2.2)

**Sandbox (before):** the sandbox computed calendar month-ends via
`resample("ME")`, mapped each to the last date present in the panel
index, and read the RAW row `px.loc[that date]`. It did **not** use
bare calendar labels as signal dates — but the raw-row read is wrong
on this panel (§4): in 6 months the last index date of the month is
a US holiday whose row is all-NaN — 2004-05-31, 2010-05-31,
2021-05-31 (Memorial Day) and 2013-03-29, 2018-03-30, 2024-03-29
(Good Friday). Each all-NaN row invalidated its own month's
momentum and every later month whose lookback window referenced it
(for L=1: itself + the next month; for L=3: itself + the month 3
rows later), and the monthly frame's 0.0 rows for those months
forward-filled into the daily book: the strategy sat in cash for
~13 months it should have been invested (invested 95.6% of days,
despite the fully-invested rule). The final partial month
(2026-10) broke the same way (its last index row, 2026-10-22, is
all-NaN on the current cache).

**Root (after):** `trading_calendar.month_end(px, "last")` — exactly
`resample("ME").last()` VALUES (per-ETF last **non-NaN** close within
the month) with each label moved to the last date present in the
index that month. A holiday month-end therefore carries the prior
trading day's closes under the holiday label; the decision takes
effect from the next real trading day via §6's zero-return holiday
rows, which is the library's standard treatment.

**Isolated effect** (prototype before/after, current cache,
everything else identical — the ONLY change is the `mc` frame):

| Quantity | Sandbox | Root |
|---|---|---|
| Valid signal months, 3m | 267 | 280 |
| Valid signal months, 1m | 269 | 282 |
| Invested days (both modes) | 95.6% | 100.0% |
| 3m, source window (§9) | 11.50% / 0.68 / −39.66% | 11.90% / 0.69 / −39.66% |
| 1m, source window (§9) | 8.34% / 0.54 / −46.71% | 8.42% / 0.54 / −46.79% |
| 3m, full window | 12.92% / 0.75 / −39.66% | 13.42% / 0.77 / −39.66% |
| 1m, full window | 8.99% / 0.57 / −46.71% | 9.00% / 0.57 / −46.79% |

*Table note: all performance figures in this table are net of 0.1%/trade.*

Honest consequence, disclosed in the file docstring: the sandbox's
EXACT 11.50% CAGR match to the source was partly flattered by the
inadvertent cash months; the corrected book prints 11.90% on the
matched window (+0.40pp vs source 11.5%) — still a close
replication, ordering (3m > 1m) unchanged, MaxDD caveat unchanged.

## 8. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel is
  ignored; prices self-load via `ensure_cache` (`DATA_SOURCES`
  lists `taa_prices.csv` under `csv`).
- Warmup: no weights are emitted before the first signal month —
  the daily frame is sliced from the first monthly row with a
  nonzero weight (`2003-07-31` for `etfrot_3m`,
  `2003-05-30` for `etfrot_1m` on current data; these are the
  month-end labels of the first months with a full lookback of
  all-3-valid closes). No zero-filling through warmup.
- After the start, every daily row of the real weights sums to
  exactly 1.0 with exactly one name held (on current data there are
  no post-start non-signal months — §7's table). Zero-weight ROWS
  in the monthly frame exist only pre-start / in the broken-sandbox
  semantics.
- `res.weights` always carries the real per-name decision weights.

## 9. Runner encoding (both modes)

The library runner recomputes returns as `(B.shift(1)·(X−1)).sum(1)`
and has no per-day cost term, so returning the real B/X would print
GROSS numbers in the runner — and the 0.1%/trade cost is part of
this strategy's rule (standalone cost drag vs gross on the full
window, measured on the root build: 3m 14.26% gross vs 13.42% net
CAGR — 0.84pp of drag from 90 executed turnover days, total
turnover 179; 1m 10.61% gross vs 9.00% net — 1.61pp from 179
executed turnover days, total turnover 357).
`run()` therefore returns a synthetic single-column encoding
(precedent: `strategy_techrot.py` techrot_10bp,
`strategy_schwarzvol.py`, `strategy_defabsret.py`):

- `B` = 1.0 on a single column `"ETFROT"`; `X` = 1 + net daily
  return (the §6 net series, indexed by the decision dates).
- The runner then reproduces the standalone net equity EXACTLY:
  B is the constant 1.0, so the runner's `B.shift(1)` is a no-op
  except on the first row (whose NaN product sums to a 0 return —
  and the standalone return on the first decision date is 0
  anyway, no executed position yet). Runner CAGR/Sharpe/MaxDD
  therefore equal the standalone values under the runner's own
  conventions. The CI test asserts the identity value-for-value.
- Consequences, disclosed: runner tax stats for these modes are
  computed on the synthetic B and are NOT meaningful; per-name
  attribution lives in `res.weights`.
- **Runner-stats disclosure (verified 2026-10-22):** the scoped
  runner prints `etfrot_3m` 13.93% CAGR / 0.75 Sharpe and
  `etfrot_1m` 9.33% / 0.52 (`data/final_summary_report.strategy_etfrot.csv`),
  vs the standalone net figures in §10 (13.42% / 0.77 and
  9.00% / 0.57), from the IDENTICAL net equity — the runner
  equity curves in `data/equity_curves.strategy_etfrot.parquet`
  match the standalone equity value-for-value (max abs/rel
  diff 0.0, same dates, no offset) and MaxDD is identical
  (−39.66% / −46.79%). The difference is purely the stats
  convention: `run_all_strategies.py`'s `compute_stats`
  delegates to `utils_plotting.compute_stats`, which
  annualizes CAGR over calendar years
  (`(last − first).days / 365.25`) and sets Sharpe = CAGR / vol
  (vol = std of daily returns × √252, in
  `utils_plotting.annualized_vol_and_sharpe`), whereas the
  standalone `__main__` / test stats annualize CAGR over
  trading days (`n / 252`) and set Sharpe =
  mean(daily returns) / std(daily returns) × √252.
  Recomputing CAGR from the same equity both ways reproduces
  both sets exactly: 3m calendar 13.93% vs trading 13.42%;
  1m calendar 9.33% vs trading 9.00%.

## 10. Validation

Run 2026-10-22 (current caches), standalone `__main__`:

**Source window 2006-01-01 → 2026-02-27 (endpoint-matched to the
article's 2026-03-02 publication):**

| Mode | Ours (root) | Source |
|---|---|---|
| etfrot_3m | 11.90% CAGR / 0.69 Sharpe / −39.66% MaxDD | 11.5% CAGR / −32% MaxDD |
| etfrot_1m | 8.42% CAGR / 0.54 Sharpe / −46.79% MaxDD | 9.5% CAGR / −44% MaxDD |

*Table note: our figures in this table are net of 0.1%/trade.*

**Full window from first valid signal → 2026-10-22:**

| Mode | CAGR | Sharpe | MaxDD | n days | Valid months |
|---|---|---|---|---|---|
| etfrot_3m (2003-07-31 →) | 13.42% | 0.77 | −39.66% | 6061 | 280 |
| etfrot_1m (2003-05-30 →) | 9.00% | 0.57 | −46.79% | 6105 | 282 |

*Table note: all figures in this table are net of 0.1%/trade.*

Verdict: VALIDATED with caveat — the paper's ordering (3m beats 1m
on CAGR, Sharpe and MaxDD) replicates and the headline CAGR is
close (11.90% vs 11.5% after the §7 fix; the sandbox's exact 11.50%
was artifact-assisted, §7). MaxDD is deeper than published on both
modes (−39.66% vs −32%; −46.79% vs −44%), concentrated in the 2022
whipsaw episode (§11). The 1m mode undershoots its source CAGR
(8.42% vs 9.5% on the matched window). Winner-month counts (root):
3m — EEM 116, SPY 88, TLT 76; 1m — EEM 109, TLT 90, SPY 83.

## 11. Drawdown anatomy (observed, root run, 2026-10-22)

- **2022 rate-hike bear (worst, both modes):** 3m −39.66% (peak
  2021-11-18 → trough 2022-09-27; recovered 2026-01-05;
  calendar-2022 −30.7%). 1m −46.79% (peak 2021-07-19 → trough
  2022-11-03; not recovered as of 2026-10-22; calendar-2022
  −38.7%). The book whipsawed between all three falling assets
  with no cash gate — concentration without an absolute filter is
  maximally exposed when no regime works.
- **COVID crash (Feb–Apr 2020 window):** 3m −18.66% (peak
  2020-02-19 → trough 2020-03-18); 1m −15.73% (peak 2020-03-09 →
  trough 2020-03-18). The monthly signal could not rotate fast
  enough, but the drawdown was a fraction of 2022's.
- **GFC (2007–2009 window):** 3m −20.48% (peak 2007-10-31 →
  trough 2008-07-28); 1m −25.11% (peak 2008-12-30 → trough
  2009-03-17). The rotation found TLT during the crisis — the one
  environment where the 3-asset set behaves as designed.

## 12. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, cost handling or data sources MUST update, in the same
change: this spec (§§2–9), the file's 7-section docstring, the CI
test if any asserted number moves, and the paper-map rows'
`results_comparison` if the validation story changes. Stale docs are
worse than no docs — mark "needs review" rather than leaving wrong
numbers.
