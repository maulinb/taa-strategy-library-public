# Implementation Spec — KISS Momentum (dual-system momentum blend)

**File:** `strategy_kissmomentum.py` (class `KissMomentum`)
**Source:** Community research (Reddit), via BestFolio strategy card (2024):
https://bestfolio.app/strategies/kiss-momentum. Labeled reconstruction —
the card specifies the system rules; the 8-asset universe is partly assumed
(card confirms 5 of 8; card's stand-in list names SPY, EFA, TLT, IEF, XLE,
with a 6th entry duplicating EFA, likely EEM's stand-in mislabeled; the
remaining slots are filled with the standard diversifiers EEM, GLD, DBC).
**Replication status:** assumed (no published time series to match against
beyond the card's aggregate figures; see §12).
**Spec scope:** the single registry mode `kiss_combined` in
`KISS_MODE_REGISTRY`. Distinct from `strategy_kisssimple.py`, which is the
plain 12-month cross-sectional variant the October 2026 research queue
specified.

## 1. Modes

| Mode | Description |
|---|---|
| `kiss_combined` | 50/50 blend of System 1 (multi-lookback inverse-vol momentum) and System 2 (YTD winner picker with seasonal cash park) |

There is exactly one mode. `blend = 0.50`.

## 2. Universe (exact tickers and roles)

**Ticker roles (from `KISS_MODE_REGISTRY["kiss_combined"]["tickers"]`):**
- `cash_asset`: `BIL`

**Rotation assets (from the registry's `"assets"` list, NOT the tickers dict — deliberately role-less per the code comment):**
`SPY, EFA, EEM, XLE, TLT, IEF, GLD, DBC`

Full investable set = the 8 assets + BIL. If any of the 9 is missing from
the input price panel, `compute_valid_start_date` raises `ValueError` (fail
loudly — never silently drops a ticker).

**Parameters (all from the registry entry):**
- `score_months = [2, 4, 6, 8, 10]`
- `top_n = 4`
- `vol_window = 63` (trading days)
- `blend = 0.50`

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted; the
  strategy reads `prices_daily` as adjusted closes and forms its own
  month-end series internally).
- **Signal calendar:** signals are computed on **actual trading-day month-ends**
  (group `prices_daily` by calendar month via `to_period("M")`, take the last
  row of each group — NOT `resample("ME")`).
- **Warmup computation is panel-relative:** month-end scores and the
  63-day vol series are computed on whatever panel the strategy receives;
  `run()` first strips leading all-NaN rows (`strip_until_all_tickers_valid`),
  then `compute_valid_start_date` requires every asset to have at least
  `max(score_months) + 1 = 11` monthly observations before the track record
  starts. The track record starts at the latest such date across the 8 assets.

## 4. Signal computation (per month-end T)

**System 1 — multi-lookback inverse-vol momentum:**

1. Score each asset: `score_a(T) = mean over m ∈ {2,4,6,8,10} of pct_change(m)`
   of the asset's month-end close series — i.e. the average of its 2/4/6/8/10-month total returns ending at T.
2. Absolute-momentum filter: keep assets with `score_a(T) > 0` (strictly positive).
3. Take the top 4 by score (fewer if fewer pass; empty if none pass).
4. Weight the survivors by inverse trailing-63-trading-day daily volatility,
   where the vol series is indexed by **trading-day month-ends** (fixed Oct 10,
   2026 — the old calendar month-end indexing misaligned ~1/3 of months and
   silently fell back to equal weight).
   - If a survivor has no positive vol reading, it gets inverse-vol 0.
   - If the sum of inverse vols is 0, fall back to equal weight among survivors.
   - If NO asset passes the filter, System 1 holds 100% BIL.

**System 2 — concentrated YTD picker:**

1. YTD return for each asset: `prices_m(T) / Dec_{prior-year} close − 1`,
   where the base is the December month-end close carried forward from the
   prior year (`reindex(...).shift(1).ffill()`).
2. **Holding-month rule (Assumption A5):** the target *holding* month is T + 1
   month. If the holding month is December or January, System 2 holds 100%
   BIL (seasonal cash reset; the signal is formed at end-November / end-December).
3. Otherwise hold the single asset with the highest YTD return at 100%
   (`idxmax`; first index wins ties). If the YTD row is empty, hold BIL.

## 5. Portfolio construction (per month-end T)

`w(T) = 0.50 × w1(T) + 0.50 × w2(T)`, where w1/w2 are the System 1 and System 2
target weights. Weights across all 9 tickers sum to exactly 1.0 on every
non-warmup month-end (verified to 1e-10 in code; violation raises
`RuntimeError`, not a silent renormalize). Rows that sum to ~0 (warmup
month-ends before the first live signal) are dropped from the monthly
weights (`B = B.loc[B.sum(axis=1) > 1e-12]`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| System 1 top-4 ranking ties | `sort_values(ascending=False)` — pandas stable sort on the filtered series; no explicit universe-order tie-break documented in code |
| Absolute-momentum filter | Strict `score > 0`; exactly 0.0 does not pass |
| System 2 YTD winner ties | `idxmax` — first index (column order) wins |
| System 1 inverse-vol | Assets with non-positive/missing vol get inverse-vol 0; all-zero inverse-vol → equal weight fallback |
| Dec/Jan holding rule | Applies to the *holding* month (T + 1 calendar month), not the signal month |

## 7. Warmup, validity, and start of track record

- The monthly weight frame is computed over the full received panel, then
  restricted to rows after `compute_valid_start_date` (the latest date at
  which every asset has ≥ 11 month-end observations).
- System 1 needs up to 10 months of lookback; System 2's YTD base needs the
  prior December close. Both are satisfied by the 11-observation warmup.
- Class-level warmup parameter: `min_history_months = 11`.
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel` — the runner's default contract applies (trim to the
  common valid period). This is safe here because the strategy recomputes
  its entire warmup on the trimmed panel: monthly scores/vol windows are
  panel-relative, and `compute_valid_start_date` enforces the 11-observation
  requirement on the panel it actually receives. Scores at any month-end
  ≥ start depend only on the trailing 10 month-ends, all of which are in
  the trimmed panel — so trimming does not change any emitted signal
  (verified by construction, not by a dedicated test).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The full blended portfolio is recomputed
  every month-end (both systems, every month).
- **Signal → execution (Convention A):** the monthly weights frame B has
  `B[t] = weights decided at close t`; the runner/consumer applies the single
  execution shift `B.shift(1)`. The strategy itself does NOT pre-shift
  (fixed Oct 2026 — the old internal shift delayed each monthly signal by a
  day). Positions for month M+1 are decided at month M's close and earn
  returns from the next trading day.
- **Between signals:** target weights are forward-filled daily and held
  constant until the next month-end. No intra-month trading.

## 9. Costs

No explicit cost model. Results are gross of transaction costs and fees.

## 10. Worked example

At month-end T the 8 assets' mean(2/4/6/8/10m) scores (%) are:

| Asset | Score | Asset | Score |
|---|---|---|---|
| SPY | +6.1 | TLT | −3.2 |
| EFA | +4.4 | IEF | −1.0 |
| EEM | +2.0 | GLD | +7.3 |
| XLE | +9.5 | DBC | +5.8 |

Passing (>0): XLE, GLD, SPY, DBC, EFA, EEM → top 4 by score: XLE, GLD, SPY, DBC.
Inverse-63d-vol weights (normalized): suppose XLE 15%, GLD 30%, SPY 35%, DBC 20%.
System 2: holding month is not Dec/Jan; YTD leader is XLE → 100% XLE.
Blended target: XLE 57.5%, GLD 15%, SPY 17.5%, DBC 10%.

## 11. Reference results (for validation, not for fitting)

From the file's SOURCE block, **POST-FIX re-validated Oct 12, 2026**
(local `taa_prices.csv`, pre-shifted-B / no-extra-shift convention as in
`main()`, runner applies the single shift):

- `kiss_combined`: **11.00% CAGR / 0.86 Sharpe / −29.14% MaxDD**
  (2008-03-31 → 2026-10-12).

The BestFolio card reports 10.58% CAGR / −22.16% DD from 1986 (stand-in
universe); CAGR is close; our deeper MaxDD is window-driven (our track
record starts into the GFC) plus a different universe.

**Staleness note:** these figures postdate the Oct 10 vol-alignment fix but
predate the Oct 18 panel-contract resolution. §7 argues the strategy is
unaffected by pre-trim (self-contained warmup), but the figures have not
been regenerated on the new path — re-run before quoting.

## 12. Known deviations from the source

1. **8-asset universe partly assumed** (A1): the card confirms 5 of 8; the
   rest (EEM, GLD, DBC) are the builder's standard-diversifier fill.
2. **Absolute-momentum filter = score > 0** (A2) — the card says "filter by
   absolute momentum" without a threshold.
3. **Inverse-vol = trailing 63-trading-day daily vol** (A3) — assumed.
4. **<4 pass fallback** (A4): hold what passes inverse-vol weighted; none
   pass → 100% BIL. Assumed.
5. **Dec/Jan cash park applies to the holding month** (A5) — assumed.
6. **YTD measured from the prior year's last trading-day close** (A6) — assumed.
7. The card is dated 2024 with stand-in history from 1986 — our replication
   is post-2024 out-of-sample on real tickers from ~2008.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 9 tickers (8 assets + BIL)
S = strip leading rows until all 9 tickers are non-NaN
M = trading-day month-ends of S (groupby calendar month, tail(1))
for each month-end T in M (chronological):
    # System 1
    score[a] = mean_{m in {2,4,6,8,10}} (C[a](T)/C[a](T-m) - 1)
    passing = {a: score[a] > 0}, sorted desc; top4 = first 4
    vol63[a](T) = std of daily returns over trailing 63 trading days, at T
    w1 = inverse-vol over top4 (equal-weight fallback; 100% BIL if none pass)
    # System 2
    if (T + 1 month).month in {12, 1}: w2 = 100% BIL
    else: w2 = 100% in argmax_a C[a](T)/C[a](Dec_{Y-1}) - 1 (BIL if empty)
    w(T) = 0.5*w1 + 0.5*w2
    assert sum(w) == 1.0 (tol 1e-10)
drop zero-sum (warmup) rows; start track record at latest date with 11 month-ends per asset
forward-fill w daily; consumer applies B.shift(1) execution lag
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) - 1)
```
