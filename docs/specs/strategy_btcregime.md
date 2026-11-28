# strategy_btcregime — Bitcoin Regime Signal for Growth Equities (QuantConnect Research, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_btcregime.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_btcregime.py`.

## 1. Source

- **Site / author:** QuantConnect Research, "Bitcoin Regime Signal for
  Growth Equities" (~Aug 21, 2026), by Derek Melchin.
- **URL:** https://www.quantconnect.com/research/21195/bitcoin-regime-signal-for-growth-equities/
- **Replication status:** RULE REPLICATION — the page prints the full
  QuantConnect algorithm (initialize / indicators / scheduled event),
  so the rule is unambiguous. Captured source in the repo:
  `docs/literature/web/btcregime-quantconnect/` (`source.md` claims
  ledger + `page_text.md` full page copy + `heatmap.jpg`; practitioner
  web source, no PDF capture was available).
- **Paper's published numbers** (Jan 2014 → Aug 2026, Bitfinex BTC feed,
  QuantConnect engine): strategy Sharpe **0.838** vs SPY buy-and-hold
  **0.564** vs QQQ buy-and-hold **0.682**. Robustness grid (SMA 30–70
  step 10 × ROC 10–30 step 5, 25 cells): 25/25 beat SPY Sharpe, 23/25
  beat QQQ Sharpe, grid median 0.812; the (50, 20) default is the
  heatmap's center of mass, explicitly NOT the best cell.
- **Promotion:** 2026-10-22 at Maulin's direction (the "genuinely work"
  promotion set, after the recalibration Batch A audit verified NO BUG
  — the D3 timing label is exact). Promotion changes were plumbing
  only (data via `ensure_cache`, per-mode `tickers`/`params`,
  `SELF_LOADING`/`DATA_SOURCES`, `from_registry` `.copy()`,
  runner-grade B/X, `datetime64[ns]` normalization — §8). No rule
  changes: the root `__main__` reproduces the sandbox numbers exactly
  on the same data.

## 2. Modes

| Mode | `signal` | Rule (weekly, §5) |
|---|---|---|
| `btcregime_qqq` | `both` | **Headline.** Hold QQQ iff BTC > 50d SMA **AND** BTC 20d ROC > 0, else 100% SHY. |
| `btcregime_sma50_only` | `sma50` | Single-condition control: BTC > 50d SMA only, else SHY. |
| `btcregime_mom20_only` | `mom20` | Single-condition control: BTC 20d ROC > 0 only, else SHY. |
| `qqq_buyhold` | `buyhold` | Benchmark control: 100% QQQ always (weekly machinery, target always True). |
| `spygate_qqq_spy50` | `spygate` | **OUR addition, not in the paper.** Same QQQ↔SHY machinery, gate read from SPY's own trend: hold QQQ iff SPY > SPY 50d SMA, else SHY. Asks "is Bitcoin special, or is any trend gate enough?" |

Registry: `BTCREGIME_MODE_REGISTRY` in `strategy_btcregime.py`, aliased
as `MODE_REGISTRY`. Every mode is its own row everywhere (mode-row
rule). Each entry carries `label`, `signal`, `tickers`, `params`,
`citation`.

### Per-mode parameters — `btcregime_qqq`

| Parameter | Value |
|---|---|
| signal | `both` (AND of the two conditions below) |
| sma_n | 50 (calendar days, on BTC-USD) |
| roc_n | 20 (calendar days, on BTC-USD) |
| tickers.signal / risky / defense / benchmark | BTC-USD / QQQ / SHY / SPY |
| rebalance | Weekly (§5) |
| costs | 0 (gross, D4) |

### Per-mode parameters — `btcregime_sma50_only`

Identical to `btcregime_qqq` except:

| Parameter | Value |
|---|---|
| signal | `sma50` (ROC condition not evaluated) |

### Per-mode parameters — `btcregime_mom20_only`

Identical to `btcregime_qqq` except:

| Parameter | Value |
|---|---|
| signal | `mom20` (SMA condition not evaluated) |

### Per-mode parameters — `qqq_buyhold`

Identical to `btcregime_qqq` except:

| Parameter | Value |
|---|---|
| signal | `buyhold` (signal series is constant True; window start still the shared BTC-SMA warmup start, §7) |

### Per-mode parameters — `spygate_qqq_spy50`

Identical to `btcregime_qqq` except:

| Parameter | Value |
|---|---|
| signal | `spygate` (gate asset is the `benchmark` role, SPY; sma_n = 50 on SPY's own closes; roc_n unused) |

## 3. Universe and ticker roles

Identical in all five modes (per-mode `tickers` dict; per-algorithm
ticker-role convention — logic reads `self.config["tickers"]`, never
literals):

| Role | Ticker | Use |
|---|---|---|
| `signal` | BTC-USD | Signal ONLY — never held, never in B/X. |
| `risky` | QQQ | Held at 100% when the gate is on. B/X column 1. |
| `defense` | SHY | Held at 100% when the gate is off. B/X column 2. |
| `benchmark` | SPY | Benchmark equity curves; also the gate asset in `spygate_qqq_spy50`. Never in B/X. |

B/X columns are exactly `["QQQ", "SHY"]` in that order.

## 4. Data

- One shared panel: `data/taa_prices.csv` (the library's Yahoo
  adjusted-close panel), loaded via `ensure_cache("taa_prices.csv")`
  (registered builder `data/pull_taa_prices.py`). **BTC-USD is an
  ordinary column of this panel — there is no BTC-specific cache,
  builder, or data source, and none is needed.** `DATA_SOURCES`
  declares `csv: ["taa_prices.csv"]` with empty yahoo/fmp/fred/parquet
  lists; the class sets `SELF_LOADING = True`.
- `_load_panel(tickers)`: reads `usecols=["Date"] + sorted(needed
  tickers)`, parses dates, sorts, de-duplicates (keep first), replaces
  0 with NaN, normalizes the index to `datetime64[ns]`.
- The panel is a **calendar-day** frame: BTC-USD trades weekends, so
  weekend rows exist (equity columns are NaN there until forward-filled
  inside the signal computation). BTC-USD history in the panel starts
  **2014-09-17** (D2: the paper's Bitfinex feed starts Jan 2014; this
  is the data deviation that moves our start to November 2014).
- No other caches. If `taa_prices.csv` is missing, `ensure_cache`
  rebuilds it via its registered builder; the strategy never invents
  or substitutes a BTC series.

## 5. Signal pipeline

### 5.1 Daily signal series (calendar-day index, per mode)

Let `btc` = the panel's BTC-USD column, forward-filled. All windows
are **calendar-day rows of the panel** (BTC trades every day), computed
trailing with closes ≤ t only:

- `sma50(t) = mean(btc[t-49 .. t])` — `rolling(50, min_periods=50).mean()`.
- `roc20(t) = btc[t] / btc[t-20] − 1` — `btc / btc.shift(20) − 1`.
- `both`: `raw = (btc > sma50) & (roc20 > 0)`, valid iff btc, sma50 and
  roc20 are all defined.
- `sma50`: `raw = btc > sma50`, valid iff btc and sma50 defined.
- `mom20`: `raw = roc20 > 0`, valid iff btc and roc20 defined.
- `spygate`: on `spy` = SPY forward-filled, `raw = spy > spy_sma50`
  (same 50-row rolling mean on the calendar frame — SPY is
  forward-filled across weekends, so its "50 days" span 50 calendar
  rows, exactly as implemented and audited; do not "fix" this to
  trading days without re-validation), valid iff both defined.
- `buyhold`: `raw = True`, always valid.

The signal series is `raw.where(valid)` — **NaN where not yet defined**
(warmup). This matters: `NaN > x` is False in pandas comparisons, so
masking with `where(valid)` is what prevents a fake all-SHY warmup
history.

### 5.2 Weekly decision mapping (the heart of the strategy)

Equity days `eq` = panel rows with `dayofweek < 5` where **both** QQQ
and SHY are non-NaN, restricted to `>= window_start` (§7).

For each equity day d:

1. `monday(d)` = d minus its weekday offset (the Monday of d's week).
2. `first_of_week(d)` = the earliest equity day sharing that Monday
   (Monday itself, or Tuesday after a Monday holiday).
3. `decision_date(d) = first_of_week(d) − 1 calendar day` — Sunday in
   normal weeks.
4. `target(d) = signal(decision_date(d))` — the gate value decided for
   d's whole week. **The target is constant within each week** by
   construction.
5. `held(d) = target(previous equity day)` — the position actually
   earning day d's return.

Step 5 IS the execution timing (D3, §6): the Sunday decision executes
at the first equity day's **close**, so the new target first earns the
**second** equity day's return. In a normal week: Sunday signal →
Monday close execution → position earns Tuesday–Friday, plus the next
Monday (whose own target takes over from its Tuesday).

### 5.3 Returns

On the `eq` frame: `r_QQQ = QQQ.ffill().pct_change()`,
`r_SHY = SHY.ffill().pct_change()` (the explicit ffill makes the
multi-day move after a holiday accrue on the next trading day).
`strat(d) = r_QQQ(d)` if `held(d)` is True, `r_SHY(d)` if False, NaN
if `held(d)` is NaN. The audited series is `strat.dropna()`.

## 6. Portfolio construction and execution timing

- **Weights:** exactly one-hot — 100% QQQ or 100% SHY. No partial
  weights, no leverage, no cash leg (SHY *is* the defensive leg).
- **B (runner frame):** indexed by the `eq` days of §5.2;
  `B[d] = one-hot(target(d))`, i.e. B carries the week's TARGET on
  every day of that week, and **NaN rows where `target(d)` is NaN**
  (warmup abstention — never zero-filled). B is decision-date aligned
  in the Convention-A sense for this weekly rule: the runner's single
  `B.shift(1)` turns B into `held` exactly —
  `(B.shift(1) * (X − 1)).sum(axis=1)` reproduces the audited
  `strat` series to 0.0 max abs difference on every mode (asserted in
  the CI test). There is **no inner shift** in `run()` beyond this
  accounting identity, and the audited `_weekly_gate_backtest` path is
  unchanged from the sandbox.
- **X:** gross price relatives of the `eq` frame,
  `X = P_ffill / P_ffill.shift(1)`, first row filled 1.0, columns
  `["QQQ", "SHY"]`.
- **Equity (result field):** `cumprod(1 + (B.shift(1)*(X−1)).sum(1))`
  on the full `eq` index, starting at exactly 1.0 (the first row's
  shifted B is NaN → 0 return). The headline stats in §9 use the
  sandbox convention instead — equity built directly from
  `res.returns` — which drops the leading flat/abstention rows; the
  two equities have identical values on the returns window.
- **Deviations, labeled (docstring D1–D6):** D1 weekly (not daily)
  evaluation, paper-accurate; D2 Yahoo BTC from 2014-09-17 vs the
  paper's Bitfinex from Jan 2014; **D3 execution at the week's first
  equity day's CLOSE vs the paper's Monday 8 AM open trade — a 1-day
  execution lag, verified exact by the Batch A audit**; D4 gross of
  costs; D5 Sharpe with no risk-free subtraction; D6 the spygate
  control is ours.
- **Costs:** none in any mode (D4). Weekly flips are rare (the gate
  changes state only when the Sunday signal flips), so costs are
  second-order at this turnover.

## 7. Panel contract / warmup

- `SELF_LOADING = True`: the runner's panel is ignored; the strategy
  loads the full untrimmed calendar panel itself (the SMA/ROC warmup
  needs the pre-window BTC history, so no common-valid-period trim may
  be applied before signal computation — `Algo.prepare_panel` returns
  SELF_LOADING panels untrimmed).
- **Window start (shared, exact):** `start` = the first calendar date
  where the BTC 50-day SMA is defined (BTC starts 2014-09-17; 50
  calendar rows later). ALL modes use this same `start` as `min_date`
  for the `eq` frame (paper comparability: benchmarks over one window).
- **Per-mode first earned return** differs because each mode's own
  signal validity differs: `btcregime_qqq` and `btcregime_sma50_only`
  first earn **2014-11-11** (their targets are NaN for the first 3
  `eq` rows — those B rows are NaN); `btcregime_mom20_only`,
  `qqq_buyhold` and `spygate_qqq_spy50` first earn **2014-11-06**
  (their targets are already defined at the window start; only the
  one-day `held` shift costs the first `eq` row). No weights are
  emitted before a mode's first valid target (no zero-filling).

## 8. Result / API (exact)

- `run(price_df=None)` ignores its argument and returns
  `BtcRegimeResults(B, X, equity, returns, benchmarks, meta)`:
  `returns` is the audited sandbox series (§5.3); `benchmarks` is
  `{"spy": equity series, "qqq": equity series}` computed over the
  returns window exactly as the sandbox did (ffill, reindex to the
  returns index, pct_change, first value filled 0); `meta` is a
  one-row DataFrame with `mode`, `signal`, `window_start`,
  `window_end` (first/last returns dates).
- `from_registry(mode)`: lower-case fallback lookup, `ValueError` on
  unknown mode; copies the registry entry and its nested `tickers` and
  `params` dicts (`.copy()`); `params` kwargs (`sma_n`, `roc_n`)
  override per instance. `__init__` defaults:
  `signal="both"`, `mode="btcregime_qqq"`, base
  `min_history_days=252`.
- Module constants `SMA_N = 50`, `ROC_N = 20` are the defaults the
  per-mode `params` carry.

## 9. Validation

Standalone `__main__` (sandbox-convention stats on `res.returns`),
fresh root-file run **2026-10-22** on the current panel (window ends
2026-10-21, the panel's last complete equity day):

| Mode | CAGR | Sharpe | MaxDD | Window |
|---|---|---|---|---|
| btcregime_qqq | 18.14% | 1.42 | −16.36% | 2014-11-11 → 2026-10-21 |
| btcregime_sma50_only | 18.49% | 1.34 | −18.44% | 2014-11-11 → 2026-10-21 |
| btcregime_mom20_only | 17.19% | 1.20 | −21.16% | 2014-11-06 → 2026-10-21 |
| qqq_buyhold | 18.78% | 0.90 | −35.12% | 2014-11-06 → 2026-10-21 |
| spygate_qqq_spy50 | 11.56% | 0.82 | −24.26% | 2014-11-06 → 2026-10-21 |

Same-window benchmarks: SPY 13.67% / 0.82 / −33.72%; QQQ 18.71% /
0.90 / −35.12%.

**Vs the paper:** paper Sharpe 0.838 (strategy) vs 0.564 (SPY) /
0.682 (QQQ). Ours: 1.42 vs 0.82 / 0.90. **Ordering replicates**
(strategy > QQQ > SPY; MaxDD roughly halved vs QQQ buy-and-hold in
both readings); **magnitude does not** — our Sharpe is materially
higher, attributable to D2 (Yahoo vs Bitfinex BTC), D3 (close vs
8 AM-open execution) and D5 (no risk-free subtraction), NOT chased.

**Vs the recalibration ledger** (window to 2026-10-16: headline
18.17%/1.42/−16.36%; sma50 18.30%; mom20 17.22%; buyhold 18.56%;
spygate 11.46%): every mode reproduces within 0.35pp CAGR on the
extended window — the moves are the 3 extra trading days of data, not
code. The Batch A re-run of the headline on extended data was
18.14%/1.42/−16.36%; the root file reproduces it **exactly**.

## 10. Drawdown anatomy (observed, our replication)

1. **2022 crypto winter / growth bear (worst, AND the showcase):**
   peak 2021-11-19 → trough 2022-11-03, MaxDD −16.36%; full-year 2022
   −6.71% vs QQQ −33.22%. The BTC gate sat in SHY through the crash.
2. **2020 COVID V-recovery (whipsaw cost):** full-year +40.15% vs QQQ
   +45.97% — the gate exited into the crash, then the weekly cadence
   and 50-day SMA lagged the violent re-entry.
3. **2018Q4:** full-year +4.16% vs QQQ −1.85% — defensive positioning
   paid through the vol spike.
- Lesson: the risk is signal basis mismatch (BTC risk ≠ equity risk)
  and re-entry lag after V-bottoms. The paper's named residual risk —
  a crypto-specific shock driving BTC down while equities stay healthy
  — is inferred-only in our window (no clean case).

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, or data sources MUST update, in the same change: this spec
(§§2–8), the file's 7-section docstring, the CI test if any asserted
number moves, and the paper-map rows' `results_comparison` if the
validation story changes. Stale docs are worse than no docs — mark
"needs review" rather than leaving wrong numbers.
