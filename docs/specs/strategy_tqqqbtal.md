# strategy_tqqqbtal — TQQQ/BTAL Anti-Beta Pair (Algomatic 2025 + TradeQuantiX 2025)

Builder-grade implementation spec. Source of truth for the code:
`strategy_tqqqbtal.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_tqqqbtal.py`.

## 1. Source

- **Original 2-ETF rule (EXACT, fully specified):** Algomatic Trading
  Database, "Strategy #2: This Simple 2-ETF Strategy Has Outperformed
  the Nasdaq for 13 Years", published 2025-05-07.
  https://algomatictrading.substack.com/p/this-simple-2-etf-strategy-has-outperformed
  Concept sourced from @thechartist on X; backtests on
  PortfolioVisualizer, total return. Rules (verbatim): 67% BTAL +
  33% TQQQ; "once a year, first trading day of January I restore
  those weights."
- **Published numbers (verbatim, Jan 2012 – May 2025 run, headlined
  2012–2025):** annual rebalance 19.57% CAGR / 1.14 Sharpe /
  −15.72% MaxDD ("8 of 13 years beat the Nasdaq"); quarterly
  17.28% / 1.06 / −23.45%; monthly 16.24% / 1.03 / −25.09%.
  PortfolioVisualizer measures MaxDD/Sharpe on **monthly** returns —
  see §9 for the measurement-basis disclosure.
- **Re-engineered 5-ETF variant:** TradeQuantiX ("Systematic Trading
  with TradeQuantiX"), "Increasing Robustness & Smoothing Returns:
  Re-engineering The 2-ETF Trading Strategy", published 2025-06-17.
  https://www.tradequantixnewsletter.com/p/this-strategy-is-stable-during-adverse
  The post publishes **no numeric results** for this variant
  (charts are image-only); its claims are directional only.
- **Related (not built from):** BestFolio card "Carlson's Orthogonal
  Alpha (BTAL/QLD)" by Thomas Carlson (listed Sharpe 0.90,
  2026-10-22) — same BTAL-as-orthogonal-alpha sleeve idea; exact
  card rules not recovered (Pro-gated).
- **Replication status:** `tqqqbtal_annual` — **VERIFIED**
  (§9: monthly-measured 18.79% / 1.22 / −14.69% vs published
  19.57% / 1.14 / −15.72%). `tqqqbtal_tqxre` — **LABELED
  RECONSTRUCTION** (assumptions A1–A4 in §8; no published numbers
  exist to verify against).
- **Literature:** `docs/literature/web/tradequantix-tqqqbtal/`
  (`source.md` with URLs + capture date 2026-10-22 + claims; page
  copies `algomatic-2etf-page.md` and
  `tradequantix-reengineered-page.md`; full-page PDFs
  `algomatic-page.pdf` (798 KB) and `tradequantix-page.pdf`
  (2.1 MB), verified present at promotion).
- **Dedup (promotion, 2026-10-22):** grep of the repo root
  (`strategy_*.py`), `data/paper_algorithm_map.csv`, and
  `data/ensure_cache.py` for `tqqqbtal` / `BTAL` found **no**
  existing coverage — BTAL is genuinely new to the library (the
  only BTAL mentions in the repo were this strategy's sandbox file
  and its literature folder). Existing TQQQ files
  (`strategy_tqqqband.py`, `strategy_tqqquptrend.py`, dual-gate,
  9Sig, …) time leverage with trend gates; none holds a
  market-neutral anti-beta sleeve. Not a duplicate, not a parameter
  variant of an existing file.
- **Promotion:** 2026-10-22 at Maulin's direction, from the sandbox
  build. Promotion changes were plumbing only (§10).

## 2. Modes

| Mode | Rebalance | Meaning |
|---|---|---|
| `tqqqbtal_annual` | Annual (first trading day of January) | The Algomatic rule as published (headline mode, VERIFIED). 67% BTAL + 33% TQQQ, weights **drift** between rebalances (fixed shares). |
| `tqqqbtal_tqxre` | Weekly (first trading day of each calendar week) | TradeQuantiX re-engineering, LABELED RECONSTRUCTION: QLD/GLD/TLT/DBC/BTAL, inverse-60d-vol sizing, 200-day trend gate on all but BTAL. |

Registry: `TQQQBTAL_MODE_REGISTRY` in `strategy_tqqqbtal.py`,
aliased as `MODE_REGISTRY`. Modes are never collapsed: each mode
is its own row everywhere modes are displayed.

### Per-mode parameters — `tqqqbtal_annual`

| Parameter | Value |
|---|---|
| tickers.lev_nasdaq | `TQQQ` (3× Nasdaq-100) |
| tickers.antibeta | `BTAL` (AGFiQ U.S. Market Neutral Anti-Beta ETF) |
| tickers.benchmark | `QQQ` (validation comparison only; never held) |
| weights | TQQQ 0.33 / BTAL 0.67 at each rebalance, then drift (fixed shares) |
| rebalance | First trading day of each January (+ the window start); decision at that close, effective next trading day (Convention A) |
| trend / vol gates | None |
| costs | 0 bp (gross; matches the source's PortfolioVisualizer default) |

### Per-mode parameters — `tqqqbtal_tqxre`

| Parameter | Value |
|---|---|
| tickers.lev_nasdaq | `QLD` (2× Nasdaq-100 — replaces TQQQ per the article) |
| tickers.gold | `GLD` |
| tickers.bonds | `TLT` |
| tickers.commodities | `DBC` |
| tickers.antibeta | `BTAL` (always held; trend-gate exempt) |
| tickers.benchmark | `QQQ` (declared in the registry; not used by this mode's logic) |
| trend gate | Asset held only while its close > its 200-day SMA (`SMA_DAYS = 200`); BTAL exempt |
| sizing | Inverse trailing-60-trading-day volatility (`VOL_DAYS = 60`, A1) among qualifying assets, re-normalized (A2) |
| rebalance | Weekly signal on the first trading day of each calendar week (A3); weights forward-filled between signals |
| yearly reset | Subsumed by the weekly signals (A4) — no separate mechanism |
| costs | 0 bp (gross) |

## 3. Universe and ticker roles

Ticker roles are per-mode (registry `tickers` dicts, §2); the Algo
logic reads tickers from its copied config, never from a global
constant. (Implementation note: `run()` re-reads the module-level
registry entry for `self.mode` rather than the copied config —
identical for the two registered modes; a custom config passed to
`__init__` would be ignored by `run()`.) There is no cash leg in either mode: both books are
always fully invested (annual: in the two legs, drifting;
tqxre: across the qualifying sleeves, weights sum to 1.0).

## 4. Data

- `data/taa_prices.csv` — daily adjusted closes for TQQQ, QLD, GLD,
  TLT, DBC, QQQ (the union of both modes' non-BTAL tickers), loaded
  via `ensure_cache("taa_prices.csv")`. **Already registered** in
  `data/ensure_cache.py` (`"taa_prices.csv": "pull_taa_prices.py"`)
  — no new registration needed for it.
- **BTAL — live Yahoo pull (deviation D1):** BTAL is not in the
  repo panel. `_load_panel` downloads BTAL adjusted closes with
  yfinance (`yf.download("BTAL", start="2010-01-01",
  auto_adjust=True)`, first close 2011-09-13) on every `run()`.
  There is **no BTAL cache file, builder script, or
  `ensure_cache` registration**. **Coordinator / ensure_cache
  need:** none for this promotion package as built (the live pull
  is the sandbox's validated data path, preserved exactly). A
  future hardening could add a `btal_daily.csv` cache + builder +
  registration and switch `_load_panel` to it; that would be a
  data-source change requiring doc updates per the maintenance
  note, and was not done here (this package edits no shared files).
- Bad-tick cleaning (D4): Yahoo's BTAL series contains single-day
  bad prints (e.g. 2015-04-29: 12.96 vs 19.29 on both neighbors).
  `_clean_bad_ticks()` replaces any >20% daily move that mostly
  reverses the next day (`|r| > 0.20`, opposite-signed next-day
  return with `|r_next| > 0.5·|r|`) with NaN, then forward-fills;
  every removal is printed at load (1 removal on current data:
  2015-04-29).
- Panel assembly (`_load_panel(tk)`): read the needed columns of
  `taa_prices.csv`, drop duplicate index rows (first kept),
  normalize the index to `datetime64[ns]` (tz-naive), join BTAL,
  keep weekdays only (`dayofweek < 5`), replace exact 0 prices
  with NaN, forward-fill.
- `DATA_SOURCES = {"yahoo": ["BTAL"], "fmp": [], "fred": [],
  "parquet": [], "csv": ["taa_prices.csv"]}` (module level).

## 5. Signal computation — `tqqqbtal_annual`

1. Legs: daily simple returns of TQQQ and BTAL. `start` = first
   date both legs' returns are defined; the working index `idx`
   runs from `start` (2011-09-14 on current data; the equity
   series starts the next trading day, 2011-09-15).
2. Rebalance dates `rb`: the first trading day of each January in
   `idx` (`month == 1` and first index entry of its year), plus
   `idx[0]` itself if it is not already a January first day.
3. At each rebalance date `t0`, at its close: sell/buy to target
   weights TQQQ 0.33 / BTAL 0.67 of the current book value `val` —
   share counts `sh_i = val · w_i / px_i(t0)`. The new shares earn
   returns from `t0 + 1` (Convention A; no inner shift on B).
4. Between rebalances the share counts are **fixed** — the book
   drifts. Segment equity: `equity(t) = sh_TQQQ·px_TQQQ(t) +
   sh_BTAL·px_BTAL(t)` for `t` in `[t0, t1]`; segments chain on
   the shared boundary date (the new segment's value at `t1`
   equals the old segment's, by construction).
5. There is no signal beyond the calendar: no trend, momentum, or
   volatility input exists in this mode.

## 6. Signal computation — `tqqqbtal_tqxre`

Inputs on the full panel (compute-then-trim, §7): daily returns of
[QLD, GLD, TLT, DBC, BTAL]; `sma200` of [QLD, GLD, TLT, DBC];
trailing 60d standard deviation of daily returns for all five.

1. `start` = first date where returns and vol are defined for all
   five assets AND SMA200 is defined for the four risky assets
   (BTAL has no SMA — it is gate-exempt, §6 step 3 / A2)
   (2011-12-06 on current data; equity starts 2011-12-07).
   Working index `idx` runs from `start`.
   Estimator semantics: SMA200 = `rolling(200).mean()` and vol =
   `rolling(60).std()` (pandas defaults: ddof=1, full-window
   min_periods), both windows inclusive of day t.
2. Signal dates: the first trading day of each calendar week in
   `idx` (`idx` grouped by ISO week period `W`, first entry kept;
   Monday, or Tuesday after a holiday). 777 signals on current data.
3. At each signal date `t`: qualifiers = BTAL (always) plus every
   risky asset with `px(t) > sma200(t)`. Vol `v` = trailing-60d
   return std at `t`; raw weights `1/v` over qualifiers (a zero or
   NaN vol contributes 0 after the fill rule in code; if the sum
   is 0, equal weights over qualifiers); normalize to sum 1.0.
   Non-qualifiers get an **explicit 0.0** (not NaN — NaN would let
   the forward-fill carry the previous week's weight and the gate
   would never bind).
4. Daily decision weights `B`: the weekly weight frame reindexed
   to `idx` and forward-filled (first rows filled 0.0 — `idx`
   starts at the first signal date, so no pre-signal rows exist).
5. Equity: `port_r(t) = Σ_i B_i(t−1)·r_i(t)`; `equity =
   cumprod(1 + port_r)`, sliced to dates `> start`.

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel is
  ignored; `run(price_df=None)` self-loads (§4). `Algo`'s
  `prepare_panel` therefore returns the runner panel untrimmed for
  this class (base-class SELF_LOADING exemption) — and it does not
  matter, because the panel is never read.
- The strategy's own contract is **compute-then-trim on the full
  self-loaded panel**: the 200-day SMA and 60-day vol are computed
  on the complete history and only the outputs (B, X, equity) are
  sliced to start at the first fully-valid date. Trimming first
  would destroy exactly the warmup those windows consume
  (tqxre) — no weights are emitted before 2011-12-07. The annual
  mode has no indicator warmup: it starts at the first date both
  legs have a defined return.
- Output slicing (promotion plumbing, §10 item 4): B and X are
  returned from the first valid date (one head row **before** the
  equity series starts); the equity series itself is identical to
  the sandbox's. The head row is flat under shifted accounting
  (its preceding B does not exist), and it lets runner accounting
  capture the first equity day's return.

## 8. Assumptions and deviations (normative)

Labeled assumptions for the TradeQuantiX reconstruction (the post
leaves these open):

- **A1 (vol window):** inverse-volatility weights from trailing
  **60 trading days** of daily returns — our choice of the
  standard equal-risk reading of "volatility-based position
  sizing" (the post links a paywalled method article).
- **A2 (excluded-asset weight):** a trend-excluded asset's weight
  is **re-normalized among the qualifying assets** (BTAL always
  qualifies). The post does not say where the freed weight goes.
- **A3 (weekly cadence):** signals on the **first trading day of
  each calendar week**; weights carry forward and apply from the
  next trading day (Convention A).
- **A4 (yearly rebalance):** the post's built-in yearly reset is
  subsumed by the weekly updates (it only matters for tax lots);
  no separate mechanism.

Deviations, both modes:

- **D1 (BTAL history):** BTAL pulled from Yahoo (first close
  2011-09-13) instead of the repo panel — §4. The published
  2012-01 start is fully covered.
- **D2 (costs):** gross of transaction costs and taxes (the
  published PortfolioVisualizer runs include ETF expense ratios
  via total return and use PV's default 0 transaction cost —
  matched).
- **D3 (window):** headline window starts 2011-09-13 (BTAL's first
  Yahoo close); the verification slice is exactly
  2012-01-01 → 2025-12-31.
- **D4 (bad ticks):** the §4 cleaning rule; 1 print removed
  (2015-04-29).

## 9. Accounting and validation

- `X` = daily gross leg returns (`1 + pct_change`, NaN → 1.0 in
  the returned frame). Portfolio return under runner accounting:
  `Σ_i B_i(t−1)·(X_i(t) − 1)`; equity = `cumprod(1 + r)`.
- `tqqqbtal_annual`: B is the **effective drifted decision-date
  weights** (§10 item 3) — each day's post-close share-implied
  weights; January rebalance rows are exactly 0.33 / 0.67; row
  sums are 1.0. With that B, shifted accounting reproduces the
  fixed-shares drift equity **exactly** (CI test asserts < 1e-9
  relative on the equity overlap).
- Sharpe convention: the library's `compute_stats` (calendar-year
  CAGR; Sharpe = CAGR / annualized vol). A textbook mean/std daily
  Sharpe differs (tqxre: 0.82) — do not mix conventions.
- **Drawdown measurement disclosure (quote both):** the published
  −15.72% MaxDD is monthly-measured. Our annual book: **−14.69%
  monthly-measured** vs **−21.95% daily** (COVID, peak 2020-02-19
  → trough 2020-03-23; TQQQ fell −69.9% peak-to-trough while BTAL
  rose only +8.9% — the hedge fired but could not offset a ~38%
  drifted weight in a 3× sleeve; recovered by Aug 2020). 2022
  in-year daily MaxDD −17.33% (BTAL +21.7% in 2022 did its job;
  TQQQ −79.7% dominated).

**Validation** (standalone `run_validation()`, re-run on the
sandbox build and on this root build at promotion, 2026-10-22;
gross of costs; the two builds agree):

| Build / mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| Published (Algomatic, monthly basis) | 2012–2025 | 19.57% | 1.14 | −15.72% |
| `tqqqbtal_annual`, **monthly-measured** | 2012-01-02 → 2025-12-31 | **18.79%** | **1.22** | **−14.69%** |
| `tqqqbtal_annual`, daily | 2012-01-02 → 2025-12-31 | 18.97% | 1.05 | −21.95% |
| `tqqqbtal_annual`, daily, full | 2011-09-15 → 2026-10-22 | 17.82% | 0.99 | −21.95% |
| QQQ buy-hold, daily | 2012–2025 | 19.73% | 0.98 | −35.12% |
| `tqqqbtal_tqxre` (LABELED RECONSTRUCTION), daily, full | 2011-12-07 → 2026-10-22 | 8.14% | 0.84* | −14.32% |

\* Promotion re-measure note: the sandbox ledger quoted tqxre
Sharpe **0.83**; the unrounded re-measured value is **0.835**,
which rounds to 0.84 — a rounding-cusp / data-vintage drift of
0.01 with CAGR and MaxDD identical. 0.84 is the current figure.

Verdicts: `tqqqbtal_annual` — **VERIFIED** (monthly basis: CAGR
within 0.8pp, Sharpe within 0.08, MaxDD within 1.1pp of
published). `tqqqbtal_tqxre` — structural check only (no published
numbers): the 200-day gate binds where it should (QLD held 6% of
days in 2022; in Jan-2022 the gate dropped TLT at 24% held while
keeping DBC at 100%), BTAL occupancy 100%, sleeve occupancies
QLD 81.4% / GLD 58.7% / TLT 53.4% / DBC 51.5%; the variant roughly
halves the static book's daily MaxDD (−14.32% vs −21.95%) at the
cost of CAGR — the article's claimed direction, confirmed.

- Runner tax stats are not meaningful for the annual mode's
  drift book beyond the base Algo's FIFO lot accounting on the
  effective weights — disclosed, as in sibling specs.

## 10. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **Declarations:** `DATA_SOURCES` added (module level) and
   `SELF_LOADING = True` on the class; `run()` ignores the
   runner's panel. (§4, §7)
2. **Registry hygiene:** `from_registry` copies the mode dict and
   the nested `tickers` dict (`.copy()`, AGENT_PROCEDURES §2.6);
   the instance keeps the copy as `self.config` / `self.tickers`.
   The sandbox validated the mode but stored no config.
3. **Annual-mode B (runner encoding):** the sandbox returned the
   sparse January target frame forward-filled (constant
   0.33/0.67 rows) while its equity came from the fixed-shares
   drift walk — runner accounting on that B would have
   **daily-rebalanced** to 33/67, a materially different book (the
   author's own tests rank frequent rebalancing far below
   annual: monthly 16.24% vs annual 19.57% published). The root
   file returns the walk's **effective decision-date weights**
   (§9). Standalone equity is unchanged; the CI test asserts the
   accounting identity for both modes.
4. **B/X head row:** B/X are returned from the first valid date
   instead of being sliced to the equity index (§7) — one extra
   flat row so shifted accounting captures the first day's
   return. `run_validation` slices B to the equity index for its
   occupancy prints, so its printed output matches the sandbox's.
5. **Paths/docs:** `REPO_ROOT` is one level (root file) instead of
   three (sandbox); the canonical MAINTENANCE NOTE wording (copied
   from `strategy_finlabmombreadth.py`) replaces the sandbox's
   shorthand note; the literature line corrects the sandbox
   docstring (full-page PDFs were captured after the sandbox
   build and are present — §1); `run_validation` additionally
   prints the monthly-measured 2012–2025 triple (display only).
6. **Nothing else:** the 67/33 split, the January-first-trading-day
   rule, fixed-shares drift, the weekly cadence, SMA200 gate,
   60d inverse-vol sizing, re-normalization, the bad-tick rule,
   data sources, and 0 bp accounting are the sandbox logic,
   verbatim in effect.

## 11. Pseudocode

```
LOAD: px = taa_prices.csv[TQQQ,QLD,GLD,TLT,DBC,QQQ] (ensure_cache)
      + BTAL (Yahoo adj close, bad ticks cleaned, D4); weekdays; ffill

MODE tqqqbtal_annual:
  rb = {first trading day of each January} ∪ {first valid date}
  val = 1
  for each segment [t0, next rb or end]:
      sh_TQQQ = val·0.33/px_TQQQ(t0);  sh_BTAL = val·0.67/px_BTAL(t0)
      equity(t) = sh_TQQQ·px_TQQQ(t) + sh_BTAL·px_BTAL(t)   # shares fixed
      B(t) = share-implied weights at close t               # §9 encoding
      val = equity(segment end)

MODE tqqqbtal_tqxre:                       # LABELED RECONSTRUCTION
  sma = SMA200(px);  vol = std(daily rets, 60d)
  start = first date rets+sma+vol all defined
  for each signal t (first trading day of each week, t ≥ start):
      qual = {BTAL} ∪ {a in QLD,GLD,TLT,DBC : px_a(t) > sma_a(t)}
      w = normalize(1/vol(t) over qual);  non-qualifiers = 0.0
      B(t) = w
  B = B forward-filled daily
  equity = cumprod(1 + Σ B(t−1)·r(t))

# B is decision-date in both modes; the runner applies the single
# Convention-A shift. No inner shift anywhere in this file.
```
