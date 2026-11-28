# Implementation Spec — Zakamulin Industry Rotation via Market-State Similarity (2026)

**File:** `strategy_zakamulin_indrot.py` (class `ZakamulinIndustryRotation`)
**Source:** Valeriy Zakamulin (2026), "Industry Rotation Using Market-State
Similarity" (May 2026), via CXO Advisory's public summary "Picking
Industries According to Market State" (2026-06-29). The full paper and CXO's
findings section are paywalled — construction follows the published
construction steps.
**Replication status:** labeled reconstruction (construction from the public
summary; the paper's headline results were NOT available).
**Spec scope:** the `ZakamulinIndustryRotation` class and its 2 registry
modes (`zakamulin_indrot_longonly`, `zakamulin_indrot_longshort`), defined in
`ZAKAMULIN_INDROT_MODE_REGISTRY`.

## 1. Modes

| Mode | `long_short` | Construction |
|---|---|---|
| `zakamulin_indrot_longonly` | False | Equal-weight industries with positive expected return; 100% T-bill if none qualify |
| `zakamulin_indrot_longshort` | True | Long positive-expected industries / short negative-expected industries, each side 100% gross (zero-net, no cash leg) |

Both modes share identical universe, state definition, similarity search,
and expected-return computation; they differ only in the long/short
construction. Per-mode parameter table = the `long_short` flag (§1) plus the
shared constants in §4.

## 2. Universe (exact tickers and roles)

- **Industry panel:** 48 Kenneth French value-weighted industry portfolios,
  from `data/french_48_industry_vw.parquet` (monthly returns in percent;
  code converts `-99.99 → NaN`, divides by 100). Column names are the French
  48 industry abbreviations; they are the portfolio's asset labels (not
  Yahoo tickers).
- **Market series:** French `Mkt-RF` (monthly, /100) from
  `data/french_ff5_monthly.parquet`.
- **Risk-free leg:** French monthly `RF` (/100) — the T-bill leg for the
  long-only mode's cash sleeve. The long-short mode has no cash leg.
- `DATA_SOURCES`: yahoo `["SPY"]` (placeholder only — see §3), parquet
  `["french_48_industry_vw.parquet", "french_ff5_monthly.parquet"]`.
- `required_tickers()` returns `["SPY"]` purely so the runner hands the
  strategy a non-empty panel.

## 3. Data inputs, panel contract, and point-in-time timing

- **Panel contract: de facto SELF_LOADING (undeclared).** `_load()` ignores
  the runner's price panel: if `prices_daily` is None or its columns are ⊆
  `{"SPY"}`, the strategy loads the French-48 panel and FF5 series from the
  parquet files. (The runner therefore passes a SPY placeholder panel that
  is discarded.) The class does **not** set `SELF_LOADING = True` and does
  not override `prepare_panel` — a contract-conformance gap worth noting:
  the runner still builds/downloads the SPY panel for it.
- **No lookahead:** the expected industry return for month m uses only
  similar states' *subsequent* (s+1) returns with s+1 ≤ m−35 — all known at
  month-end m (§4). The z-score at m uses only trailing history.
- **Returns are monthly** (French library); the strategy's `AlgoResult`
  carries monthly `X`/`W` frames (not daily). `res._port_net` and
  `res._equity` hold the strategy's own accounting (used by `main()`).

## 4. Signal computation (per month-end m)

Constants: `Z_MONTHS = 120`, `SIM_WINDOW = 480`, `EXCLUDE_RECENT = 36`,
`SIM_FRAC = 0.20`, `COST_BPS = 0.0002` (2 bps on traded value).

Let the monthly index be `idx` (intersection of industry and market dates),
`n = len(idx)`, `zarr[m]` the market-state z-score, `iarr` the industry
return matrix.

**Step 1 — market state (z-score of Mkt-RF):**

z[m] = (MktRF[m] − mean(MktRF[m−119 … m])) / std(MktRF[m−119 … m], ddof=1)

i.e. a 120-month trailing rolling mean/std. Requires 120 valid months;
earlier z values are NaN.

**Step 2 — similarity candidates:**

cand = { s : m − 480 ≤ s ≤ m − 36 }  (inclusive both ends → 445 months)

- If `m − 480 < 0` → no signal at m (insufficient similarity history).
- Drop candidates with non-finite z; if fewer than `n_sim = 96` finite
  candidates remain → no signal at m.
- Distance: `dist(s) = |z[s] − z[m]|`; select the `k` smallest with a stable
  argsort, where **`k = max(1, int(len(cand) × 0.20))`** — i.e. 20% of the
  *actual finite candidate count* (445 → **k = 89** when all are finite).

**Step 3 — expected industry return (conditional mean):**

nxt = { s+1 : s ∈ similar } ∩ { ≤ m−1 }  (in practice all ≤ m−35)

exp_ret[j] = nanmean( industry_j return over months nxt )

If `nxt` is empty → no signal at m. Assets with positive expected return are
buys; negative are sells (long-short only). **Strict** `> 0` / `< 0`;
exactly 0.0 is neither bought nor shorted.

**Step 4 — weights, recorded at month m+1:**

- Long-only: `W[m+1, j] = 1/n_longs` for the `n_longs` industries with
  exp_ret > 0; if none qualify the row stays all-zero (= 100% cash).
- Long-short: longs get `+1/n_longs`, shorts get `−1/n_shorts` (each side
  sums to ±1.0 gross; zero-net; no cash leg). A side with no qualifiers
  gets zero weight on that side.
- If `m+1 ≥ n` (last month of the sample) the signal is discarded — no
  forward month exists to record it in.

**Step 5 — portfolio returns (monthly, strategy's own accounting):**

- Long-only: `gross = Σ_j W[j]·r[j]`; `w_cash = 1 − Σ_j W[j]`;
  `net = gross + w_cash·RF − COST_BPS·traded`.
- Long-short: `net = Σ_j W[j]·r[j] − COST_BPS·traded` (no cash leg).
- `traded = Σ_j |ΔW[j]|` per month (`W.diff().abs().sum(axis=1)`), with the
  first live month's traded value = `Σ_j |W[j]|` (entry pays full-notional
  cost via the `fillna`).
- `equity = cumprod(1 + net)` from the first month with any position.

**Step 6 — output trim:** `W = W.loc[first month with Σ|W| > 1e-12 :]` —
leading zero-weight months are dropped inside `run_monthly_direct`
(`held.idxmax():`).

## 5. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Similar-state selection | Stable argsort on \|z_s − z_m\|; exact distance ties broken by candidate order (chronological) |
| Buy/sell classification | Strict `exp_ret > 0` / `< 0`; 0.0 → neither |
| k (number of similar states) | 20% of finite candidates, `max(1, …)`; see §8 quirk |
| Empty qualifier set (long-only) | 100% T-bill (zero equity weights) |
| Empty long/short side | That side gets zero weight (other side unchanged) |

## 6. Warmup, validity, and start of track record

- No weights before the full lookback exists: z needs 120 months, the
  similarity window needs `m ≥ 480`. First signal month ≈ index 480 of the
  panel; the repo's FF monthly series begins 1963-07 → out-of-sample starts
  **2003-07** (weights recorded at 2003-08).
- No zero-filling through the warmup: pre-signal months are skipped in the
  loop and the leading zero rows are trimmed (§4 Step 6).
- Burn-in equivalent: 480 + 36 months of z-score history — the longest in
  the library.

## 7. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The full industry sleeve is re-selected
  every month-end.
- **Signal → execution (CODE-BUG — convention violation, see §8):** the
  code records the weights decided from month m's signal **at month m+1**
  (`W.iloc[m + 1]`). That is the strategy's *intended* effective month, and
  the strategy's own equity (`res._equity`, used by `main()`) applies those
  weights to month m+1's returns with **no further lag**. The runner,
  however, applies its Convention-A `B.shift(1)` to the monthly `B` frame —
  shifting by **one whole month** — so in the full-library run every
  allocation is held one month later than the strategy intends. Document
  the code as-is: intended = signal at m earns month m+1; runner = earns
  month m+2.

## 8. Known bugs / quirks (flagged, as coded)

1. **CODE-BUG — extra month of lag in the runner (convention violation).**
   The strategy places weights at the effective month (m+1) instead of the
   signal month m (Convention A: `B[t]` = decided at close t, runner shifts).
   The runner's `B.shift(1)` on the monthly index therefore double-applies
   the lag: runner-path positions earn from month m+2, while the strategy's
   own `res._equity` (and `main()`'s printed figures) reflect m+1. Same bug
   class as the Zweig inner-shift fixed Oct 15, 2026 (#150) — but here it is
   a one-*month* shift baked into the weight placement. The fix wave should
   record weights at the signal month m and let the runner's shift apply the
   single intended lag (or declare the monthly convention explicitly).
2. **Doc-vs-code: "96 similar states" vs 89.** The docstring says "similar
   states = 96 (20%)"; the code computes `k = int(len(cand) * 0.20)` on the
   445 actual candidates (480 − 36 + 1) → **89** states. `n_sim = 96` is used
   only as the minimum-finite-candidates gate. 89 is the actual behavior;
   the docstring's 96 is stale/wrong (20% of 480, ignoring the 36-month
   exclusion's effect on the pool size).
3. **Undeclared self-loading.** The runner builds and passes a SPY panel
   (from `required_tickers`) that `_load()` discards; the class neither sets
   `SELF_LOADING = True` nor overrides `prepare_panel`. Works today, but a
   future runner change to the panel contract could silently alter behavior.
4. **Stable-argsort tie order** for equidistant states is chronological
   (candidate array order) — deterministic, undocumented in the paper
   summary.

## 9. Worked example (schematic)

At month-end m = 2008-09 (index position ≥ 480), z[m] = +1.8 (strong
positive market state). Candidates s ∈ [m−480, m−36]; among the 445, the 89
with smallest |z_s − 1.8| are the similar states. Their subsequent-month
(s+1) industry returns average to exp_ret: say Energy +2.1%, Tech −0.4%,
Utilities +0.3%, … Long-only: equal-weight all industries with exp_ret > 0
(e.g. 22 of 48 → 1/22 ≈ 4.545% each), recorded at month m+1 = 2008-10, cash
sleeve 0. Long-short: same longs at +1/22 each plus shorts at −1/n_shorts on
the negative-expected industries; no cash leg. 2 bps paid on the month's
traded notional.

## 10. Reference results (for validation, not for fitting)

From the docstring SOURCE block (strategy's own accounting, 2 bps costs):

- `zakamulin_indrot_longonly`: **11.46% CAGR / 0.76 Sharpe / −50.72% MaxDD**
  (2003-08-01 → 2026-08-01)
- `zakamulin_indrot_longshort`: **3.76% / 0.30 / −54.73%** (same window)

**No published figure to validate against:** the paper's headline numbers
are paywalled (CXO findings section) — reported plainly, no replication
claim. (Note: these figures come from `main()`'s `res._equity` path, which
does NOT include the runner's extra month of lag — §8.1. Runner-path
figures will differ.)

## 11. Known deviations from the source summary

1. **48 industries vs 30:** the paper backtests 30 industries (robustness
   across 10/12/17/38/48 classifications); ours uses the 48-industry panel —
   one of the paper's own robustness universes.
2. **FF monthly RF as the risk-free leg** (our choice).
3. **2 bps transaction costs** (our assumption).
4. **OOS start 2003-07** because the repo's FF monthly series begins 1963-07
   (the paper used 1926+ CRSP data).

## 12. Pseudocode

```
INPUT: French-48 monthly industry returns I (T×48), Mkt-RF mkt (T), RF rf (T)
z[t] = (mkt[t] - mean(mkt[t-119..t])) / std(mkt[t-119..t], ddof=1)   # 120m
W = zeros(T, 48)
for m in 0..T-1:
    if z[m] is NaN: continue
    if m - 480 < 0: continue
    cand = [m-480 .. m-36] with finite z          # 445 max
    if len(cand) < 96: continue
    k = max(1, int(len(cand) * 0.20))             # 89 when all finite
    sim = k indices s in cand with smallest |z[s]-z[m]| (stable)
    nxt = [s+1 for s in sim if s+1 <= m-1]        # all known at m
    if empty: continue
    exp_ret[j] = nanmean(I[nxt, j])
    if m+1 >= T: continue
    if long_only:
        longs = [j : exp_ret[j] > 0]
        if longs: W[m+1, longs] = 1/len(longs)    # else: 100% cash
    else:
        longs  = [j : exp_ret[j] > 0];  W[m+1, longs]  = +1/len(longs)
        shorts = [j : exp_ret[j] < 0];  W[m+1, shorts] = -1/len(shorts)
W = W[first month with |W|>0 :]
# Strategy's own accounting (main()):
net[m] = Σ_j W[m,j]*I[m,j] (+ (1-ΣW[m])*rf[m] if long-only) - 0.0002*Σ_j|ΔW[m,j]|
equity = cumprod(1 + net)
# NOTE §8.1: the runner applies B.shift(1) on this monthly frame, adding
# one extra month of lag vs the accounting above.
```
