# strategy_finlabmombreadth — US Momentum × Market Breadth (FinLab, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_finlabmombreadth.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_finlabmombreadth.py` (includes the
recalibration fixes of commit `6a06cff`).

## 1. Source

- **Site / author:** FinLab (finlab.finance — a Taiwan quant
  platform; this article is its US-stocks strategy), "US Momentum
  Strategy", published ~June 2026.
  https://finlab.finance/en/blog/us-momentum-strategy
- **Replication status:** LABELED RECONSTRUCTION of a practitioner
  article. The page fully specifies the universe filters, the
  breadth statistic, the triple-AND gate, the holdings, and the 8%
  stop. Two rules are **not** on the page and are labeled choices
  (§5 steps 8–9): the TQQQ/TECL split (50/50) and the defensive-ETF
  selection rule (highest 63-day momentum; the article's rule lives
  in its downloadable `strategy.py`). Additionally, the article
  presents breadth as a reported filter; using it as a portfolio
  gate is **our reconstruction**, disclosed in the file docstring.
- **Article claims:** 2016-06 → 2026-06: 35.1% CAGR / 1.46 monthly
  Sharpe / −21.1% MaxDD (QQQ 19.7% / 1.09 / −35.6%); parameters
  frozen on 2016–2021; OOS 2022+: 47.3% CAGR / 1.95 Sharpe /
  −13.9% MaxDD; turnover ~3.6×/yr; costs not modeled.
- **No captured page copy** for this article exists in
  `docs/literature/web/` (that folder's `finlab/` holds the sibling
  ETF-rotation article).
- **Promotion:** 2026-10-22 at Maulin's direction (the
  promote-genuinely-work set), from the recalibration-fixed sandbox
  build (commit `6a06cff`). Promotion changes were plumbing only
  (§8): data via `ensure_cache`, `SELF_LOADING` / `DATA_SOURCES`,
  per-mode `tickers` dicts, `from_registry` copy, datetime64[ns]
  normalization, the last-trading-day month-end label conversion
  (value-identical — §8 item 2), and the base mode's effective-
  weights runner encoding (§8 item 5). No rule changes.
- **Post-promotion fix (2026-10-22, at Maulin's direction):** the
  GLD double weight disclosed at promotion (§8 item 6) is FIXED —
  the stock panel's GLD column is dropped at load, so GLD enters
  exactly once via the ETF frame. Signal decisions are identical;
  the validated numbers in §9 are the post-fix ones.

## 2. Modes

| Mode | Stop | Meaning |
|---|---|---|
| `finlabmombreadth_base` | 8% trailing stop ON | The article rule as implemented (headline mode). |
| `finlabmombreadth_nostop` | OFF | Ablation: identical gates/holdings, no stop. Its MaxDD (−72.53% vs −36.43%) is the evidence the stop is load-bearing. |

Registry: `FINLABMB_MODE_REGISTRY` in
`strategy_finlabmombreadth.py`, aliased as `MODE_REGISTRY`. Both
modes share every parameter except `use_stop`.

### Per-mode parameters — `finlabmombreadth_base`

| Parameter | Value |
|---|---|
| use_stop | True |
| tickers.universe_panel | `sp500_ohlcv.parquet` (breadth universe = panel columns, §3) |
| tickers.risk_on | TQQQ, TECL (0.50 / 0.50 — labeled choice) |
| tickers.defensive | IEF, GLD, SHY (pick = highest 63d momentum — labeled) |
| tickers.gate | QQQ |
| universe filters | 60d ADV ≥ $10M; price ≥ $10; top-500 by 60d ADV; PIT drop 252d after any 1-day return ≥ +50% |
| momentum | 12-1: `P[t−21] / P[t−252] − 1` (daily closes) |
| leaders / breadth | rank-pct of 12-1 momentum > 0.90 AND 12m return > 0; breadth = leaders / scored names |
| gates (ALL) | breadth > 0.08 AND QQQ > SMA200 AND QQQ 126d return > 0 |
| min scored names | 50 (else risk-off) |
| stop | 8% trailing on strategy equity, daily closes, next-day effect (§5 step 10) |
| rebalance | monthly, last trading day |
| costs | 0 bp |

### Per-mode parameters — `finlabmombreadth_nostop`

Identical to `finlabmombreadth_base` except:

| Parameter | Value |
|---|---|
| use_stop | False (the §5 step 10 walk never runs; B is the plain monthly frame) |

## 3. Universe and ticker roles

- **Breadth universe:** the columns of the stock panel
  (`data/sp500_ohlcv.parquet`, `Close` + `Volume` fields): 786
  tickers on the current cache — the repo's S&P 500 ever-member
  panel, used as the labeled proxy for the article's "top-500 US
  stocks by dollar volume" (§5 step 6 applies the article's filters
  and the top-500 cut point-in-time at each rebalance). The panel's
  GLD column is dropped at load (it is a tradable ETF leg, not a
  stock — §8 item 6), so the working breadth universe is 785 names.
  Per-mode `tickers = {"universe_panel": "sp500_ohlcv.parquet", ...}`
  records where the universe comes from.
- **Tradable ETFs (fixed, 6):** TQQQ + TECL (risk-on, 3× leveraged
  tech), QQQ (gate only — never held), IEF / GLD / SHY (defensive
  sleeve — exactly one held at a time).
- **GLD enters exactly once** — via the ETF frame. It was formerly
  also a panel member, which double-weighted every GLD holding;
  that defect is fixed (§8 item 6) — read it before touching B/X.

## 4. Data

- `data/sp500_ohlcv.parquet` — MultiIndex columns `(field, ticker)`;
  `Close` and `Volume` are read (dollar volume = Volume × Close).
  Current cache: 2015-01-02 → 2026-10-09, 2,961 trading days, 786
  tickers. Builder `data/pull_ohlcv.py`, already registered in
  `data/ensure_cache.py` (`"sp500_ohlcv.parquet": "pull_ohlcv.py"`).
- `data/finlabmombreadth_<T>_daily.csv` × 6 (TQQQ, TECL, QQQ, IEF,
  GLD, SHY) — raw yfinance frames read with `header=[0,1]`; **Adj
  Close** used (Close fallback). Builder
  `data/pull_finlabmombreadth_inputs.py` (yfinance from
  `start="2007-01-01"`; QQQ/IEF/GLD/SHY files begin 2007-01-03,
  TECL at its 2008-12 inception, TQQQ at its 2010-02 inception).
  The promotion tree's caches are the validated sandbox copies.
  **Coordinator action:** register all six in `data/ensure_cache.py`
  (each `finlabmombreadth_<T>_daily.csv` →
  `pull_finlabmombreadth_inputs.py`); the strategy calls
  `ensure_cache(...)` for all seven files.
- Panel assembly: stock closes/dollar-volume sorted, duplicate index
  rows dropped (first kept), the GLD column dropped (§8 item 6),
  indexes normalized to `datetime64[ns]`; ETF series likewise,
  weekends dropped; the trading index is the **intersection** of
  stock-panel and ETF dates (2015-01-02 → 2026-10-09, 2,960 days on
  current caches).

## 5. Signal pipeline (monthly rebalance, daily stop walk)

Notation: `closes`/`dvol` = daily stock panel (Close, dollar
volume) on the common index; `etf` = daily ETF closes; `me`/`me_etf`
= month-end frames from `trading_calendar.month_end(..., "last")` —
`resample("ME").last()` **values** labeled by the **last trading
day** of each month (§8 item 2). Rebalance dates `T` = every `me`
row whose month **period** is ≥ 2016-01 (first: 2016-01-29; 130
rebalances on current data).

Per rebalance T (all inputs use closes ≤ T):

1. **ADV:** `adv60 = mean(dvol, trailing 60d, min_periods=60)`,
   sampled at T.
2. **Momentum:** `mom = closes.shift(21) / closes.shift(252) − 1`
   (12-1); `ret12m = closes / closes.shift(252) − 1`; both at T.
3. **PIT drop flag:** `big_up[d] = 1[daily return ≥ +0.50]`; a name
   is dropped at T if any `big_up` in the trailing window
   `[T − 252 calendar days, T]`.
4. **QQQ gates:** `qqq_sma = SMA200(QQQ)`, `qqq_mom = QQQ /
   QQQ.shift(126) − 1`, at T.
5. **Defensive momentum:** `def_mom[T] = me_etf[T] /
   me_etf[T − 3 months] − 1` over IEF/GLD/SHY (the code's
   `DEF_WIN // 21 = 3`-row shift on month-end closes — the labeled
   "63-day" lookback).
6. **Universe at T:** names with `adv60 ≥ $10M` and close ≥ $10,
   minus PIT-dropped names, then the **top 500 by adv60**. If fewer
   than 50 names survive → risk-off this month.
7. **Breadth:** over surviving names with both `mom` and `ret12m`
   defined (if < 50 scored → risk-off): `pct = rank(pct=True)` of
   `mom`; leaders = `pct > 0.90 AND ret12m > 0`;
   `breadth = #leaders / #scored`.
8. **Risk-on decision:** `breadth > 0.08 AND QQQ[T] > qqq_sma[T]
   AND qqq_mom[T] > 0`. (Observed: risk-on in 101 of 130 months.)
9. **Monthly weights (stamped at T):** risk-on → TQQQ 0.50, TECL
   0.50 (split is labeled choice (a)); risk-off → 1.0 in
   `def_pick = argmax def_mom[T]` over IEF/GLD/SHY (SHY if all NaN;
   labeled choice (b)). `def_pick` is recorded for **every** T
   (keyed by trading day) — it is also the stop fallback for the
   following month. Observed picks: over all 130 months GLD 76 /
   SHY 37 / IEF 17; over the 29 risk-off months GLD 18 / SHY 7 /
   IEF 4.
10. **Stop walk (base mode only), day by day over the full daily
    index:** state = current weights `w`, `in_risk`, equity `eq`,
    `peak_eq`, `stop_pick`, `pending`. At each day t:
    (i) if `pending` is set, it becomes `w` (with its `is_risk` and
    `stop_pick`), and `peak_eq` re-anchors to the current `eq` —
    so the trailing peak resets at every monthly rebalance;
    (ii) the day's return is `Σ w·(X[t] − 1)` (X = gross returns of
    the concatenated stock+ETF panel) and `eq` compounds;
    (iii) if `in_risk` and `eq < peak_eq × (1 − 0.08)` after the
    close, `w` switches to 100% `stop_pick` and `in_risk` clears —
    effective from the **next** day's return (T+1; the 6a06cff fix);
    (iv) if t is a rebalance date, `pending` = that month's weights
    (step 9) with its `def_pick` as the new `stop_pick`.
    Observed: 62 stop trips over the full run.
11. **Daily weights B:** nostop → the monthly frame forward-filled
    to daily. Base → the **effective decision weights**: each day's
    row is the post-close decision (pending monthly weights on a
    rebalance date, the defensive override on a stop date, else the
    carried `w`) — §8 item 5. Outputs are sliced to start at the
    first rebalance date (2016-01-29).

## 6. Accounting

- `X` = daily gross returns of the concatenated panel
  (`pct_change + 1`, NaN → 1.0), columns = 785 stock columns + 6 ETF
  columns = 791 (GLD appears once, via the ETF frame — §8 item 6).
- Portfolio daily return: `Σ_i B[i, t−1] · (X[i, t] − 1)`; equity =
  `cumprod(1 + port)`, starting at 1.0 on 2016-01-29 (that day's
  return is 0 — the first decision is stamped that close). 0 bp in
  both modes.
- Sharpe = mean/std of daily equity returns × √252 (sample std, as
  in the `__main__` block). The article's 1.46 is a **monthly**
  Sharpe; our base monthly Sharpe is 1.11 (full run, post-fix).
- Measured turnover (post-fix): mean `Σ|Δw|` per rebalance 0.34
  (≈4.1×/yr counting both legs) vs the article's ~3.6×/yr claim.
  (Pre-fix it measured 0.46 — the GLD duplication inflated
  GLD-switch months.)
- Runner tax stats are not meaningful for either mode: B is mostly
  zeros over 791 columns with episodic 2-name books — disclosed, as
  in sibling specs.

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel is
  ignored; data self-loads via `ensure_cache` (§4).
  `Algo.prepare_panel` returns the runner panel untrimmed for this
  class, by the base-class SELF_LOADING exemption.
- The strategy's own contract is **compute-then-trim on the full
  panel**: all indicators (252d momentum/drop windows, 200d QQQ
  SMA, monthly frames) are computed on the complete 2015→ panel,
  and only the **output** (B, X, equity) is sliced to start at the
  first rebalance date, 2016-01-29. Trimming first would destroy
  exactly the warmup those windows consume.
- No weights are emitted before 2016-01-29. The sliced B's first row
  **is** the first decision (it earns returns from 2016-02-01 via
  the accounting shift).

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **Data load:** sandbox read the parquet by path and the ETF CSVs
   from `research/sandbox/data/` by path; root loads all seven
   files via `ensure_cache` from `data/` (same bytes; §4), with
   duplicate-index dropping and datetime64[ns] normalization.
2. **Month-end labels:** sandbox used `resample("ME")` calendar
   labels and then mapped each label T to the last trading day
   `Tt ≤ T` before placing weights (and, after 6a06cff, before
   keying `def_picks`). Root uses `trading_calendar.month_end`:
   the labels **are** the trading days, so the mapping step
   disappears. Values are identical and the rebalance month set is
   unchanged (start filter on month period ≥ 2016-01 — a naïve
   `>= 2016-01-31` label filter would have dropped Jan-2016, whose
   last trading day is 2016-01-29). Equivalence was
   prototype-verified before the root file was written: identical
   final equity (base 45.64×, nostop 29.43×), identical MaxDD and
   Sharpe in both modes; CAGR differs by −0.02pp/−0.01pp solely
   because the root output includes the flat 2016-01-29 start day
   (n = 2690 vs the sandbox's 2689, whose slice began 2016-02-01).
3. **Registry hygiene:** `from_registry` copies the mode dict and
   the nested `tickers` dict (`.copy()`); the sandbox aliased the
   registry entry. Per-mode `tickers` dicts added; `DATA_SOURCES`
   declared; `SELF_LOADING = True`; the instance keeps a copied
   `self.config`.
4. **6a06cff fixes carried over verbatim in logic:** the pending-
   weights T+1 deferral in the stop walk and `def_picks` keyed by
   trading day. Verified present in the sandbox file before the
   build (the walk's `pending` block and the `def_picks[T]`
   assignment), and the sandbox standalone re-run reproduced the
   ledger's post-fix numbers exactly (43.06/1.08/−32.92 base).
5. **Base-mode B (runner encoding):** the sandbox returned the raw
   monthly weights as B while its equity came from the stop walk —
   runner accounting on that B reproduces the **nostop** numbers
   (37.28% / 0.85 / −72.53%), erasing the stop from the library
   run. Root returns the walk's effective decision-date weights
   (§5 step 11). Standalone equity is unchanged; the CI test
   asserts `(B.shift(1)·(X−1)).sum(1)` reproduces each mode's
   equity to <1e-9 relative. Nostop B is unchanged.
6. **GLD double weight — FIXED 2026-10-22 (Maulin's call):** at
   promotion this was a known quirk: the stock panel contains GLD
   (price-identical to the ETF file: ratio 1.0000, daily-return
   corr ~1.0), so B and X carried GLD twice and every GLD
   assignment landed on both columns — GLD defensive/stop-fallback
   days earned ≈2× the GLD return, and B row sums were 2.0 on those
   days (1.0 otherwise). The sandbox build — and therefore the
   originally validated ledger numbers — has the identical
   construction. The fix drops GLD from the stock panel in
   `_load_stock_panel`; GLD enters exactly once via the ETF frame
   and the breadth universe is the remaining 785 names. It is a
   data-integrity fix, not a logic change: every signal decision
   is unchanged (risk-on 101/130 months, def picks GLD 76 / SHY 37
   / IEF 17, 62 stop trips — identical before and after). Measured
   impact (standalone, 2026-10-22): base 43.04/1.08/−32.92 →
   **38.19/1.07/−36.43**; nostop 37.28/0.85/−72.53 →
   **35.73/0.84/−72.53**. B is now 791 columns with row sums of
   exactly 1.0; the CI test asserts both.
7. Nothing else: formulas, thresholds, windows, filters, the
   gate, the split, the defensive rule, the stop semantics
   (including the monthly peak re-anchor), and the 0 bp accounting
   are the sandbox logic.

## 9. Validation

**Full window** (standalone `__main__`, current caches):

| Build | Mode | Window | n | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|---|
| Sandbox (post-6a06cff) | base | 2016-02-01 → 2026-10-09 | 2689 | 43.06% | 1.08 | −32.92% |
| Sandbox (post-6a06cff) | nostop | 2016-02-01 → 2026-10-09 | 2689 | 37.29% | 0.85 | −72.53% |
| Root (promotion build) | base | 2016-01-29 → 2026-10-09 | 2690 | 43.04% | 1.08 | −32.92% |
| Root (promotion build) | nostop | 2016-01-29 → 2026-10-09 | 2690 | 37.28% | 0.85 | −72.53% |
| **Root (post GLD-fix)** | base | 2016-01-29 → 2026-10-09 | 2690 | **38.19%** | **1.07** | **−36.43%** |
| **Root (post GLD-fix)** | nostop | 2016-01-29 → 2026-10-09 | 2690 | **35.73%** | **0.84** | **−72.53%** |

The root-vs-sandbox delta at promotion was the §8 item-2 slice day
only (final equity identical: 45.64× / 29.43×). The post-fix rows
differ from the promotion rows solely by the §8 item-6 GLD
de-duplication (final equity 31.58× / 26.09×). Post-fix scoped
runner run (2026-10-22, runner stats convention): base
38.10% / 1.04 / −36.43%, nostop 35.66% / 0.65 / −72.53% — both
modes OK, 0 omitted.

**Vs the article** (root base, post-fix; sub-windows on normalized
equity):

| Window | Ours | Article |
|---|---|---|
| 2016-06 → 2026-06 | 40.42% / 1.11 daily (1.11 monthly, full run) / −32.82% | 35.1% / 1.46 monthly / −21.1% |
| OOS 2022-01 → 2026-10-09 | 19.46% / 0.67 / −36.43% | 47.3% / 1.95 / −13.9% (2022→2026-06) |

**The gap is the verdict — MIXED, disclosed plainly:** we run
HOTTER than the article on the full window (higher CAGR) with a
LOWER Sharpe and a DEEPER MaxDD, and COOLER on its OOS window.
Named drivers: labeled gaps (b)/(a) (defensive rule, split), the
785-name panel proxy universe vs top-500 all-US, the gold-chasing
defensive pick (GLD 18/29 risk-off months), and the breadth-gate
rule being our reconstruction. The sandbox docstring's "OOS
115.2%" figure was a measurement artifact (unnormalized slice
through a start-at-1.0 stats formula); the normalized OOS CAGR is
19.46% post-fix (28.53% pre-fix).

**Structural checks that DO pass:** the stop is load-bearing
(base MaxDD −36.43% vs nostop −72.53%; 62 trips); risk-on share
101/130 months (77.7%); base beats nostop on CAGR, Sharpe, and
MaxDD simultaneously.

**Runner accounting:** the CI test (`tests/test_finlabmombreadth.py`)
asserts the runner formula reproduces each mode's standalone
equity to <1e-9 relative — including the base mode, via the §8
item-5 effective weights. Scoped library-runner validation is run
by the coordinator after promotion; its output lands in
`data/final_summary_report.strategy_finlabmombreadth.csv`.

## 10. Drawdown anatomy (observed, root build, post GLD-fix)

- **2025–26 (base worst):** peak 2025-10-08 → trough 2026-07-23,
  −36.43%, unrecovered at 2026-10-09. Worst month Jun 2026
  (−15.2%); calendar-2026 −0.4% to the data end. Fast
  leveraged-tech/defensive whipsaw; gates and stop paced the loss,
  did not avoid it.
- **COVID Feb–Mar 2020:** base episode −19.79% peak-to-trough
  (peak 2020-03-02 → trough 2020-03-19, recovered 2020-08-06);
  nostop −72.53% peak-to-trough (2020-02-19 → 2020-03-23,
  recovered 2021-01-08). The gates had the book defensive into the
  crash and the stop is the only fast defense once risk-on. Base
  calendar-2020: +64.1%.
- **2022 tech bear:** base calendar-2022 −10.5%; episode peak
  2021-11-19 → trough 2022-10-20, −23.67% — mostly risk-off by
  the QQQ gate, still bleeding via defensive/stop churn; the
  article's OOS MaxDD claim (−13.9%) does not replicate.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, stop semantics or data sources MUST update, in the same
change: this spec (§§2–8), the file's 7-section docstring, the CI
test if any asserted number moves, and the paper-map rows'
`results_comparison` if the validation story changes. Stale docs
are worse than no docs — mark "needs review" rather than leaving
wrong numbers.
