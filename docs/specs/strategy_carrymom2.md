# Implementation Spec — Carry Momentum (pooled cross-asset, delta-carry overlay)

**File:** `strategy_carrymom2.py` (class `CarryMom2`)
**Source:** "Carry Momentum" (2022), concept-level spec — NO exact-titled
paper was identified in the open literature. Closest identified works:
(a) Hutchinson, Kyziropoulos, O'Brien, O'Reilly & Sharma (2022), "Are
carry, momentum and value still there in currencies?", Int. Rev. of
Financial Analysis 83; (b) the practitioner carry + 3-month price-momentum
signal-enhancement literature. Neither is the cited paper's exact rule set —
nothing here may be attributed to it.
**Replication status:** LABELED RECONSTRUCTION of a concept-level spec.
Thresholds, windows, and the delta-carry gate are OUR spec.
**Spec scope:** the `CarryMom2` class and its single mode `carrymom2`.
`MODE_REGISTRY` maps the mode name to the class (filled after the class
definition); `MODE_PARAMS` holds the config.

## 1. Modes

| Mode | Construction | Gross exposure | Costs |
|---|---|---|---|
| `carrymom2` | Pooled cross-asset long/short on carry z-scores + delta-carry momentum overlay | ±0.5 per leg (dollar-neutral) | 2 bps half-turnover (`stock_pit.GAMMA = 0.0002`) |

Constants: `NEAR = 63` trading days (~3m), `FAR = 252` (~12m),
`MIN_HIST = FAR + 2·NEAR + 10 = 388` trading days, `TOP_N = 3` names per leg,
`LEG_GROSS = 0.5`. `from_registry` lowercases the key and raises
`ValueError` on unknown modes. `min_history_months=16`.

## 2. Universe (exact tickers and roles)

| Class | Tickers |
|---|---|
| commodities | DBC, GSG, USO, DBA, DBB, GLD, SLV (7) |
| currencies | FXE, FXY, FXA, FXC, FXB (5) |
| bonds | TLT, IEF, AGG, SHY (4) |
| cash | BIL (stand-aside leg) |

`all_assets` = sorted union of the three classes (16); `investable` =
`all_assets + [BIL]`. Assets phase in by actual listing date (PIT):
an asset with < 388 trading days of history is skipped for that month-end.
The carry proxies are deliberately re-used from `strategy_carry` /
`strategy_comcarry` (labeled as such in the file); the novelty is the
pooled long-short construction + carry-signal momentum overlay — which is
what differentiates this file from `strategy_carry.py` (long-only,
within-class ranks, no overlay) and `strategy_comcarry.py` (commodity-only,
basis-level rank, no delta-carry overlay).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes, **self-loaded** from
  `data/taa_prices.csv` (`run()` ignores the runner's panel `S`;
  `px = px.astype(float).sort_index().ffill()`).
- **Signal calendar:** `trading_calendar.month_end(px, "last")` — actual
  last trading day of each month.
- **Carry proxies** (all PIT: history strictly ≤ month-end T), per asset
  with price history `s` (dropna) ending at T, `p0 = s.iloc[-1]`:
  - commodities: `basis = (p0/s[-1−63] − 1) − (p0/s[-1−252] − 1)/4`
    (term-structure signature; same family as comcarry).
  - currencies: `carry = p0/s[-1−63] − 1` (rate-differential proxy; 3m
    return embeds spot moves — flagged A1).
  - bonds: `carry = (p0/s[-1−252] − 1) − (SHY_T/SHY_{T−252} − 1)`
    (12m excess over SHY; embeds price moves, not just coupon — flagged A1).
- **Delta-carry** (momentum applied to the carry SIGNAL, not to prices):
  recompute the same proxy on `s_lag = s.iloc[:−63]` (strictly PIT, ending
  63 trading days before T); `delta_carry = carry(T) − carry(T−63d)`.
  Requires `len(s) ≥ 388` AND `len(s_lag) ≥ 388`.
- **Execution inputs:** `stock_pit.execute_next_open(px, px, B_m, gamma)` —
  opens := closes (the ETF panel has no opens), i.e. next-close execution.

## 4. Signal computation (per signal date T = month-end)

1. `d` = last panel date ≤ T; `hist = px.loc[:d]`; build the carry panel
   (`_carry_panel`): per asset, `(carry, lagged_carry_level, class)`; skip
   assets with < 388 days (bonds additionally need SHY ≥ 388 days).
2. If fewer than `2·TOP_N = 6` assets have carry → pre-history: leave the
   row all-zero, except park 100% BIL if BIL is valid at d (deliberate:
   parking in BIL before BIL itself is listed would fake a flat traded
   history back to 1980 — the engine trims the leading pre-signal period).
3. **Cross-asset z-score within class:** for each class with ≥ 2 valid
   assets, `z_i = (carry_i − mean_class) / std_class` (pandas `std`,
   ddof=1). Classes with std ~ 0 (`< 1e-12` or non-finite) are dropped for
   the month. This pools classes with different carry units (flagged A2:
   strong assumption in stress when class volatilities spike).
4. If fewer than 6 z-scores → 100% BIL (when valid), as in step 2.
5. Rank by z descending. `delta_carry_i = carry_i(T) − lagged_level_i`.
   - Long candidates: top-3 z with `delta_carry ≥ 0` (carry must be stable
     or improving — no catching a carry being repriced away).
   - Short candidates: bottom-3 z with `delta_carry ≤ 0`.
6. **Overlay veto:** if EITHER leg is empty after the gate → the whole
   month goes 100% BIL (stand aside — the overlay vetoed the book).
   (Diagnostics: `veto_frac`, `mean_carry_spread_z` in `self._diag`.)
7. Weights: longs share **+0.5 gross equally** (`0.5/len(longs)` each);
   shorts share **−0.5 gross equally** (`−0.5/len(shorts)` each).
   Dollar-neutral. No short rebate (shared engine convention).

## 5. Portfolio construction (per signal date T)

- Long/short book: +0.5 gross long / −0.5 gross short, names split equally
  within each leg (leg sizes may differ if the gate trims candidates:
  e.g. 2 longs → +0.25 each; 3 shorts → −1/6 each).
- Vetoed or pre-history months: 100% BIL (when valid).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| z-rank ties | `sort_values(ascending=False)` — pandas default; `head(3)`/`tail(3)` positional |
| Delta-carry gate boundary | Inclusive: `≥ 0` for longs, `≤ 0` for shorts (exactly-0 passes both, but an asset can't be in both legs) |
| Zero-variance class | Class dropped for the month (no z-scores from it) |
| < 6 scored assets | Whole month → BIL (no thin book) |
| BIL invalid pre-history | Row left all-zero (engine trims leading pre-signal period) |

## 7. Gates/filters

- **Delta-carry overlay** (§4.5–6): the crash-avoidance filter — legs whose
  carry is being repriced against the position are excluded; a vetoed leg
  stands the whole book down to cash. Backward-looking (3m change): gates
  slow repricing, not crashes (2008 GFC: the book stayed long into the
  first months of the unwind).

## 8. Warmup, validity, and start of track record

- **Warmup:** 388 trading days (~18 months) of valid history per asset
  (carry needs 252d + delta-carry needs another 63d + 10d buffer;
  `min_history_months=16` at the class level).
- **Track record:** monthly signals forward-filled to daily
  (`B_m.reindex(px.index, method="ffill")`); the shared
  `execute_next_open` engine produces the net equity with 2 bps
  half-turnover; the track record starts 2007-06-01 in the reference run.
- **Panel contract:** SELF-LOADING EXEMPT — `run()` reads
  `data/taa_prices.csv` directly and ignores the runner's panel `S`
  (same pattern as the runner's 52wkhigh self-load). The runner's
  `dropna(how="any")` pre-trim cannot apply to a panel the strategy never
  receives. `DATA_SOURCES` declares the csv dependency. No code follow-up
  needed (behavior is already self-loading; no `SELF_LOADING` attribute is
  set but the exemption is behavioral and complete).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end. The full long-short book
  is re-formed every month (ranks, gates, and veto re-evaluated).
- **Signal → execution:** next-close — `execute_next_open(px, px, B_m,
  gamma)` with opens := closes reduces the shared engine to T+1-close
  execution (Convention A: signals are NOT pre-shifted inside).
- **Costs:** 2 bps half-turnover on every rebalance, applied by the shared
  engine; no short rebate.
- **Between signals:** weights held constant (forward-filled daily in
  `B_d`; the engine's equity is the authority).

## 10. Worked example (illustrative)

Month-end T. Carry values: commodities {DBC +4.2%, GSG +1.1%, USO +6.0%,
DBA −0.5%, DBB +0.8%, GLD −2.2%, SLV −1.0%}, currencies {FXE +1.5%,
FXY −3.0%, FXA +2.8%, FXC +0.4%, FXB −0.9%}, bonds {TLT −4.0%, IEF −1.2%,
AGG −0.6%, SHY 0.0%}. Within-class z-scores rank the pooled set; top-3 z:
USO, DBC, FXA; bottom-3 z: TLT, FXY, GLD. Delta-carry: USO +0.8% ✓,
DBC −0.3% ✗ (excluded — carry collapsing), FXA +0.2% ✓ → longs = {USO,
FXA} at +0.25 each. Shorts: TLT −1.1% ✓, FXY −0.4% ✓, GLD +0.5% ✗
(excluded — negative carry recovering) → shorts = {TLT, FXY} at −0.25
each. Book: +0.5/−0.5 dollar-neutral. If instead the gate had emptied
either leg → 100% BIL for the month.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by
File column `strategy_carrymom2.py`):

| Mode | Start | End | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `carrymom2` | 2007-06-01 | 2026-10-17 | 2.90% | 0.33 | −30.65% |

Validation run 2026-10-13 (file `main()`, `data/carrymom2_validation.csv`,
next-close, 2 bps): 1.22% CAGR / 0.15 Sharpe / −37.74% MaxDD
(2007-06-01 → 2026-10-13) — the difference vs the runner row is window and
panel-vintage. No published figures exist to validate against
(concept-level spec). Drawdown anatomy (file docstring, observed):
peak 2009-08-24 → trough 2022-02-09, −37.74%, 12.5 years underwater —
relative carry cannot overcome an absolute bear market; the gate vetoed
only ~7% of months.

## 12. Known deviations / labeled assumptions

1. **A1:** ETF-price carry proxies stand in for futures-curve / rate
   carry (basis proxy for commodities; 3m return for FX; 12m excess for
   bonds).
2. **A2:** within-class z-scoring assumes carry is comparable across
   classes only in standardized units — strong in stress.
3. **A3:** delta-carry gate thresholds (0), top/bottom-3, 63d delta window
   are OUR spec, not from any paper.
4. **A4:** dollar-neutral long-short; no short rebate; 2 bps half-turnover
   (shared engine).
5. **Execution:** next-close via opens := closes (ETF panel has no opens).

## 13. Pseudocode

```
INPUT: none from runner (self-loads data/taa_prices.csv); NEAR=63, FAR=252, TOP_N=3
px = read_csv(taa_prices.csv)[16 assets + BIL]; sort; ffill
months = last trading day of each month in px
B_m = zeros(index=months, columns=[16 assets, BIL])
for each month-end T:
    d = last px date ≤ T; hist = px.loc[:d]
    panel = {}   # asset → (carry, lagged_carry, class)
    for each class, each asset t:
        s = hist[t].dropna(); if len(s) < 388: continue
        p0 = s.iloc[-1]
        carry = (p0/s[-64]−1) − (p0/s[-253]−1)/4          if commodities
              =  p0/s[-64]−1                              if currencies
              = (p0/s[-253]−1) − (SHY[-1]/SHY[-253]−1)    if bonds (needs SHY ≥388d)
        s_lag = s.iloc[:-63]; if len(s_lag) < 388: continue
        lagged = same proxy on s_lag
        panel[t] = (carry, lagged, class)
    if len(panel) < 6:
        if BIL valid at d: B_m[T, BIL] = 1.0
        continue
    zs = {}
    for each class with ≥2 assets in panel:
        v = Series(carry); sd = v.std()   # ddof=1
        if sd < 1e-12 or not finite: continue
        zs[t] = (v[t] − v.mean())/sd for t in class
    if len(zs) < 6:
        if BIL valid at d: B_m[T, BIL] = 1.0
        continue
    z = Series(zs).sort_values(ascending=False)
    dc[t] = panel[t].carry − panel[t].lagged
    longs  = [t in z.head(3)  if dc[t] >= 0]
    shorts = [t in z.tail(3)  if dc[t] <= 0]
    if not longs or not shorts:
        B_m[T, BIL] = 1.0; continue                      # overlay veto
    B_m[T, longs]  = +0.5/len(longs)
    B_m[T, shorts] = −0.5/len(shorts)
eq, turnover = execute_next_open(px, px, B_m, gamma=0.0002)   # next-close, 2bps
B_d = B_m ffill'd to daily (for the runner frame)
```
