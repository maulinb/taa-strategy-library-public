# Implementation Spec — O'Shaughnessy Market Leaders Value (OSAM)

**File:** `strategy_oshaughnessy_mlv.py` (class `OShaughnessyMLV`)
**Source:** O'Shaughnessy Asset Management, "Market Leaders Value"
(institutional composite; factsheet vintage 3Q21 / 1Q24).
**Replication status:** LABELED RECONSTRUCTION. OSAM discloses the factor
families (quality, valuation, shareholder yield = dividends + buybacks),
the large-cap domestic universe, and conviction weighting with
sector/industry constraints — but the exact metrics, composite weighting,
and weighting scheme are UNDISCLOSED. Every metric and parameter below is
OUR SPEC.
**Spec scope:** `MODE_PARAMS` (aliased as `MODE_REGISTRY` for classes) and
its two modes.

## 1. Modes

| Mode | Selection | Description |
|---|---|---|
| `oshaughnessy_mlv` | top decile | Composite rank → top 10% of qualifying PIT S&P 500 members, equal-weight |
| `oshaughnessy_mlv_quintile` | top quintile | Composite rank → top 20% of qualifying PIT S&P 500 members, equal-weight |

### Per-mode parameter table

| Parameter | `oshaughnessy_mlv` | `oshaughnessy_mlv_quintile` |
|---|---|---|
| `frac` | 0.10 | 0.20 |
| `gamma` (half-turnover cost) | 0.0002 (2 bps) | 0.0002 |
| `tickers` | `{"cash": None}` (shared `_TICKERS`) | same |

Shared constants: `WINSOR = 3.0` (z-score clip), `LIQ_FLOOR = 500_000`
($/day, 20d average dollar volume).

## 2. Universe (exact tickers and roles)

- No fixed ticker list: universe is **point-in-time S&P 500 membership**
  (`members_on("sp500", date)`), restricted to tickers in the self-loaded
  `sp500_ohlcv_tr.parquet` panel (total-return OHLCV, Nov 2026).
- Roles: `{"cash": None}` — fully-invested screen; an empty signal yields
  cash (zero weight), not a cash ticker.

## 3. Data inputs and point-in-time timing

- **Prices:** self-loaded daily Close/Open/Volume from
  `data/sp500_ohlcv_tr.parquet` (total-return OHLCV via `ensure_cache`;
  raw panel `sp500_ohlcv.parquet` excluded dividends — corrected Nov
  2026, see §11).
- **Fundamentals:** PIT TTM fields from `data/fundamentals_ttm_pit.parquet`.
  A month-end relabel quirk: fundamental panels use calendar month-end
  labels while T is the last trading day — `_row` matches by
  calendar month (`to_period("M")`), never a later month.
- **Dividends:** `data/divyield_ttm.csv`.
- **Membership:** PIT `members_on("sp500", T)`.

## 4. Signal computation (December month-end T only)

Rebalance dates: December month-ends with T ≥ 2017-12-01. (Fundamentals
panel begins Jan-2016; buyback yield needs T−12. The old T ≥ 2017-12-31
filter silently excluded Dec-2017 because the month-end label is
2017-12-29 — corrected Nov 2026, see §11.)

**Composite z-score (all PIT):**

- **Quality pillar:** z(ROA) + z(CFO/TA) + z(gross profitability),
  where ROA = ni_ttm/TA, cfroa = cfo_ttm/TA, gp = gp_ttm/TA.
- **Valuation pillar:** z(E/P) + z(S/P) + z(EBITDA/EV) + z(B/P),
  where E/P = eps_ttm/price, S/P = rev_ttm/mktcap, EBITDA/EV =
  ebitda_ttm/EV, B/P = equity/mktcap. EV = mktcap + debt − cash.
- **Shareholder-yield pillar:** z(dividend yield) + z(buyback yield),
  where buyback yield = (shares_{T−12} − shares_T)/shares_{T−12} from the
  PIT shares panel (net buybacks including issuance offset).
- Each metric z-scored cross-sectionally with the **median** as center
  and cross-sectional std, winsorized at ±3.0; requires ≥ 10 valid
  observations or the metric is dropped to NaN. Pillar = mean of its
  metric z's (skipna=False); composite = mean of the three pillar
  z's (skipna=False).
- Candidates: composite non-NaN AND 20d dollar volume > $500k/day at T.
- `n = max(int(len(cand) × frac), 1)`; picks = top-n by composite,
  equal-weighted (1/n).

Deviations from OSAM (all our choices): PIT S&P 500 for "mostly
large-cap domestic" (Russell 1000 Value benchmark); canonical academic
proxies for the three families; equal-weight instead of undisclosed
conviction weighting; sector/industry constraints dropped (no PIT GICS
map); annual December rebalance (OSAM discloses "periodic" only).

## 5. Portfolio construction

- Equal weight across picks; no leverage; fully invested (empty pick →
  zero weight).
- Between December rebalances: positions ride (B forward-filled).

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** annual, December month-ends only.
- **Execution:** next-open via shared `stock_pit.execute_next_open`
  (closes, opens, B_m, gamma=2bps half-turnover): signal at December
  close → trade at next open paying turnover cost; results expose
  `res.equity_net` (cost-adjusted) and `res.daily_turnover`.

## 7. Warmup

- No `min_history_months` set. Effective warmup: rebalance dates begin
  Dec-2017; fundamentals panel begins Jan-2016; buyback yield requires
  T−12 (shares 12 months earlier).

## 8. Panel contract

- **`PIT_MANAGED_UNIVERSE = True`**: the class loads its own panel; the
  runner supplies only a minimal frame. No `prepare_panel` override
  (none needed — the runner never pre-trims what it never built).
- The runner's trim-to-common-valid panel is effectively **moot**: `run()`
  ignores its argument and self-loads OHLCV + PIT fundamentals + dividend
  yield. `required_tickers` is not defined on this class.
- Data sources: yahoo `SPY` (runner frame placeholder); parquet
  `fundamentals_ttm_pit.parquet`, `sp500_ohlcv.parquet`; csv
  `divyield_ttm.csv`.

## 9. Reference results (for validation, not for fitting)

Docstring (Nov 2026), observed window **2018-01 → 2026-10**
(first positions effective after the Dec-2017 rebalance;
total-return OHLCV panel — see §10 item 5):

- `oshaughnessy_mlv` (top decile): **12.49% CAGR / 0.69 Sharpe / −35.9% MaxDD**
- `oshaughnessy_mlv_quintile` (top quintile): **13.20% CAGR / 0.74 Sharpe / −35.3% MaxDD**
- Benchmarks same window: IWD (Russell 1000 Value) 10.75%/0.66/−38.5%;
  SPY 14.59%/0.82/−33.7%. Both modes now beat OSAM's benchmark.
  Split of the Nov 2026 correction: restoring the Dec-2017/2022/2023
  rebalances alone (raw panel) gave 9.20%/0.54/−35.2% and
  10.81%/0.63/−36.9% — exactly the Oct-13 validation figures; the
  total-return panel then added +3.29pp (decile) / +2.39pp (quintile)
  CAGR.

**OSAM's figures (source, NOT ours):** since inception 12/01/2001 to
03/31/2024: gross Sharpe 0.58 vs Russell 1000 Value 0.43; upside capture
114.4 / downside 97.6. Not replicable on our window.

**Survivorship caveat:** CAGRs are UPPER BOUNDS — delisted ever-members
missing from the price panel cannot be traded.

## 10. Known deviations / ambiguity flags

1. Every metric, the equal pillar weighting, equal-weight portfolio, and
   December annual rebalance are OUR SPEC (OSAM discloses none).
2. **Drawdown-episode attribution is inferred** (needs review via
   holdings-level decomposition); only MaxDD depth/date are observed.
3. The composite uses `skipna=False` at the pillar and composite levels —
   one NaN metric kills the pillar, one NaN pillar kills the candidate
   for that month (conservative PIT choice). Builders must replicate
   this exactly; `skipna=True` would change picks.
4. `MODE_REGISTRY` = `{mode: OShaughnessyMLV}`; mode params live in
   `MODE_PARAMS`.
5. **Nov 2026 corrections:** (a) the `sh_prev` (T−12 shares) lookup now
   uses the `_row` month-matching helper — the old exact-date lookup
   missed every December label and zeroed the Dec-2017/2022/2023
   rebalances (strategy held cash through 2023–2024); (b) the rebalance
   filter corrected from T ≥ 2017-12-31 to T ≥ 2017-12-01 (the Dec-2017
   label is 2017-12-29); (c) the price panel switched to total-return
   OHLCV `sp500_ohlcv_tr.parquet` — the raw panel excluded dividends
   (see §3).

## 11. Pseudocode

```
INPUT: sp500 daily Close/Open/Volume panel, PIT TTM fundamentals, TTM div yield, PIT membership
for each December month-end T >= 2017-12-01:
    members = PIT members at T present in panel
    px = close(T);  mktcap = shares(T)*px;  EV = mktcap + debt - cash
    q = {roa: ni_ttm/TA, cfroa: cfo_ttm/TA, gp: gp_ttm/TA}
    v = {ep: eps_ttm/px, sp: rev_ttm/mktcap, ebitda_ev: ebitda_ttm/EV, bp: equity/mktcap}
    y = {divy: divyield(T), buyback: (shares(T-12) - shares(T))/shares(T-12)}
    z(metric) = clip((metric - median)/std, -3, 3); needs >= 10 obs
    pillar = mean of metric z's (skipna=False); composite = mean of 3 pillars (skipna=False)
    cand = non-NaN composite with 20d dollar volume > $500k
    n = max(int(len(cand)*frac), 1); picks = top-n by composite
    w = 1/n each
# Execution: signal at T's close, trade next open, 2bps half-turnover;
# positions ride (drift-adjusted) to next December
```
