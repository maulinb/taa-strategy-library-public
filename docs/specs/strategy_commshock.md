# strategy_commshock — Commodity Portfolio Strategy for a Potential 2026 Inflationary and Supply Shock Regime (Quantpedia, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_commshock.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_commshock.py`.

## 1. Source

- **Site / author:** Quantpedia, "Commodity Portfolio Strategy for a
  Potential 2026 Inflationary and Supply Shock Regime", published
  29-Apr-2026.
- **URL:** https://quantpedia.com/commodity-portfolio-strategy-for-a-potential-2026-inflationary-and-supply-shock-regime/
- **Replication status:** RULE REPLICATION of a practitioner article
  with full methodology in text; the article's performance tables are
  IMAGE-ONLY (no text figures), so validation is STRUCTURAL, not
  numeric (§9). The article's two checkable claims: (1) the 12-month
  lookback "consistently emerges as the most robust parameter";
  (2) "volatility-targeted momentum delivers the strongest
  risk-adjusted results".
- **Promotion:** 2026-10-22 at Maulin's direction, from the sandbox
  build (Oct 20 sweep; recalibration ledger 2026-10-22: VALIDATED
  structural). Promotion changes were plumbing only — data location +
  ensure_cache, per-mode tickers dicts, SELF_LOADING/DATA_SOURCES,
  datetime64[ns] normalization, from_registry .copy(), and ONE
  convention fix with numeric consequences: month-end labels moved
  from calendar month-ends to last trading days (§5, §9). No rule
  changes.
- **Fold (2026-11-11, at Maulin's direction):** the held-out
  `strategy_qpcommport.py` (same article, same universe) was NOT
  promoted as a whole — its comm_ew / comm_top3 / comm_top4 duplicate
  this file's eq / mom12_top3 / mom12_top4. Only its two genuinely new
  modes were folded in with their exact qpcommport rules:
  `comm_ma24` (MA filter) and `comm_top2_voltarg` (252-day
  vol-targeted Top-2). Their published numbers were transcribed from
  the article's image-only tables in the qpcommport build brief
  (VT-Top2 8.68%/0.90/−11.85%; MA24 11.41%/0.63/−28.74%) and verified
  on the matched window (§9); the full-history numbers are far lower
  — the window caveat in §9 applies to the folded modes and must not
  be dropped.

## 2. Modes

Registry: `COMMSHOCK_MODE_REGISTRY` in `strategy_commshock.py`, aliased
as `MODE_REGISTRY`. Six modes — each is its own row everywhere.

| Mode | Variant | Breadth | Vol targeting | Meaning |
|---|---|---|---|---|
| `commshock_eq` | eq | 10 | No | Equal-weight baseline: 10% in each of the 10 ETFs, monthly rebalance (the article's control). |
| `commshock_mom12_top3` | mom | 3 | No | 12M cross-sectional momentum, top 3, equal-weighted. |
| `commshock_mom12_top4` | mom | 4 | No | 12M cross-sectional momentum, top 4, equal-weighted. |
| `commshock_mom12_voltarget_top3` | mom | 3 | Yes (10% per-ETF, 63-day vol, renormalized) | 12M momentum top 3, sized ∝ 0.10/σ63 and renormalized — the article's strongest variant; the headline mode. |
| `comm_ma24` | ma | 10 max | No | MA filter: hold ETFs above their 24-month SMA, equal-weighted; all cash when none pass (folded 2026-11-11). |
| `comm_top2_voltarg` | voltarg252 | 2 | Yes (10% per-ETF, 252-day vol, NOT renormalized) | 12M momentum top 2 on vol-scaled returns, weight (1/2)·scale_i, residual in cash (folded 2026-11-11). |

### Per-mode parameters — `commshock_eq`

| Parameter | Value |
|---|---|
| variant | `eq` |
| breadth | 10 (all names) |
| voltarget | False |
| mom_lookback | 12 month-end bars (252 trading days; gates the start only — the eq weights do not use momentum) |
| vol_lookback_days | 63 (gates the start via the shared validity mask, §7; not used in sizing) |
| vol_target | n/a |
| rebalance | Monthly, at month-end close |
| costs | 0 bp |
| tickers.universe | CANE CPER CORN GLD PALL PPLT SLV SOYB USO WHEAT |

### Per-mode parameters — `commshock_mom12_top3`

| Parameter | Value |
|---|---|
| variant | `mom` |
| breadth | 3 |
| voltarget | False |
| mom_lookback | 12 month-end bars (`me(T)/me(T−12) − 1`) |
| vol_lookback_days | 63 (validity mask only) |
| sizing | Equal weight `1/3` per selected name |
| rebalance | Monthly, at month-end close |
| costs | 0 bp |
| tickers.universe | CANE CPER CORN GLD PALL PPLT SLV SOYB USO WHEAT |

### Per-mode parameters — `commshock_mom12_top4`

| Parameter | Value |
|---|---|
| variant | `mom` |
| breadth | 4 |
| voltarget | False |
| mom_lookback | 12 month-end bars (`me(T)/me(T−12) − 1`) |
| vol_lookback_days | 63 (validity mask only) |
| sizing | Equal weight `1/4` per selected name |
| rebalance | Monthly, at month-end close |
| costs | 0 bp |
| tickers.universe | CANE CPER CORN GLD PALL PPLT SLV SOYB USO WHEAT |

### Per-mode parameters — `commshock_mom12_voltarget_top3`

| Parameter | Value |
|---|---|
| variant | `mom` |
| breadth | 3 |
| voltarget | True |
| mom_lookback | 12 month-end bars (`me(T)/me(T−12) − 1`) |
| vol_lookback_days | 63 trading days, annualized (×√252) |
| vol_target | 0.10 per ETF |
| sizing | `w_i = (0.10/σ_i) / Σ_j (0.10/σ_j)` over the 3 selected names (renormalized to fully invested) |
| rebalance | Monthly, at month-end close |
| costs | 0 bp |
| tickers.universe | CANE CPER CORN GLD PALL PPLT SLV SOYB USO WHEAT |

### Per-mode parameters — `comm_ma24` (folded 2026-11-11, qpcommport rule verbatim)

| Parameter | Value |
|---|---|
| variant | `ma` |
| breadth | 10 max (holders vary 0–10; `breadth` is the cap, not a fixed count) |
| voltarget | False |
| ma_months | 24 |
| ma_window | 504 trading days (`24 × 21`) SMA of daily closes, sampled at month-ends |
| sizing | Equal weight `1/N` per name above its SMA (`N` = number passing); all cash at 0% when none pass |
| rebalance | Monthly, at month-end close |
| costs | 0 bp |
| tickers.universe | CANE CPER CORN GLD PALL PPLT SLV SOYB USO WHEAT |

### Per-mode parameters — `comm_top2_voltarg` (folded 2026-11-11, qpcommport rule verbatim)

| Parameter | Value |
|---|---|
| variant | `voltarg252` |
| breadth | 2 |
| voltarget | True |
| mom_lookback | 12 month-end bars on the vol-scaled series (`px_scaled(T)/px_scaled(T−12) − 1`) |
| vol_lookback_days | 252 trading days, annualized (×√252) — NOT the 63-day window of `commshock_mom12_voltarget_top3` |
| vol_target | 0.10 per ETF |
| scale | `scale_i = 0.10 / σ252_i`, fixed at month-end, applied to the next month's daily returns |
| sizing | `w_i = (1/2) · scale_i` per selected name; residual sits in cash at 0% — NOT renormalized to fully invested |
| rebalance | Monthly, at month-end close |
| costs | 0 bp |
| tickers.universe | CANE CPER CORN GLD PALL PPLT SLV SOYB USO WHEAT |

Shared constants (module level): `MOM_LOOKBACK_DAYS = 252` (constructor
min-history hint only; the signal path enforces the real windows),
`VOL_LOOKBACK_DAYS = 63`, `VOL_TARGET = 0.10`,
`TRADING_DAYS_PER_MONTH = 21`, `VOL_LOOKBACK_DAYS_252 = 252`.

## 3. Universe and ticker roles

Fixed 10-name single-commodity ETF universe (per-mode
`tickers = {"universe": [...]}` in the registry; per-algorithm
ticker-role convention). Fixed column order matters for rank
tie-breaking (§5).

| Column | Live ticker | Commodity |
|---|---|---|
| CANE | CANE | Sugar |
| CPER | CPER | Copper |
| CORN | CORN | Corn |
| GLD | GLD | Gold |
| PALL | PALL | Palladium |
| PPLT | PPLT | Platinum |
| SLV | SLV | Silver |
| SOYB | SOYB | Soybeans |
| USO | USO | Oil (WTI) |
| WHEAT | **WEAT** | Wheat |

The article names the wheat ETF "WHEAT"; the live fund is WEAT
(Teucrium Wheat Fund). The panel column and the cache filename keep the
article's key (`WHEAT`, `commshock_WHEAT_daily.csv`); the CSV's inner
Ticker header is WEAT and the loader matches on the Price level only
(§4). There is NO cash ticker: uninvested weight is impossible in the
four original modes after the start (every one is fully invested at
every signal date, §5) — a 0-weight row can only arise from an empty
leader set, which cannot occur when the validity mask passes (ranking
10 valid names always yields a top-M). The two FOLDED modes CAN hold
cash: `comm_ma24` goes fully to cash when no name is above its SMA24
(6.5% of days), and `comm_top2_voltarg` is partially in cash by
construction (mean invested weight 0.44, max 0.75) — the residual sits
in cash at 0% and is never re-levered.

The universe is NOT point-in-time: it is the article's 2026 list of 10
funds applied back over their lives. Names enter the panel at their
inceptions (CANE/SOYB/WEAT 2011-09-19, CPER 2011-11-15, CORN
2010-06-09, PALL/PPLT 2010-01-08, GLD/SLV/USO earlier), and because the
validity mask requires ALL 10 valid at a signal date (§5), the
effective start is set by the last inception + warmup (§7). This is
the article's own construction, labeled, not fixed.

## 4. Data

- One Yahoo daily frame per ticker: `data/commshock_<KEY>_daily.csv`
  (KEY = panel column name; the WHEAT file holds WEAT), read with
  `header=[0,1]` (Price/Ticker multiindex header as yfinance writes
  it); **Adj Close** used (Close fallback if the Adj Close level is
  absent).
- **Builder status (DONE on the promotion commit):** the strategy calls
  `ensure_cache("commshock_<KEY>_daily.csv")` per ticker at load. The
  10 files currently in `data/` are the validated sandbox copies
  (identical bytes to `research/sandbox/data/commshock_<KEY>_daily.csv`;
  `data/*.csv` is gitignored), so ensure_cache returns them as-is.
  For fresh-clone regenerability the coordinator added the builder
  `data/pull_commshock_inputs.py` (model: `data/pull_techrot_inputs.py`;
  yfinance, `start="2008-01-01"` — the earliest cache begins
  2008-01-02 — tickers CANE CPER CORN GLD PALL PPLT SLV SOYB USO WEAT,
  with WEAT saved as `commshock_WHEAT_daily.csv`; idempotent, fails
  loudly on empty downloads) and 10 registrations in
  `data/ensure_cache.py` mapping each `commshock_<KEY>_daily.csv` to
  it. `data/taa_prices.csv` is NOT an equivalent source:
  it lacks CANE, CPER, PALL, PPLT, SOYB and WEAT.
- Panel assembly (`_load_prices`): per-ticker Adj Close series combined
  on the union of dates, sorted, de-duplicated (first kept), zeros →
  NaN then forward-filled, weekends dropped, index normalized to
  `datetime64[ns]`. Forward-fill applies only after a name's first
  observation (the combined frame's leading NaNs are preserved by the
  per-name series start; the validity mask in §5 keeps pre-inception
  months out of the track record).

## 5. Signal pipeline (per month-end T, closes only)

Month-end bars: `me = trading_calendar.month_end(prices, "last")` —
the last available close of each calendar month, LABELED with the last
trading day of that month. (The sandbox used `resample("ME").last()`
calendar labels; the values are identical but the labels are not —
§9 documents the consequence. Do not revert to calendar labels.)

For each month-end T:

1. **Momentum:** `mom_i(T) = me_i(T) / me_i(T−12) − 1` — the 12-month
   total return over month-end closes (12 row shift on the monthly
   frame, NOT a 252-day daily shift; the two coincide only
   approximately).
2. **Volatility:** `σ_i(T)` = std of daily returns over the trailing 63
   trading days ending at T (`rolling(63, min_periods=63).std() ×
   √252` on the daily panel), sampled at T by reindexing on the
   month-end (trading-day) labels.
3. **Validity mask:** T is a signal date iff `mom`, `σ`, and `me` are
   non-NaN for ALL 10 names at T. No partial-window warmup.
4. **Selection:**
   - `commshock_eq`: all 10 names, weight 0.10 each (steps 1–2 gate
     the date only).
   - Momentum modes: rank all 10 by `mom_i(T)` descending
     (`rank(ascending=False, method="first")` — ties broken by column
     order, §3); leaders = names with rank ≤ breadth.
   - There is NO absolute trend filter / SMA veto in any mode (the
     article's distinguishing choice vs strategy_commdualmom).
5. **Sizing:**
   - eq / plain momentum: `1/breadth` per selected name (eq: 1/10).
   - Vol-targeted: over the selected 3, `raw_i = 0.10 / max(σ_i,
     1e-6)`, then `w_i = raw_i / Σ raw` — i.e. inverse-vol weights
     renormalized to sum to 1. LABELED INTERPRETATION: the article
     says positions are "scaled to a 10% volatility target before
     12-month momentum ranking + selection"; the code ranks on raw
     12M returns first, then applies vol sizing to the SELECTED names
     only (ranking is unaffected by the scaling in this reading, since
     the scale is per-name and the article's selection is by momentum
     rank). The 63-day vol window is also labeled — the article does
     not state it.
6. **Execution timing (Convention A):** the weights decided at the
   month-end close T are recorded in B at date T (decision-date
   aligned, NO inner shift) and earn returns from T+1 via the
   runner's/accounting `B.shift(1)`.

**Folded modes (2026-11-11, qpcommport rules verbatim — separate
branches in `run()`, with their own validity masks):**

- `comm_ma24`: `SMA24_i(T)` = trailing 504-trading-day mean of daily
  closes, sampled at month-ends. T is a signal date iff `SMA24` and
  `me` are non-NaN for ALL 10 names. Holders = names with
  `me_i(T) > SMA24_i(T)`; weight `1/N` each (`N` = number of holders);
  all cash at 0% when `N = 0`. No momentum ranking, no vol targeting.
  (A 24-month SMA on month-end closes was tested in the qpcommport
  build — identical to 0.2pp, not load-bearing.)
- `comm_top2_voltarg`: `σ252_i(T)` = std of daily returns over the
  trailing 252 trading days ending at T (×√252), sampled at month-ends;
  `scale_i(T) = 0.10 / σ252_i(T)`, fixed at month-end and forward-filled
  to daily bars for the next month's returns. The vol-scaled price index
  is the cumulative product of scaled daily returns; `roc12_scaled(T)`
  is its 12-month-end-bar return. T is a signal date iff
  `roc12_scaled`, `scale`, and `me` are non-NaN for ALL 10 names.
  Rank all 10 by `roc12_scaled(T)` descending (`method="first"`);
  leaders = top 2; weight `(1/2) · scale_i(T)` each; residual in cash
  at 0% — the portfolio is NOT re-levered. This is deliberately
  different from `commshock_mom12_voltarget_top3` (63-day vol, raw
  momentum ranking, renormalized to fully invested) — see §2.

**Daily expansion:** monthly decision weights are forward-filled onto
the daily index (`monthly_w.reindex(daily_index, method="ffill")`), so
each trading day inherits the most recent month-end decision. The
result is sliced to start at the first valid signal date (§7); no
weights exist before it (no zero-filling through warmup).

## 6. Accounting

- `X` = gross daily price relatives per name (`pct_change + 1`, NaN →
  1.0). Portfolio daily return `Σ_i B_{i,t−1} (X_{i,t} − 1)`; equity =
  cumprod(1 + return), starting at 1.0 on the first signal date.
- All modes return the REAL B/X (no synthetic encoding, no cost modes —
  every mode is 0 bp). Runner accounting
  `(B.shift(1)·(X−1)).sum(1)` reproduces the standalone equity exactly
  (max relative deviation 0.0; asserted in the CI test).
- Stats convention (standalone `__main__` and this spec): CAGR =
  `equity_end^(252/n_days) − 1`; Sharpe = mean/std of daily equity
  returns × √252 (sample std); MaxDD = min(equity/cummax − 1).

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel is ignored;
  prices self-load via ensure_cache (DATA_SOURCES lists the 10 CSVs).
  `Algo.prepare_panel` therefore returns the runner's panel untrimmed
  for this class, which is moot — the strategy builds its own panel.
- Warmup (compute-then-slice, on the FULL daily panel from 2008-01-02):
  a signal date needs (a) all 10 names trading (binds at CPER's
  2011-11-15 inception in practice — the mask needs joint validity),
  (b) 13 month-end bars for the 12-month momentum, (c) 63 daily returns
  for σ. The first date satisfying all three is **2012-11-30**; B and
  equity are sliced from it (`B.loc[first_valid:]`). Track record:
  2012-11-30 → 2026-10-20, n = 3492 trading days, 168 signal months,
  invested 100% of days in every original mode.
- Folded modes have their own warmups (own validity masks, §5):
  `comm_ma24` needs 504 daily closes for the SMA24 — first signal
  **2013-11-29**, n = 3241 trading days, invested 93.5% of days.
  `comm_top2_voltarg` needs 252 daily returns for σ252 plus 12
  month-end bars of the vol-scaled series — first signal **2012-11-30**,
  n = 3492 trading days (same start as the original modes; the scaled
  series starts at the first price date, 2008-01-02).

## 8. Runner interaction

- Discovery: `CommShock.from_registry(mode)` for the 6 registry modes;
  `from_registry` copies the registry entry (`.copy()` on the entry and
  on its nested `tickers` dict) before constructing — the registry is
  never mutated.
- Declare-then-use: module-level `DATA_SOURCES` with the 10 CSVs under
  `"csv"` and empty yahoo/fmp/fred/parquet lists; `SELF_LOADING = True`
  exempts the strategy from panel-ticker discovery (the runner supplies
  its SPY placeholder panel, which `run()` ignores — `run(price_df)`
  never reads its argument).
- Tax stats: computed by the runner on the real B, as for any
  long-only monthly strategy; nothing synthetic to disclose.

## 9. Validation

Article numbers: NONE available (tables are image-only). Validation is
structural, against the article's two claims (§1).

**Root run 2026-10-22** (standalone `__main__`, current caches,
2012-11-30 → 2026-10-20, n = 3492d, 0 bp):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `commshock_eq` | 1.82% | 0.20 | −49.91% |
| `commshock_mom12_top3` | 5.42% | 0.35 | −44.19% |
| `commshock_mom12_top4` | 4.16% | 0.30 | −50.83% |
| `commshock_mom12_voltarget_top3` | 5.29% | 0.36 | −42.12% |

**Folded modes, fold verification 2026-11-11** (same caches, same
conventions; `comm_ma24` 2013-11-29 → 2026-10-20, n = 3241d;
`comm_top2_voltarg` 2012-11-30 → 2026-10-20, n = 3492d):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `comm_ma24` | 7.92% | 0.49 | −30.81% |
| `comm_top2_voltarg` | 5.16% | 0.61 | −22.93% |

Matched-window verification for the folded modes (qpcommport build,
2026-10-27; window scan best fit 2015-10-31 → 2026-02-27, consistent
with Quantpedia's 10-year tool default; ours vs published, CAR / vol /
Sharpe / MaxDD): `comm_top2_voltarg` 8.32% / 9.42% / 0.89 / −11.84%
vs 8.68% / 9.68% / 0.90 / −11.85% (all within 0.4pp / 0.01);
`comm_ma24` 11.39% / 19.82% / 0.64 / −30.81% vs 11.41% / 18.20% /
0.63 / −28.74% (CAR/Sharpe exact, vol +1.6pp, MaxDD −2.1pp).
Verdict: REPLICATION VERIFIED on the matched window. Residual gaps
are consistent with EODHD-vs-Yahoo closes and exact start-date
differences.

**Window-sensitivity flag for the folded modes (do not remove):** the
published numbers are window-dependent. The same rules over the FULL
available history earn far less (table above: 7.92%/5.16% vs published
11.41%/8.68%). The article's window excludes the 2012–2015 commodity
bear market. This is a property of the strategy and its window, not a
build error — and it is also why the folded modes' full-history
figures sit below their matched-window figures while their MaxDDs
(−30.81%/−22.93%) are the family's shallowest. The fold reproduces
the qpcommport full-history numbers to within 0.3pp on both modes
(qpcommport: 7.65%/0.48/−30.81% and 5.14%/0.61/−22.93% on its own
caches ending 2026-10-26); the residual is cache vintage only.

Structural checks on the root run:

1. 12M momentum beats equal-weight on CAGR and Sharpe at both
   breadths (top-3: 5.42%/0.35 vs 1.82%/0.20; top-4: 4.16%/0.30) —
   claim (1) replicates in direction. (Top-4's MaxDD, −50.83%, is the
   family's worst — breadth-4 dilutes CAGR without diversifying the
   tail here.)
2. Vol-targeted momentum is the risk-adjusted leader among the
   ORIGINAL FOUR modes — best Sharpe (0.36, vs top-3's 0.35) and
   shallowest MaxDD (−42.12%) — claim (2) replicates, but NARROWLY,
   and its CAGR (5.29%) is slightly below plain top-3 (5.42%). Since
   the 2026-11-11 fold the family's overall leader is
   `comm_top2_voltarg` (0.61 / −22.93%).

**Sandbox numbers (superseded)** — the recalibration ledger
(2026-10-22) recorded eq 3.96%/0.38/−33.02%, top-3 8.58%/0.56/−25.43%,
top-4 6.18%/0.45/−33.75%, voltarget 8.35%/0.57/−24.23%, verdict
"VALIDATED structural". Those were measured on the sandbox's calendar
month-end labels: the vol series sampled by reindexing on calendar
labels is NaN whenever month-end falls on a non-trading day (68 of 226
labels: 66 weekend + 2 weekday holidays), those months failed the validity mask, and their zero-weight
rows forward-filled into B — 49 of 168 signal months were spent
(almost) entirely in cash, the book invested only ~71.5% of days.
That inadvertent random cash overlay flattered every risk number
(it sat out parts of the 2013–2017 bear and the 2026 reversal). The
root run's ordering preserves the ledger's structural verdict; its
margins do not survive the convention fix. Report the root numbers,
not the ledger numbers, as the strategy's results.

## 10. Drawdown anatomy (observed, root run, headline mode)

- **2013-02-05 → 2017-05-18: −42.11%.** The long commodity bear
  (2014–16 energy collapse inside it). Momentum inertia + no absolute
  veto kept the book long the least-bad names for years; recovered
  2022-03-01 (~9 years peak-to-recovery).
- **2026-01-28 → 2026-06-24: −42.12% (the MaxDD), unrecovered** at
  2026-10-20 (equity 2.04 vs 3.15 peak). Precious-metals parabolic
  reversal: the 12M rank held PALL/PPLT/SLV into SLV −51% / PPLT −42%
  / PALL −43% (peak→trough closes); vol sizing shrank but could not
  exit the names.
- **2022-05-16 → 2022-07-22: −23.22%**, recovered 2025-03-13 —
  post-invasion commodity spike normalization.
- Equal-weight baseline's worst: 2013-01-30 → 2020-03-18, −49.91%,
  recovered 2022-03-04.

## 10a. Drawdown anatomy — folded modes (observed, fold verification 2026-11-11)

- **`comm_ma24` (MaxDD −30.81%):** 2020-02-19 → 2020-03-18, −30.81%,
  recovered 2020-08-06 (COVID crash — the 24-month average cannot
  react to a cliff); 2014-06-11 → 2016-12-23, −28.57%, recovered
  2019-08-26 (long commodity bear — the filter exits names
  progressively but the names still above trend grind down together);
  2022-03-08 → 2024-01-17, −28.41%, recovered 2025-07-17
  (post-spike normalization, slow re-entries).
- **`comm_top2_voltarg` (MaxDD −22.93%, family's shallowest):**
  2014-07-21 → 2016-12-21, −22.93%, recovered only 2020-02-18
  (grinding bear — even two vol-scaled names plus a ~56% average cash
  residual could not avoid the correlated leg down, and the low-vol
  book recovers slowly); 2026-01-28 → 2026-07-01, −12.03%, unrecovered
  at 2026-10-20 (the metals reversal that cost the headline mode
  −42.12% cost this mode only −12.03%); 2020-02-27 → 2020-03-18,
  −11.82%, recovered 2020-07-22 (COVID crash).

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence or data sources MUST update, in the same change: this spec
(§§2–8), the file's 7-section docstring, the CI test if any asserted
bound moves, and the paper-map rows' results_comparison if the
validation story changes. Stale docs are worse than no docs — mark
"needs review" rather than leaving wrong numbers.
