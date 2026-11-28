# Implementation Spec — Golden Ratio Dual Gate (BestFolio)

**File:** `strategy_goldenratiodualgate.py` (class `GoldenRatioDualGate`)
**Source:** BestFolio Research, "A Backtest Has More Than One Start Date:
Golden Ratio Rolling Starts" (published 2026-08-19, updated 2026-10-18),
https://bestfolio.app/blog/golden-ratio-rolling-start-sensitivity ;
related full-rules article "The Golden Ratio Dual Gate, In Full";
strategy page https://bestfolio.app/strategies/golden-ratio-dual-gate .
Saved at `docs/literature/web/bestfolio-golden-ratio-dual-gate/`
(source.md + paper-page.md; practitioner web source, no PDF).
**Replication status:** Labeled reconstruction of a practitioner source
(NOT an academic paper). **Promoted 2026-10-21** at Maulin's direction
after re-validation reproduced the sandbox numbers exactly.
Validation: grdg_base 19.68% CAGR / Sharpe 1.00 / MaxDD −37.01%
(2008-04-04 → 2026-10-16, gross) vs published 20.5% CAGR / −37.3%
MaxDD — CAGR within 0.8pp, MaxDD within 0.3pp. VERDICT: VALIDATED.
**Spec scope:** the `GoldenRatioDualGate` implementation and both of
its modes. One row per mode everywhere (mode-row rule).

## 1. Modes

| Mode | `band_spy` | `band_tip` | Rule |
|---|---|---|---|
| `grdg_base` | 0.01 | 0.001 | Headline: daily SPY/TIP 200-day gates with ±1% / ±0.1% hysteresis; both-on → 50% UPRO + 10%×5 diversifiers; either-off → 20%×5 diversifiers; drift-until-flip; labeled pre-inception proxy chains |
| `grdg_noband` | 0.0 | 0.0 | Sensitivity: no hysteresis bands — gates flip at every SMA200 cross; quantifies what the bands save in churn (183 vs 101 flips, §5 definition; MaxDD −38.38% vs −37.01%) |

Identical gates, allocations, universe and execution; only the two
band parameters differ. `GRDG_MODE_REGISTRY` is aliased as
`MODE_REGISTRY`. Each registry entry carries its own `tickers` dict
(per-algorithm ticker roles), `band_spy`, `band_tip`, `label`,
`citation`.

## 2. Universe (exact tickers and roles)

Roles are identical in both modes:

| Role | Ticker | Use |
|---|---|---|
| `spy_gate` | SPY | Gate 1 input (close + 200-day SMA) |
| `tip_canary` | TIP | Gate 2 input (close + 200-day SMA) |
| `levered_equity` | UPRO | Levered leg — held ONLY in the both-gates-on mix (weight 0.50); weight 0.00 in the defensive mix |
| `momentum` | SPMO | Diversifier leg, held in both mixes (0.10 on / 0.20 off) |
| `small_value` | VBR | Diversifier leg, held in both mixes (0.10 on / 0.20 off) |
| `managed_futures` | DBMF | Diversifier leg, held in both mixes (0.10 on / 0.20 off) |
| `gold` | GLD | Diversifier leg, held in both mixes (0.10 on / 0.20 off) |
| `long_bonds` | TLT | Diversifier leg, held in both mixes (0.10 on / 0.20 off) |
| `momentum_proxy` | MTUM | Pre-inception proxy for SPMO (see §3) |
| `cta_proxy` | RYMFX | Pre-inception proxy for DBMF (see §3) |
| `cash` | — none — | No cash ticker and no cash leg exist in either mode; both mixes sum to 1.00 and the defensive mix IS the source's "cash" regime |

Two things in the registry are parameters, not ticker roles (listed
here so the table above is never misread as assigning them):
**band** — the gate hysteresis widths (`band_spy` / `band_tip` in §6);
**START_DATE** — the 2008-04-04 start bound (§4).

B/X columns (the held legs): `["UPRO", "SPMO", "VBR", "DBMF", "GLD",
"TLT"]`. SPY and TIP are signal-only (never held).

**Data:** self-loaded. `DATA_SOURCES` declares
`csv: ["taa_prices.csv", "grdg_cta_proxy.csv"]` with empty
yahoo/fmp/fred/parquet lists, and the class sets `SELF_LOADING = True`
— `run()` ignores the runner's panel (declare-then-use exempt).
`_load_panel()` reads SPY/TIP/UPRO/SPMO/VBR/DBMF/GLD/TLT/MTUM adjusted
(total-return) closes from `data/taa_prices.csv` and RYMFX from
`data/grdg_cta_proxy.csv` (both files fetched via `ensure_cache()`),
intersects the two indexes, and keeps weekdays only. File layouts
(exact): `taa_prices.csv` is read with `usecols=["Date"] + needed
tickers`, index parsed as dates, tz-stripped, de-duplicated
keep-first, sorted; `grdg_cta_proxy.csv` is a SINGLE-column file
(sole column `RYMFX`) and the code takes `rymfx.iloc[:, 0]` as the
series. `data/pull_grdg_inputs.py` builds ONLY the RYMFX cache
(registered in `data/ensure_cache.py`); `taa_prices.csv` is the
library's shared price cache. Because the panel is the intersection,
**the loaded panel starts 2007-02-22** (RYMFX's first row), whatever
earlier history `taa_prices.csv` holds. All datetime keys are
normalized to `datetime64[ns]` (`as_unit("ns")`) at load, on both
sides of every alignment.

## 3. Pre-inception proxy chains (labeled deviations, return-chained)

All chains splice RETURNS, never price levels. **The splices are NOT
pure date splices — they key on missingness, leg by leg, exactly as
implemented in `_leg_returns()`. A builder who splices on dates alone
will get different leg returns on the inception days (table below)
and on any post-inception gap day.**

- **UPRO (return-keyed):** use the real UPRO return on day t iff
  `pct_change(UPRO)_t is not NaN AND t ≥ 2009-06-23` (inception);
  otherwise use the synthetic `3 × SPY return_t − 0.89%/252`. Any
  later day whose real UPRO return is NaN (price gap) falls back to
  the synthetic leg the same way.
- **SPMO (price-keyed, two-level):** start from SPMO's own
  `pct_change`. Replace with MTUM's return iff
  `(SPMO price_t is NaN OR t < 2015-10-12) AND MTUM price_t is not NaN
  AND t ≥ 2013-04-18`. Then replace with SPY's return iff
  `SPMO price_t is NaN AND (MTUM price_t is NaN OR t < 2013-04-18)`.
  The replacement return is used as-is — it may itself be NaN (see
  2013-04-18 below). A post-inception SPMO price gap falls back to
  MTUM/SPY by the same predicates; a NaN SPMO *return* with the price
  present does NOT fall back (the leg stays NaN → 0 downstream, §5).
- **DBMF (price-keyed):** replace DBMF's `pct_change` with RYMFX's
  return (RYMFX's own `pct_change`, reindexed to the panel) iff
  `DBMF price_t is NaN OR t < 2019-05-08`. A post-inception DBMF price
  gap falls back to RYMFX the same way.
- VBR, GLD, TLT: plain `pct_change` of the panel prices, no proxy.

**Inception-day outcomes (verified on the actual panel, 2026-10-22):**

| Day | Leg | Code's leg return | Why / what a date-splice would take instead |
|---|---|---|---|
| 2009-06-23 (UPRO inception) | UPRO | **+0.2318%** (synthetic) | Real UPRO return is NaN on its first price day, so the return-keyed rule uses 3×SPY(+0.0785%) − 0.89%/252. A date-splice takes the real return = NaN/0. |
| 2013-04-18 (MTUM inception) | SPMO | **NaN** (→ 0) | SPMO price is NaN and MTUM's first price prints, so the MTUM replacement fires — but MTUM's own return that day is NaN. A date-splice reading "SPY before 2013-04-18" would take SPY's −0.6253%. |
| 2015-10-12 (SPMO inception) | SPMO | **NaN** (→ 0) | SPMO's first price prints, so the price-keyed MTUM predicate stops firing; SPMO's own return is NaN. MTUM returned +0.3820% that day and is NOT used. |
| 2019-05-08 (DBMF inception) | DBMF | **NaN** (→ 0) | DBMF's first price prints, so the price-keyed RYMFX predicate stops firing; DBMF's own return is NaN. RYMFX returned +0.2661% that day and is NOT used. |

Deviations, labeled D1–D5 in the module docstring: D1 execution
timing (source's engine timing undisclosed beyond "drift-until-flip-v1";
we use Convention-A signal dates, §5); D2 the proxy chains above are
ours — the source says "documented proxy chains" but does not publish
its exact chain (BestFolio's own ballast article confirms a Rydex fund
stood in for managed futures 2008→2020 before they switched to BTOP50,
which is not freely downloadable — hence RYMFX); D3 gate seeding (§4);
D4 total-return closes for gates and legs (source does not say whether
its SMAs are price- or TR-based); D5 no costs (base mode gross; the
source states no cost assumption).

## 4. Signal computation (per trading day t)

For each gate asset (SPY with band 1%, TIP with band 0.1% in
`grdg_base`; both bands 0 in `grdg_noband`):

- SMA200(t) = trailing mean of the adjusted close over the 200 prior
  ROWS of the loaded panel, computed through day t (PIT — closes
  through t only). "Rows of the loaded panel" is exact: the panel is
  the intersected, weekday-only calendar of §2, and the code is
  `rolling(200).mean()` with the default `min_periods=200` — a full
  200-observation window is required, and a NaN close inside the
  window makes that day's SMA NaN (the day then drops out of the
  signal dates).
- Gate state is a hysteresis (sticky) state machine:
  ON when close ≥ (1 + band) × SMA200; OFF when close ≤ (1 − band) ×
  SMA200; otherwise HOLD the prior state. **Band-0 equality case
  (exact):** with band = 0 the two thresholds coincide; the code
  assigns ON first and OFF second, so at close == SMA200 exactly the
  OFF assignment wins — for `grdg_noband`, ON ⟺ close **>** SMA200
  (strict). (Measure-zero on adjusted closes, but that is the rule.)
- Seeding (D3): on the first signal day (2008-04-04) each gate is
  seeded ON if close > SMA200, else OFF — but only if that day's close
  falls strictly between the bands; outside the bands the threshold
  rules above decide directly. The state machines are seeded at
  START_DATE on the sig_idx-sliced series (§5 compute order) — no
  hysteresis state from before 2008-04-04 is carried in. (Verified
  immaterial on current data: on 2008-04-04 SPY close/SMA200 =
  97.74/102.38, −4.5%, outside the −1% band → OFF either way; TIP =
  64.60/60.01, +7.6%, outside the +0.1% band → ON either way; running
  the gates both ways differs on 0 days.)
- Signal dates: days where BOTH SMAs are valid AND date ≥ 2008-04-04.
  **Exact reason the series starts 2008-04-04:** that date is the
  source's production backtest start (module constant
  `START_DATE = "2008-04-04"  # BestFolio production backtest start`).
  It is NOT a data-availability artifact: the loaded panel starts
  2007-02-22 (the RYMFX cache start truncates the intersection, §2)
  and both SMA200s are first valid on 2007-12-05 — the `START_DATE`
  bound is what binds. First signal date = 2008-04-04 exactly.
- **Warmup handling (exact):** the loaded panel's pre-2008 rows
  (from 2007-02-22) are used ONLY to warm up the 200-day SMAs. The
  output frames (B, X, equity, gates) are indexed by signal dates
  only — there are no rows at all before 2008-04-04: no zero-filled
  rows, no partial rows, nothing to "skip" downstream.

`both_on(t)` = SPY gate ON **and** TIP gate ON.

**Gate output contract (exhaustive — the code has exactly two target
mixes and no third state):**

| (a) SPY gate | (b) TIP gate | Target mix |
|---|---|---|
| ON | ON | leveraged mix: UPRO 0.50 + 0.10 × 5 diversifiers |
| OFF | ON | defensive mix: 0.20 × 5 diversifiers, UPRO 0 |
| ON | OFF | defensive mix: 0.20 × 5 diversifiers, UPRO 0 |
| OFF | OFF | defensive mix: 0.20 × 5 diversifiers, UPRO 0 |

## 5. Portfolio construction and execution

Target mixes:

| State | UPRO | SPMO | VBR | DBMF | GLD | TLT |
|---|---|---|---|---|---|
| both on | 0.50 | 0.10 | 0.10 | 0.10 | 0.10 | 0.10 |
| either off | 0.00 | 0.20 | 0.20 | 0.20 | 0.20 | 0.20 |

The UPRO leg is the ONLY thing that changes between regimes.

**Drift-until-flip execution:** positions are NOT rebalanced on a
calendar schedule. The held-weight vector `cur` starts as ALL ZEROS
before the first signal date. Each signal date t, in order:
(1) **Drift:** `r_t = legs[t]` with **NaN leg returns replaced by 0**
(this NaN→0 rule applies in the drift step — leg returns ARE NaN on
the §3 inception days, inside the backtest); portfolio drift return
`rp = Σ_i cur_i · r_t,i`; new weights `cur_i ← cur_i · (1 + r_t,i) /
(1 + rp)` — EXCEPT if `1 + rp ≤ 1e-12`, `cur` is reset to all zeros.
(2) **Flip check:** if `both_on[t]` differs from the previous signal
date's state (the first signal date always counts as a flip), set
`cur` to the new target mix. `B[t]` is the resulting post-decision
weight on signal date t.

**Timing / response lag (exact, one trading day — read carefully):**
the gate state for day t is computed from day t's OWN close and day
t's OWN SMA200 (both through t; no earlier-day inputs, no second lag).
`B[t]` is the post-decision weight at close t. Portfolio accounting —
inside `run()` for the standalone equity, and identically in the
library runner — is `(B.shift(1) * leg_returns)`, so `B[t]` earns day
**t+1**'s leg returns. Equivalently: the weights that earn day d's
return were decided at close d−1 from close(d−1) vs SMA200(d−1). The
response lag is exactly ONE trading day in both formulations; the
strategy does not shift B internally beyond this single accounting
shift, and the runner applies the same single shift (no double lag).

**Result frames (exact):** `X = 1 + leg_returns` has EXACTLY the same
six columns as B — `["UPRO", "SPMO", "VBR", "DBMF", "GLD", "TLT"]` —
no more, no fewer (NaN leg returns → 0 in X). The gate assets SPY and
TIP never appear in B or X; they exist only in `res.gates`. The runner
recomputes `(B.shift(1) * (X − 1)).sum(axis=1)` from these frames and
reproduces the standalone equity to <1e-6 (asserted in the CI test).
In the internal equity the code is, verbatim:
`port_ret = (B.shift(1) * legs).sum(axis=1).fillna(0.0)` — the pandas
sum skips NaN legs (a NaN leg contributes 0), and the trailing
`.fillna(0.0)` zeroes the first signal date's return (its shifted B
row is all-NaN, so the sum is 0 there anyway). `equity =
(1.0 + port_ret).cumprod()` therefore **starts at exactly 1.0**
(verified by execution: equity[0] = 1.0, and B / X / equity / gates
all have identical length and index).

**Return object / API (exact):** `run()` returns
`GoldenRatioResults(B, X, equity, gates)` — all four frames indexed
by signal dates only. `gates` is a DataFrame with boolean columns
`spy_on`, `tip_on`, `both_on`. The flip count is exposed as
`algo._last_flips` after a run. `__init__` defaults:
`band_spy=0.01, band_tip=0.001, mode="grdg_base"`, and the base-class
`min_history_days=200`. `from_registry(mode)` lower-cases the mode
key, raises `ValueError` on an unknown key, pops any `mode` kwarg,
and constructs from the registry entry's `band_spy`/`band_tip`.
"Both-on %" figures in this spec are shares of the 4,664 signal
dates (2008-04-04 → 2026-10-16).

**Uninvested remainder:** none. Both target mixes sum to exactly 1.00
(leveraged: 0.50 + 5×0.10; defensive: 5×0.20), so every state is fully
invested and there is no residual cash weight in either mix. (The
source's "cash" regime IS the defensive mix.)

**Costs:** none in either mode (D5, gross — matching the source, which
states no cost assumption). **"Flips" (exact definition):** the
code's counter increments on every change of the `both_on` state
INCLUDING +1 for the first signal date (initial establishment) — it
is NOT a count of individual SPY/TIP gate transitions. Flips: 101 in
`grdg_base`, 183 in `grdg_noband` over 2008-04-04 → 2026-10-16;
both-on 61.2% of signal dates in `grdg_base`.

**Panel contract:** the strategy is SELF_LOADING and loads its full
untrimmed panel itself (taa_prices intersected with the RYMFX cache,
weekdays only); it does not use the runner's panel, so the runner's
default common-valid-period trim does not apply to it. **Compute
order (exact, as implemented in `run()`):** (1) load the panel
(§2 — the intersection starts 2007-02-22);
(2) compute `spy_sma = spy.rolling(200).mean()` and
`tip_sma = tip.rolling(200).mean()` (default `min_periods=200`) on
the loaded panel series — its pre-2008 rows are used here, for SMA
warmup only; (3) build `sig_idx` = dates where both SMAs are valid AND
date ≥ START_DATE (2008-04-04); (4) call `_hysteresis_gate` on the
**sig_idx-sliced** close and SMA series — each gate's hysteresis state
is therefore seeded on the first signal date (2008-04-04, per D3) and
carries NO pre-start gate state; (5) build leg returns, slice to
sig_idx, run the drift-until-flip loop. Warmup history is never
trimmed before the SMA computation, and no gate state from before
2008-04-04 enters the result.

## 6. Per-mode parameter tables

### `grdg_base`
| Parameter | Value |
|---|---|
| band_spy | 0.01 (±1%) |
| band_tip | 0.001 (±0.1%) |
| SMA window | 200 trading days (both gates) |
| Risk-on mix | UPRO .50 / SPMO .10 / VBR .10 / DBMF .10 / GLD .10 / TLT .10 |
| Risk-off mix | SPMO .20 / VBR .20 / DBMF .20 / GLD .20 / TLT .20 |
| Rebalance | On gate flips only (drift-until-flip) |
| Weights policy | Drift-until-flip (see §5): between flips, held weights drift with the leg returns (renormalized by the portfolio return each day); on a `both_on` flip — and on the first signal date, which always counts as a flip — weights reset to the new target mix. No calendar rebalancing. |
| Costs | 0 (gross) |
| Measured (2008-04-04→2026-10-16) | 19.68% CAGR / 1.00 Sharpe / −37.01% MaxDD (trough 2020-03-18); both-on 61.2%; 101 flips (§5 definition: both_on changes incl. initial establishment) |

### `grdg_noband`
| Parameter | Value |
|---|---|
| band_spy | 0.0 |
| band_tip | 0.0 |
| SMA window | 200 trading days (both gates) |
| Risk-on / risk-off mixes | Same as `grdg_base` |
| Rebalance | On gate flips only (drift-until-flip) |
| Weights policy | Drift-until-flip (see §5): between flips, held weights drift with the leg returns (renormalized by the portfolio return each day); on a `both_on` flip — and on the first signal date, which always counts as a flip — weights reset to the new target mix. No calendar rebalancing. With zero bands the gates flip at every SMA200 cross, hence 183 flips vs 101 in `grdg_base`. |
| Costs | 0 (gross) |
| Measured (2008-04-04→2026-10-16) | 19.66% CAGR / 0.99 Sharpe / −38.38% MaxDD; both-on 61.5%; 183 flips (§5 definition) |

## 7. Validation summary

| Check | Ours | Published | Verdict |
|---|---|---|---|
| Headline CAGR (2008-04-04→2026-10-16) | 19.68% | 20.5% | within 0.8pp |
| Headline-window CAGR (→2026-07-31) | 19.89% | 20.7% ("through late July 2026") | within 0.8pp |
| MaxDD | −37.01% | −37.3% | within 0.3pp |
| Band value | noband: −0.02pp CAGR, −1.37pp MaxDD, +82 flips | bands claimed anti-churn | replicates |

Re-validated 2026-10-21 on promotion: sandbox `__main__` reproduced
every number above exactly; root file is a promotion-only copy (no
logic change).

**Library runner (2026-10-21, scoped run):** both modes OK, 0
unexpected omissions —
`data/final_summary_report.strategy_goldenratiodualgate.csv`:
grdg_base 19.66%/0.98/−37.01%, grdg_noband 19.63%/0.98/−38.38%
(2008-04-04→2026-10-20).

## 8. Dashboard / site-data path

`data/rebuild_site_data.py` builds the dashboard data
(`library_strategy_detail.json` / `library_master.json`) from three
inputs, all of which now cover this strategy:

1. **Registry scan** — `build_mode_index()` AST-scans every root
   `strategy_*.py` `*REGISTRY*` dict: `GRDG_MODE_REGISTRY` (aliased
   `MODE_REGISTRY`) is picked up automatically; each mode is its own
   entry (modes are never collapsed).
2. **Paper map** — `load_paper_map()` reads
   `data/paper_algorithm_map.csv`: one row per mode (grdg_base,
   grdg_noband), added on promotion.
3. **Equity curves** — columns of `data/equity_curves.parquet`, written
   by library runs. The two grdg columns enter the parquet at the next
   full-library run; per AGENT_PROCEDURES §10.3 the site-data rebuild
   is the gated final step of a full run, so the dashboard detail
   entries appear then (a scoped-run rebuild would rewrite the tracked
   JSONs without the full-run parquet and is deliberately NOT done at
   promotion time).
