# strategy_cashtrigger — Cash Trigger (David Alan Carter, via BestFolio 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_cashtrigger.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_cashtrigger.py`.

## 1. Source

- **Site / author:** BestFolio Research (practitioner source; the
  strategy is David Alan Carter's), "Seven Leveraged Tactical
  Strategies: How They Work, What Breaks Them", §7.
  https://bestfolio.app/blog/leveraged-tactical-strategies-release
  Published 2026-05-22; corrected through 2026-10-22; captured
  2026-10-22. Literature copy: `docs/literature/web/bestfolio-seven-leveraged/`
  (`source.md` + `paper-page.md`; no full-page PDF — no PDF toolchain
  in the capture environment, per the folder's `source.md`).
- **Rule, verbatim from the post:** "When SPY is above its 200-day
  SMA, hold 100% SPY. When SPY is below, rotate to the bond ETF with
  the best 3-month return from TLT, JNK, MUB, SHY. Monthly rebalance."
- **Published claims (1987–2026):** 11.71% CAGR / 0.76 Sharpe
  (monthly, above cash) / −26.26% MaxDD / 1.21 Sortino / 0.45 Calmar.
  Gross of taxes, distributions reinvested; no cost assumption.
- **Replication status:** VALIDATED. Our real-ETF window
  (2008-04-01 → 2026-10-22) gives 12.10% / 0.77 (daily, rf=0) /
  −23.76% vs published 11.71% / 0.76 / −26.26% on 1987–2026. The
  windows differ unavoidably (§7): the published start predates
  every leg ETF, so BestFolio's early history runs on index/simulated
  series we do not replicate.
- **Dedup (checked 2026-10-22):** no root strategy implements this
  source/rule. `strategy_carter12.py` is a different Carter source
  (the 2017 book "The 12% Solution": 60/40 two-sleeve rotation; its
  "cash trigger" is an all-four-equity-momentums-negative condition
  parking the equity sleeve in SHY; bond sleeve is TLT/JNK only).
  `strategy_200dmadefense.py` shares the SPY > 200d SMA monthly gate
  but is original research and its adaptive mode rotates
  TLT/GLD/BIL/USMV by 63-trading-day momentum — different source,
  different defensive menu (no JNK, no MUB), different momentum
  measure. A similar gate is not the same rule.
- **Promotion:** 2026-10-22 at Maulin's direction
  (promote-genuinely-work set). Promotion changes vs the sandbox are
  plumbing only (§8). No rule, threshold, universe, or cadence change.

## 2. Modes

Registry: `CASHTRIGGER_MODE_REGISTRY` in `strategy_cashtrigger.py`,
aliased as `MODE_REGISTRY`. Two modes; each is its own row everywhere
(mode-row rule — never collapsed).

| Mode | Defense when SPY < SMA200 | Meaning |
|---|---|---|
| `cashtrigger_standard` | 100% best-3m bond of TLT/JNK/MUB/SHY | The published rule (headline mode). |
| `cashtrigger_shy_defense` | 100% SHY always | Control (not in the source): isolates the bond rotation's value. Standard − control = +1.48pp CAGR at equal Sharpe on our window. |

### Per-mode parameters — `cashtrigger_standard`

| Parameter | Value |
|---|---|
| `defense` | `"rotate"` |
| `tickers.equity` | SPY |
| `tickers.bond_tlt` | TLT |
| `tickers.bond_jnk` | JNK |
| `tickers.bond_mub` | MUB |
| `tickers.bond_shy` | SHY |
| gate | SPY month-end close ≥ SMA200(SPY, daily closes) → 100% SPY; strictly below → defense |
| `SMA_DAYS` | 200 (daily closes, `rolling(200).mean()`, sampled at month-ends) |
| `MOM_MONTHS` | 3 (month-end closes, 3 month-ends apart) |
| defensive pick | `argmax` of 3m returns over [TLT, JNK, MUB, SHY] (that order breaks ties) |
| rebalance | monthly, last trading day of the month |
| weights | exactly one ticker at 1.0, all others 0 |
| costs | 0 bp (gross, matching the source) |
| `min_history_days` | 201 (= `SMA_DAYS + 1`, class init) |

### Per-mode parameters — `cashtrigger_shy_defense`

Identical to `cashtrigger_standard` in every parameter above except:

| Parameter | Value |
|---|---|
| `defense` | `"shy"` — when the gate fails, hold `tickers.bond_shy` (SHY) at 1.0; the 3m bond momentum is still required to be valid for a signal month (same `valid` mask), but its ranking is not used |

Both modes share the same tickers dict values, gate, warmup validity
mask, rebalance calendar, and accounting; only the defensive
selection differs.

## 3. Universe and ticker roles

Exactly five tickers, roles per-mode (identical in both modes):

| Role | Ticker | Kind |
|---|---|---|
| `equity` | SPY | risk-on holding + gate instrument |
| `bond_tlt` | TLT | defensive candidate — long Treasuries |
| `bond_jnk` | JNK | defensive candidate — high-yield credit |
| `bond_mub` | MUB | defensive candidate — municipal bonds |
| `bond_shy` | SHY | defensive candidate — 1–3y Treasuries / bills proxy; also the control mode's fixed defense |

`required_tickers()` returns `[SPY, TLT, JNK, MUB, SHY]` (published
order). Logic reads tickers from `self.tickers` (from the mode's
registry dict); no ticker literals in the signal code beyond the
registry.

## 4. Data

- `data/taa_prices.csv` — daily Yahoo adjusted closes (total return).
  Builder `data/pull_taa_prices.py`, **already registered** in
  `data/ensure_cache.py` (`"taa_prices.csv": "pull_taa_prices.py"`).
  The strategy calls `ensure_cache("taa_prices.csv")` in its
  standalone loader. **No new ensure_cache registration is required.**
- `DATA_SOURCES = {"yahoo": ["JNK", "MUB", "SHY", "SPY", "TLT"],
  "fmp": [], "fred": [], "parquet": [], "csv": ["taa_prices.csv"]}`.
- Panel cleaning (applied identically to the standalone load and to
  a runner-supplied panel): restrict to the five universe columns
  (a missing column raises `ValueError`); index → `datetime64[ns]`,
  de-duplicated (first kept), sorted; zeros → NaN, then forward-fill
  (holiday NaNs accrue the true multi-day move on the next trading
  day); leading pre-inception NaNs preserved.

## 5. Signal computation (per month-end T)

Inputs: daily closes `px` (full history, §7); month-end dates
`me_dates = trading_calendar.last_trading_days(px.index)` — the last
date present in the index for each calendar month (never a calendar
month-end label); `me = px.loc[me_dates]`.

1. **Gate series:** `sma200 = px[SPY].rolling(200).mean()`, sampled
   at `me_dates`.
2. **Bond momentum:** `mom3 = me[[TLT, JNK, MUB, SHY]] /
   me[[TLT, JNK, MUB, SHY]].shift(3) − 1` (month-end closes, 3
   month-ends apart).
3. **Validity mask:** a month T is a signal month iff `sma200[T]` is
   not NaN AND all four `mom3[T]` are not NaN AND all four bond
   closes at T are not NaN. Non-valid months emit **no** weights
   (no zero-filling through warmup).
4. **Decision at valid T:**
   - if `me[SPY][T] >= sma200[T]` → SPY = 1.0 (equality stays in SPY;
     the published trigger is "below");
   - else if mode defense is `"shy"` → SHY = 1.0;
   - else → `argmax mom3[T]` over [TLT, JNK, MUB, SHY] = 1.0
     (`idxmax`: first in that order wins an exact tie).
5. Monthly weights frame `B_m`: index = valid month-ends only,
   columns = `[SPY, TLT, JNK, MUB, SHY]`, every row sums to 1.0 with
   exactly one 1.0.

Observed on current data: 224 signal months, first 2008-03-31;
defensive (SPY not held) in 50 of 224; standard-mode defensive picks
TLT 24 / SHY 16 / JNK 5 / MUB 5.

## 6. Portfolio construction, execution, accounting

- **Daily weights B:** `B_m` forward-filled onto the daily index
  starting at the first signal date (2008-03-31). B is
  **decision-date aligned** (Convention A): the row at T is the
  decision made at T's close. **No inner `.shift(1)` anywhere.**
- **X:** daily price relatives of the five tickers,
  `px.pct_change() + 1`, first row filled 1.0, sliced to start at the
  first signal date (same slice as B).
- **Execution / returns:** the runner (and the standalone
  validation) apply the single lag: portfolio return at t =
  `Σ_i B[i, t−1] · (X[i, t] − 1)`; positions decided at a month-end
  close earn returns from the next trading day. Equity =
  `cumprod(1 + port)`.
- **Standalone reporting slice:** the validation equity is sliced to
  dates **after** the first signal date (the first signal day's
  accounting return is 0), giving the reported window
  2008-04-01 → 2026-10-22, n = 6105 — exactly the sandbox build's
  slice and numbers.
- **Costs:** 0 bp; no tax modeling in the standalone validation
  (runner tax stats are computed by the base framework as usual).
- **Stats convention (standalone):** CAGR by calendar years
  (`(end/start days)/365.25`), Sharpe = mean/std of daily equity
  returns × √252, rf = 0. The library runner's `compute_stats`
  convention differs (Sharpe = CAGR/vol); equities are identical.

## 7. Panel contract / warmup

- **Panel contract: FULL UNTRIMMED panel (compute-then-trim).**
  `CashTrigger.prepare_panel()` returns the runner panel unchanged.
  Why: the gate's 200-day SMA is computed on SPY's full daily
  history, most of which predates the youngest defensive legs
  (JNK incepted Dec 2007, MUB Sep 2007). The default common-valid
  trim (first date all five tickers are valid, late 2007) applied
  *before* the SMA would consume the SMA's warmup inside the trimmed
  panel and delay the first valid signal from 2008-03-31 to roughly
  Sep 2008, silently shortening the track record. Computing on the
  full panel and trimming only the output (B/X start at the first
  valid signal) preserves the sandbox track record exactly.
- **Warmup / first signal:** the validity mask (§5 step 3) binds:
  SMA200 needs 200 daily SPY closes; `mom3` needs four month-end
  closes for each bond including JNK/MUB. First valid signal:
  **2008-03-31**; first held day: 2008-04-01. No weights are emitted
  before the first valid signal.

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **Runner contract:** sandbox `run()` returning a custom
   `CashTriggerResults(B, X, equity, monthly_B)` dataclass →
   root `run_daily_direct(prices_daily, initial_wealth=1.0)`
   returning `AlgoResult(X, B, initial_wealth)`, plus
   `run(S, ...)` delegating to it (Carter12/TQQQUptrend pattern).
   The monthly weights are stored on the instance as `_monthly_B`
   for diagnostics/tests. B/X now start at the first signal date
   (one flat accounting day) instead of the sandbox's B/X slice —
   the validation equity slice (§6) makes the reported numbers
   identical.
2. **Registry hygiene:** `from_registry` copies the mode dict and
   the nested `tickers` dict (`.copy()`); the sandbox aliased the
   registry entry. The instance keeps a copied `self.config` and a
   copied `self.tickers`.
3. **Declarations:** `DATA_SOURCES` added; `PRICE_TYPE = "absolute"`;
   `required_tickers()` added; `prepare_panel()` override added (§7).
4. **Data load:** sandbox read `taa_prices.csv` via `ensure_cache`
   in its loader — retained verbatim (same cleaning, factored into
   `_clean_panel` so a runner-supplied panel gets identical
   treatment). No new cache or builder: `taa_prices.csv` was
   already registered.
5. **Nothing else:** the gate formula, the SMA window, the 3-month
   month-end momentum, the defensive menu and order, the equality
   and tie rules, the validity mask, the monthly cadence on last
   trading days (`last_trading_days`, as in the sandbox), and the
   0 bp accounting are the sandbox logic, preserved exactly.

## 9. Validation

Sandbox standalone re-run 2026-10-22 (before promotion) and root
standalone (`python3 strategy_cashtrigger.py`) 2026-10-22 — identical
numbers, both modes:

| Build | Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| Sandbox | `cashtrigger_standard` | 2008-04-01 → 2026-10-22 | 12.10% | 0.77 | −23.76% |
| Root | `cashtrigger_standard` | 2008-04-01 → 2026-10-22 | 12.10% | 0.77 | −23.76% |
| Sandbox | `cashtrigger_shy_defense` | 2008-04-01 → 2026-10-22 | 10.62% | 0.78 | −24.85% |
| Root | `cashtrigger_shy_defense` | 2008-04-01 → 2026-10-22 | 10.62% | 0.78 | −24.85% |
| — | SPY buy-hold (same window) | 2008-04-01 → 2026-10-22 | 11.80% | 0.58 | −51.48% |
| Published (BestFolio) | Cash Trigger | 1987–2026 | 11.71% | 0.76 (monthly) | −26.26% |

Standard mode: MaxDD episode peak 2022-01-03 → trough 2022-12-28;
224 signal months, 50 defensive (TLT 24 / SHY 16 / JNK 5 / MUB 5).
Verdict: **VALIDATED** — levels and mechanism replicate; the residual
gap vs published is window composition (our window misses 1987–2007,
including two gate-favorable bears, and starts mid-GFC), not rule
error. The rotation is worth +1.48pp CAGR over the SHY-parking
control at equal Sharpe on this window.

CI test: `tests/test_cashtrigger.py` (construction, declarations,
invariants, validated-number bounds, determinism).

## 10. Drawdown anatomy (observed, our window)

- **2022 joint stock/bond bear (worst):** −23.76%, peak 2022-01-03 →
  trough 2022-12-28. A grind of gate whipsaws (SPY re-entered for Apr
  and Dec 2022 on bear-market rallies over the falling SMA) plus one
  JNK month (Mar 2022). The rotation mostly worked (SHY won 6 of 10
  defensive signals in 2022); the gate, not the bond menu, is the risk
  in a joint bear.
- **COVID crash:** −18.50%, peak 2020-02-19 → trough 2020-03-18.
  Pure gate lag: SPY held into the fastest crash on record, exit at
  the March month-end near the bottom. The 200d gate is a bear
  filter, not a crash filter.
- **GFC (the designed win):** Apr 2008 → Jun 2009 the strategy
  returned +4.46% while SPY buy-hold lost roughly half its value
  peak-to-trough; defensive for all 14 months, TLT through
  Sep 2008–Jan 2009, SHY in Oct 2008.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, or data sources MUST update, in the same change: this spec
(§§2–8), the file's 7-section docstring, the CI test if any asserted
number moves, and the paper-map rows if the validation story
changes. Stale docs are worse than no docs — mark "needs review"
rather than leaving wrong numbers.
