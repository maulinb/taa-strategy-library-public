# Implementation Spec — Defensive Rotation (BestFolio, default variant)

**File:** `strategy_defensiverotation.py` (class `DefensiveRotation`)
**Source:** BestFolio Research (2026), "Defensive Rotation" strategy card
(https://bestfolio.app/strategies/defensive-rotation, published Oct 7,
2026); companion piece "Ballast: the right sleeve with no stocks in it
depends on what sits next to it" (Oct 9, 2026 — 250 sleeves tested, 7
published).
**Replication status:** verified for `defrot_default`. The six ballast
modes are the sandbox sleeves, folded 2026-11-10 (five modes) plus the
Defense First risk-off leg, added 2026-11-14 for issue #69.
**Spec scope:** `defrot_default` plus the six ballast modes in
`DEFROT_MODE_REGISTRY`.

## 1. Modes

| Mode | Rule |
|---|---|
| `defrot_default` | 100% of IEF, TIP, or BIL with the highest trailing 12-month total return. Last trading day of the month. Unchanged by the fold. |
| `defrot_top2_6040` | Top two of IEF/TIP/BIL by 12-month return, 60/40. |
| `defrot_ief_or_bills_12m` | 100% of IEF or BIL by 12-month return. |
| `defrot_haa_riskoff` | 100% of IEF or BIL by the equal-weight 1/3/6/12-month score. |
| `defrot_ballast_701515` | 70% of the IEF/BIL 12-month winner, 15% GLD, 15% chained managed futures (KMLM, else DBMF, else RYMFX scaled by 1.2). |
| `defrot_trend7` | IEF, TLT, TIP, GLD, managed futures, DBC, and UUP. Each 1/7 sleeve is the asset when the month-end close is above its 10-month average, otherwise BIL. |
| `defrot_defensefirst_riskoff` | Carlson Defense First risk-off leg: rank TLT/GLD/DBC/UUP by the 13612 score, 40/30/20/10 by rank; a slot whose asset scores below BIL's 13612 goes to BIL (not SPY). |

The ballast paths keep the sandbox's `resample("ME")` labels so the
folded sleeves match that file's weights. `defrot_default` still uses
the last trading day in the month (`groupby` tail). The Defense First
leg is the exception: it was never in the sandbox, so it uses
last-trading-day month-ends (`groupby` tail) — the canonical Defense
First convention — not the sandbox calendar labels. Its monthly weights
are byte-identical to `strategy_defensefirst.py`'s canonical signals
with the SPY fallback mapped to BIL (223/223 months, max diff 0.0).

`from_registry` also accepts per-call `funds` / `lookback_months`
overrides; the runner uses registry defaults. `PRICE_TYPE = "absolute"`.

## 2. Universe (exact tickers and roles)

**Ballast funds (3):** `IEF` (intermediate Treasuries), `TIP` (TIPS),
`BIL` (T-bills). A ballast sleeve with **no stocks in it**, built to sit
next to a portfolio at a fixed weight. All three are equal candidates;
there is no separate cash leg (BIL doubles as the T-bill candidate).

Module tickers (`DATA_SOURCES` yahoo): `["BIL", "DBC", "DBMF", "GLD",
"IEF", "KMLM", "RYMFX", "TIP", "TLT", "UUP"]`. The extra names are the
ballast sleeves' holdings: `GLD` (gold), `TLT` (long Treasuries),
`DBC` (commodities), `UUP` (dollar), and the managed-futures chain
`KMLM` / `DBMF` / `RYMFX` (the "mf" role — chained, RYMFX leg back to
2007). Each mode holds only its own `tickers` / `funds` (per-mode roles
in §1); the runner still puts all ten names in every mode's panel,
which is what made the default panel trim bind on KMLM — see §8.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes (total-return; adjusted).
- **Monthly grid:** `groupby(index.to_period("M")).tail(1)` — the last
  panel row of each calendar month.
- **Signal:** trailing 12-month total return per fund,
  `mom12 = prices_m.pct_change(12)` (index-preserving).
- **Signal → execution:** monthly signals on month-end closes; positions
  applied to the NEXT month — Convention A: `run_daily_direct` returns
  decision-date weights and the runner's `B.shift(1)` applies the one-day
  execution lag (fixed 2026-10-13; previously an inner `.shift(1)`
  double-lagged signals to t+2 under the runner).
- **Real ETF data only (no synthetics):** BIL starts May 2007, so the
  window begins there; the card's pre-2007 history uses mutual-fund
  stand-ins (IEF→VFITX, TIP→VIPSX/PRTNX) which are NOT implemented here.

## 4. Signal computation (per month-end T)

For each month-end T:

srow = mom12(T) with NaNs dropped (funds lacking 12m of history are
excluded from contention that month).

- If srow is empty (no fund has a valid 12m return — pre-start only):
  park **100% in the last fund, BIL** (T-bills). (`run()` strips leading
  history anyway, so this branch never affects the live track record.)
- Else: **winner = fund with the highest 12m total return**;
  w[winner] = 1.0, others 0.

Every monthly row must sum to exactly 1.0 (tolerance 1e-10) or the run
raises `RuntimeError` — never a silent renormalize. The same sum-to-1
check is applied to the active daily rows.

## 4b. Signal computation — Defense First leg (per month-end T)

Momentum is Carlson's 13612: `MOM(T) = (r1 + r3 + r6 + r12) / 4` on
last-trading-day month-end closes, computed for TLT, GLD, DBC, UUP,
and BIL. A month is usable only if all five momenta are valid;
otherwise it is skipped (no signal row). Rank the four defensive
assets by MOM(T) descending; ties break deterministically by ticker
ascending (stable sort on the pre-sorted ticker list — canonical spec
§6). Allocate 40/30/20/10 by rank: for each rank slot, if the asset's
momentum is strictly less than BIL's momentum, the slot goes to BIL;
equality stays in the defensive asset. Every signal-date row sums to
exactly 1.0 (tolerance 1e-10) or the run raises `RuntimeError`.

## 5. Portfolio construction (per signal date T)

- 100% of the sleeve in the single highest-12m-momentum fund (IEF, TIP,
  or BIL). No splitting, no scaling, no leverage.
- Held for the full next month; re-selected every month-end.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| 12m-return tie for first | `sort_values(ascending=False).index[0]` — **pandas default quicksort; tie order is NOT deterministic** — flagged ambiguity (ties are rare with real return data) |
| No fund with valid 12m return | 100% BIL (last fund) |
| Missing required column | Hard `ValueError` |
| Monthly/daily weights ≠ 1.0 | Hard `RuntimeError` (tol 1e-10) |

## 7. Gates/filters

None — no absolute-momentum gate, no trend filter. When all three funds
are falling, the strategy still holds 100% of the least-bad one
(relies on relative momentum, not a cash filter).

## 8. Warmup, validity, and start of track record

- `min_history_months = lookback_months + 1 = 13` (class-level).
- A fund needs 13 monthly observations for its first 12m return
  (`compute_valid_start_date`: per fund, the 13th valid month-end; start
  = the max across funds). The binding ticker is **BIL** (inception
  2007-05-30) → first live signal month-end **2008-05-30**.
- `run()` strips the panel to the first all-valid date
  (`strip_until_all_tickers_valid`), then `run_daily_direct` trims the
  daily panel to the valid start date; monthly weights are ffilled onto
  the daily index from there.
- **Panel contract:** OVERRIDE — `prepare_panel` returns the panel
  UNTRIMMED (fixed 2026-11-14; same pattern as `strategy_cashtrigger` /
  `_DMSBlendBase` #6). The old DEFAULT contract was wrong here: ticker
  discovery puts all ten module tickers (incl. KMLM, DBMF, RYMFX) in
  every mode's panel, so the default dropna trim bound on KMLM's
  2020-12-02 inception and every mode's runner row started 2021-12-31
  (trend7 2021-09-30) instead of its true 2008 start — a regression
  introduced by the 2026-11-10 ballast fold, which added KMLM to the
  module. The modes compute rolling indicators on full history and trim
  their own track records: `_ballast_run` strips to the mode's own
  investable tickers (the MF chain gives ballast_701515 / trend7 full
  history via RYMFX), `run()` strips `defrot_default` to its own funds,
  and each mode's valid-start computation enforces its 13m/10m warmup.
  True runner starts after the fix: default 2008-05-30; top2, ief-or-
  bills, haa, ballast, defensefirst 2008-06-02; trend7 2008-02-29.

## 9. Rebalance schedule and execution timing

- **Monthly, full rotation:** 100% re-selected every month-end.
- **Convention A:** `run_daily_direct` returns decision-date monthly
  weights ffilled to daily; the runner applies `B.shift(1)` for the
  one-day execution lag. (Pre-2026-10-13 the inner shift double-lagged —
  fixed; the file header notes the old figures need re-validation, and
  §11 gives the post-fix Oct 17 run.)

## 10. Worked example (illustrative, not backtest output)

At month-end T, trailing 12m total returns: IEF +4.2%, TIP +6.8%,
BIL +4.9%. Winner: **TIP** → 100% TIP for the next month (effective the
next trading day, held all month). Next month-end the three 12m returns
are recomputed and the sleeve rotates again — toward T-bills whenever
bonds/TIPS are the laggards.

## 11. Reference results (for validation, not for fitting)

Runner rows after the 2026-11-14 panel-trim fix (trial 2026-11-15,
`--strategy strategy_defensiverotation`, data through 2026-11-13;
before the fix every mode started 2021-12-31 except trend7 2021-09-30):

| Mode | Start | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `defrot_default` | 2008-05-30 | 3.30% | 0.62 | −10.40% |
| `defrot_top2_6040` | 2008-06-02 | 2.63% | 0.57 | −7.17% |
| `defrot_ief_or_bills_12m` | 2008-06-02 | 3.26% | 0.63 | −10.40% |
| `defrot_haa_riskoff` | 2008-06-02 | 2.74% | 0.52 | −10.42% |
| `defrot_ballast_701515` | 2008-06-02 | 3.90% | 0.74 | −9.98% |
| `defrot_trend7` | 2008-02-29 | 3.09% | 0.62 | −9.62% |
| `defrot_defensefirst_riskoff` | 2008-06-02 | 4.96% | 0.58 | −15.23% |

- `defrot_default`: **3.30% CAGR / 0.62 Sharpe / −10.40% MaxDD**
  (2008-05-30 → 2026-11-13, runner row after the panel-trim fix).

- `defrot_defensefirst_riskoff`: **4.96% CAGR / 0.58 Sharpe /
  −15.23% MaxDD** (2008-06-02 → 2026-11-13, runner row after the
  panel-trim fix, Convention A). Blog: 6.5% / −15.0% (2004+,
  stand-ins). Prior pre-code figure: 4.91% / 0.56 / −17.04%
  (2008-06-02 → 2026-10-09). The frozen-panel 5.08% / 0.66 figure is
  superseded by the runner row (same −15.23% MaxDD; CAGR/Sharpe
  differ on data vintage). The CAGR gap to the blog is window-driven
  (ours starts 2008, misses 2004–2008) plus the BIL fallback (A2)
  instead of the card's SPY fallback. Worst episodes (measured):
  Jul–Sep 2008 −15.23% (recovery Mar 2011); Sep 2011–Mar 2014 −14.62%
  (recovery Jul 2016); Jun 2022–Oct 2023 −12.51% (recovery Aug 2024).
  Calendar 2022 +7.93%.

Card statistics (with mutual-fund stand-ins back to 1974, for context):
7.37% CAGR, −12.06% MaxDD, 1974-02-28 → 2026-10-08; trailing 12m 1.09%.
The library window starts at BIL's inception (real-ETF-data-only rule).

## 12. Known deviations

1. **Six ballast modes are in the file; the Defense First leg was
   added 2026-11-14 (issue #69).** The paper map used to name six
   sleeves the code did not have. Folded from
   `research/sandbox/sandbox_strategy_defrot_ballast.py` on 2026-11-10,
   under the names the sandbox actually ran:
   - `defrot_top2_6040`
   - `defrot_ief_or_bills_12m` (the paper map used to say `defrot_ief_bil`)
   - `defrot_haa_riskoff`
   - `defrot_ballast_701515` (the paper map used to say `defrot_70_15_15`)
   - `defrot_trend7` (the paper map used to say `defrot_trend_basket`)

   `defrot_defensefirst_riskoff` was NOT in the sandbox: it was built
   directly in this file on 2026-11-14 (issue #69) from Carlson's
   "Defense First" (Thomas D. Carlson, 2025;
   `docs/literature/14_carlson_defense_first.pdf`, spec
   `docs/specs/strategy_defensefirst.md`). It follows the canonical
   rule exactly — 13612 momentum, 40/30/20/10 by rank, strict-less-than
   BIL hurdle, deterministic ticker-ascending tie-break — with the
   single ballast adaptation that below-hurdle slots go to BIL, not
   SPY (paper-map deviation A2: no stocks in ballast). It uses
   last-trading-day month-ends, not the sandbox calendar labels.
   `defrot_default` is unchanged. A frozen-panel check requires its
   weights and equity to match the pre-fold file to 1e-9.
2. **Pre-2007 history:** the card's 1974+ backtest uses mutual-fund
   stand-ins; this implementation uses real ETFs only (window from BIL
   inception).
3. **Tie order** for the monthly winner is not deterministic (§6).
4. Execution timing: Convention A (t+1) per library convention.

## 13. Pseudocode

```
INPUT: daily closes for IEF, TIP, BIL (runner panel UNTRIMMED — prepare_panel override; run() strips to the mode's own funds, BIL binds)
M = last panel row of each calendar month
mom12 = M.pct_change(12)
start = max over funds of (13th valid month-end)     # = 2008-05-30 (BIL binding)
B = zeros/NaN (months x 3)
for each month-end T:
    srow = mom12(T).dropna()
    if srow empty: winner = BIL                       # pre-start only
    else: winner = argmax(srow)                        # highest 12m total return
    B[T, winner] = 1.0
    assert sum(B[T]) == 1.0 (tol 1e-10)
# daily: trim to start, ffill monthly weights
# consumer: B.shift(1) — the month-end pick takes effect the next trading day

Defense First leg (`defrot_defensefirst_riskoff`, per month-end T):
```
M = last trading-day row of each calendar month (groupby tail(1))
MOM(T) = (r1 + r3 + r6 + r12) / 4 for TLT, GLD, DBC, UUP, BIL
skip T unless all five MOM(T) are valid
rank the four defensive assets by MOM(T) desc, ties by ticker asc
for (slot, asset) in zip((0.40, 0.30, 0.20, 0.10), ranked):
    dest = BIL if MOM[asset](T) < MOM[BIL](T) else asset   # strict <; equality stays defensive
    B[T, dest] += slot
assert sum(B[T]) == 1.0 (tol 1e-10)
# daily: trim to valid start (BIL binds, 2008-05-31), ffill monthly weights
# consumer: B.shift(1) — the month-end pick takes effect the next trading day
```
