# Implementation Spec — Newfound Carry-Trend-Hedge Duration Timing

**File:** `strategy_newfound_duration.py` (class `NewfoundDuration`)
**Source:** Corey Hoffstein, Newfound Research, "A Carry-Trend-Hedge Approach to Duration
Timing" (Oct 2018), https://blog.thinknewfound.com/2018/10/a-carry-trend-hedge-approach-to-duration-timing/
(PDF snapshot: `docs/literature/web/newfound-duration-thinknewfound/paper-page.pdf`, 2026-10-17).
**Replication status:** verified replication (of the L/S excess-return signals; long-only
mapping is our spec, A1).
**Spec scope:** all five registry modes (`hedge`, `carry`, `trend`, `combined`, `integrated`).

## 1. Modes

All modes time **excess bond returns** (long 10y Treasury vs short-term Treasury),
mapped to long-only duration positioning (A1):

| Mode | Signal (paper rule) | Long-only mapping |
|---|---|---|
| `hedge` | 63d EWMA of equity log-returns, percentile vs 10y; bottom quartile → long, top quartile → short, else flat | signal +1 → 100% TLT; −1 → 100% SHY; 0 → 50/50 |
| `carry` | 10y−1y term spread, percentile vs 10y; top two-thirds → long, bottom third → short | same mapping (no flat state in the paper's carry rule) |
| `trend` | 21d AND 252d EWMA of excess bond log-returns; both + → long, both − → short, mixed → flat | same mapping |
| `combined` | Equal-weight of the three sleeves' long-only weights | mean of the three modes' TLT/SHY weights |
| `integrated` | Majority vote of the three L/S signals: net > 0 → long, net < 0 → short, tie → flat | same mapping |

Paper's published L/S figures (1972–2018 unless noted): hedge EQ MOM 1.9% ann / 5.7% vol /
0.34 Sharpe (long 24% / short 23% / flat 53%); carry 2.6% / 7.7% / 0.33; trend 1.7% /
6.3% / 0.28; combined 2.5% / 4.3% / 0.58; integrated 3.5% / 7.1% / 0.49.

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (`_TICKERS`, shared by all modes, read from config):

| Role | Ticker |
|---|---|
| `equity` | `SPY` — equity signal input (hedge-sleeve momentum) |
| `bond_long` | `TLT` — long-duration bond leg (100% when signal = long) |
| `cash` | `SHY` — short-term cash leg (100% when signal = short) |

`investable = funds = [TLT, SHY]`. SPY never receives weight (signal input only).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner's Yahoo panel
  (`DATA_SOURCES["yahoo"] = SHY, SPY, TLT`). TLT/SHY start Jul-2002 — the window is
  ~2003→2026 vs the paper's 1962/1972–2018 (A4; the 2022 bond bear market is in our window).
- **Term spread:** FRED `DGS10 − DGS1` (daily), forward-filled to the price calendar
  (`_load_term_spread`; returns all-NaN if either series is unavailable — carry then
  emits no signal rather than a wrong one).
- **EWMA convention (A2):** "63-day EWMA" read as `pandas ewm(span=63)` (alpha = 2/(63+1));
  same for span 21 and 252. The paper does not specify span vs half-life.
- **Percentile convention (A3):** trailing **2520 trading days** (~10y) of DAILY signal
  values ending at the month-end signal date (inclusive); percentile = fraction of
  history ≤ current value; requires the full 2520 observations (no partial percentiles).
- **Signal calendar:** actual last trading day of each calendar month.

## 4. Signal computation (per month-end T)

Daily building blocks (all trailing):

```
spy_log  = log(SPY / SPY.shift(1))
ex_log   = log(TLT/TLT.shift(1)) − log(SHY/SHY.shift(1))     # excess bond log-returns
eq_mom_d = ewm(spy_log, span=63,  min_periods=63)
tr_fast  = ewm(ex_log,  span=21,  min_periods=21)
tr_slow  = ewm(ex_log,  span=252, min_periods=252)
spread_d = (DGS10 − DGS1) ffilled to price calendar
```

Month-end signals:

```
eq_pct    = trailing-2520d percentile of eq_mom_d at T
carry_pct = trailing-2520d percentile of spread_d  at T
```

**Sleeve L/S signals in {+1, 0, −1}:**

```
s_hedge:  eq_pct ≤ 0.25 → +1 (long duration); eq_pct ≥ 0.75 → −1; else 0; NaN if eq_pct NaN
s_carry:  carry_pct ≥ 1/3 → +1; carry_pct < 1/3 → −1            # no flat state, paper rule
s_trend:  tr_fast > 0 AND tr_slow > 0 → +1; both < 0 → −1; mixed → 0; NaN unless both finite
```

**Long-only mapping (A1):** `w_TLT = (signal + 1)/2`, `w_SHY = 1 − w_TLT`.
`combined` = mean of the three sleeves' long-only weights (so weights can be 1/6 steps).
`integrated`: `net = s_hedge + s_carry + s_trend`; `net > 0 → +1`, `net < 0 → −1`,
`net == 0 → 0`, NaN if any sleeve NaN → then the long-only mapping.

## 5. Portfolio construction

- Monthly `W` frame over [TLT, SHY]; rows where all sleeves are NaN stay NaN (no
  pre-history emission — "no flat warmup").
- **Weight invariant:** every non-NaN row sums to exactly 1.0 (`atol=1e-10`; violation
  raises `RuntimeError`).
- `_ls_signals` (hedge/carry/trend in {+1,0,−1}) is stored for the L/S validation in `main()`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Hedge quartiles | `≤ 0.25` → long; `≥ 0.75` → short (boundary months included, not flat) |
| Carry tercile | `≥ 1/3` → long; `< 1/3` → short (equality goes long) |
| Trend | strict `> 0` / `< 0`; exact 0.0 → mixed → flat |
| Integrated vote | strict `net > 0` / `net < 0`; `net == 0` → flat |
| Percentile | fraction of history `≤` current value (inclusive) |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 12` (the data-driven gate below is far stricter).
- `compute_valid_start_date`: needs `HIST_DAYS + EWMA_EQUITY_SPAN = 2520 + 63` daily SPY
  observations for the hedge percentile AND TLT/SHY availability; start =
  `max(SPY[2582nd observation date], max(TLT first, SHY first))`.
  Raises `ValueError` if SPY history is short or a required asset is missing.
- The trend sleeve's 252d EWMA and the carry percentile's 2520d history are satisfied
  within the same warmup.
- **Panel contract (Oct 18, 2026):** does NOT override `Algo.prepare_panel` — relies on
  the runner's default panel. **Critical subtlety (documented in `run()`):** the hedge
  percentile needs SPY history that **predates** TLT/SHY (1993 vs 2002), so `run()`
  deliberately does NOT call `strip_until_all_tickers_valid` — trimming to the first
  all-valid date would silently cut the 10y lookback and push the start to ~2012.
  `compute_valid_start_date` enforces the warmup on the FULL frame instead. The runner
  must not pre-trim this strategy's panel (same rationale as PAA's contract, but
  implemented via `run()` rather than `prepare_panel`).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (A5 — the paper trades at the close of the 1st trading
  day of the month; approximated by the library's standard month-end signal + shift(1)).
- **Signal → execution (Convention A):** `B` is decision-aligned; the runner applies
  `B.shift(1)` so the month-end-T signal earns returns from T+1. `main()` applies the
  same shift. No lookahead.
- **Between signals:** monthly weights forward-filled onto daily trading days; daily
  weight-sum check (`atol=1e-10`) on active rows.

## 9. Reference results (for validation, not for fitting)

L/S excess-return replication (docstring, 2003–2026, position {+1,0,−1} × daily (TLT−SHY)):

- `hedge`: **1.02% ann / 10.28% vol / 0.10 Sharpe** [long 21% / short 24% / flat 55%]
  vs paper's 1.9% / 5.7% / 0.34 [24% / 23% / 53%] — position mix matches, Sharpe lower.
- Long-only mode-level own-numbers (TLT/SHY/50-50 path) are NOT recorded in the docstring —
  re-run before quoting (`main()` prints them).
- Paper refs for the other sleeves: carry L/S 2.6%/7.7%/0.33; trend L/S 1.7%/6.3%/0.28;
  combined 2.5%/4.3%/0.58; integrated 3.5%/7.1%/0.49 (paper windows 1962/1972–2018).
- Validation verdict (docstring WHEN IT WORKS): L/S replication matches the paper's
  position mix; the Sharpe gap is window-driven (ours includes the 2022 bond bear market).

## 10. Known deviations from the source

- **A1:** long-only mapping (100% TLT / 100% SHY / 50-50) of the paper's dollar-neutral
  L/S on excess bond returns — the 50/50 flat maps to the paper's "intermediate-term
  bond portfolio (e.g. a 5-year duration)" framing.
- **A2:** EWMA span=63/21/252 interpretation (paper unspecified).
- **A3:** percentile = trailing 2520 trading days, fraction ≤ current, full history required.
- **A4:** SPY/TLT/SHY legs (paper: French equity data / Treasury indexes); window
  ~2003→2026 vs 1962/1972–2018.
- **A5:** month-end signal + shift(1) execution approximates "close of the 1st trading day".
- **A6:** term spread = DGS10 − DGS1 (paper's short leg is 1y pre-1982 / 3m post-1982).

## 11. Ambiguity flags (code is normative; say so)

1. **Carry has no flat state:** `s_carry` is always ±1 when computable (paper rule:
   top two-thirds long, bottom third short). `combined` can therefore never be fully
   flat via carry — follow the CODE.
2. **`_ls_to_lo` on NaN:** rows where the sleeve signal is NaN stay NaN (not 0.5/0.5) —
   "no flat warmup". The mask `W.mask(all_nan)` is redundant but harmless.
3. **Integrated NaN propagation:** `net = s_hedge + s_carry + s_trend` is NaN if ANY
   sleeve is NaN (pandas NaN arithmetic), so integrated emits nothing until all three
   sleeves are live — the binding constraint is the carry/hedge 2520d percentile.
4. **`run()` bypasses `strip_until_all_tickers_valid` deliberately** (§7) — a future
   refactor that "standardizes" the run path would silently break the 10y warmup.
   The comment in `run()` explains why; preserve it.

## 12. Pseudocode

```
INPUT: daily closes P for [SPY, TLT, SHY]; daily FRED DGS10, DGS1
spy_log = log returns(SPY); ex_log = log returns(TLT) − log returns(SHY)
eq_mom = ewm(spy_log, span=63); tr_f = ewm(ex_log, span=21); tr_s = ewm(ex_log, span=252)
spread = (DGS10 − DGS1) ffilled to P's calendar
pct(x, T) = fraction of trailing 2520 daily x ≤ x(T)   # full 2520 required
for each month-end T:
    s_hedge = +1 if pct(eq_mom,T)≤.25 elif −1 if ≥.75 else 0   (NaN if pct NaN)
    s_carry = +1 if pct(spread,T)≥1/3 else −1                  (NaN if pct NaN)
    s_tr = +1 if tr_f>0 and tr_s>0 elif −1 if both<0 else 0    (NaN unless both finite)
    per mode: w = long-only map of sleeve / mean of three / majority-vote map
    w_TLT = (signal+1)/2; w_SHY = 1 − w_TLT
    emit w for T                        # NaN rows before warmup; effective T+1 via runner shift
B_d = monthly weights ffilled to daily (full, untrimmed panel — see §7)
daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
