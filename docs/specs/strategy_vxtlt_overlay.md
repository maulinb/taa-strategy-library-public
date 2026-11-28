# Implementation Spec — ΔVXTLT Bond-Volatility Overlay on a 60/40

**File:** `strategy_vxtlt_overlay.py` (class `VxtltOverlay`)
**Sources:** QuantSeeker, "Can Bond Volatility Improve a 60/40
Portfolio?", 2026-10-04 — https://www.quantseeker.com/p/can-bond-volatility-improve-a-6040
(the buildable spec; full text saved at
`docs/literature/web/quantseeker-vxtlt-overlay/`, source.md + page-text.md).
Underlying paper: Siddartha Kodithyala & Riccardo Rebonato (2026),
"Can one volatility-manage fixed-income portfolios?", SSRN Working
Paper 7526798 (abstract saved at
`docs/literature/kodithyala_rebonato_2026_abstract.html`; PDF not
anonymously downloadable — see `docs/literature/DOWNLOAD_LOG.md`).
**Replication status:** VALIDATED replication of the post's execution
variant (a) — headline `vxtlt_c1` 10.20% / 0.78 / −25.24% vs claimed
10.40% / 0.80 / ~−25% (Dec 2013 – Sep 2026). This is NOT an exact
replication of the underlying paper (the post says so itself): the
post replaces the paper's MOVE index with VXTLT and its
constant-maturity Treasury portfolios with TLT, and uses only the
risk-reduction side of the signal. The MOVE modes are a **LABELED
DEVIATION** (D7) and are **MIXED/NEGATIVE** — they are not promotion
evidence.
**Promoted 2026-10-22** from
`research/sandbox/sandbox_strategy_vxtlt_overlay.py` (sandbox retained
as the build record; promotion was plumbing only — see §9).
**Spec scope:** the `VxtltOverlay` implementation and all 7 modes.
This strategy is **DAILY by design** (one-day holding logic), not
monthly.

## 1. Modes

`VXTLT_MODE_REGISTRY` is aliased as `MODE_REGISTRY`. Every mode is
its own row everywhere (mode-row rule).

| Mode | Vol index | Threshold c | Est. anchor | Evaluation start | Status |
|---|---|---|---|---|---|
| `vx6040_control` | ^VXTLT (unused) | None (no overlay) | 2012-12-01 | 2013-12-04 | Mandatory plain 60/40 control; the claim is relative to this |
| `vxtlt_c1` | ^VXTLT | z > 1.0 | 2012-12-01 | 2013-12-04 | **Headline** — post variant (a), c=1 |
| `vxtlt_c15` | ^VXTLT | z > 1.5 | 2012-12-01 | 2013-12-04 | Post variant (a), c=1.5 |
| `vxtlt_c2` | ^VXTLT | z > 2.0 | 2012-12-01 | 2013-12-04 | Post variant (a), c=2 |
| `move_c1` | ^MOVE | z > 1.0 | None (full history) | 2003-11-13 | **LABELED DEVIATION (D7)** — MIXED/NEGATIVE |
| `move_c15` | ^MOVE | z > 1.5 | None (full history) | 2003-11-13 | **LABELED DEVIATION (D7)** — MIXED/NEGATIVE |
| `move_c2` | ^MOVE | z > 2.0 | None (full history) | 2003-11-13 | **LABELED DEVIATION (D7)** — drawdown reducer only |

Per-mode registry entries carry: `label`, `vol_index`, `threshold`,
`est_start`, `tickers` (per-mode roles, §2), `citation`.

### Per-mode parameters (all modes share these unless listed above)

| Parameter | Value |
|---|---|
| Base weights | 60% SPY / 40% bond sleeve |
| Burn-in | 252 trading days of Δvol changes before the first z |
| Signal | z-scored daily change in the vol index (§4) |
| Cash yield | DTB3 − 50bp p.a., floored at 0, accrued /252 per trading day (D4) |
| Transaction cost | 2.5bp on the bond sleeve's value per exposure toggle (D5) |
| σ estimator | Expanding sample SD, ddof=1 (D6) |
| Leverage / shorting | None; bond sleeve never exceeds 40% |
| Rebalance | Monthly, to 60/40, at the last trading day of the month (§5) |

## 2. Universe (exact tickers and roles)

Per-mode `tickers` dict (identical in every mode except `vol_index`):

| Role | VXTLT modes | MOVE modes | Notes |
|---|---|---|---|
| `equity` | SPY | SPY | Never touched by the overlay |
| `bond` | TLT | TLT | The gated sleeve |
| `vol_index` | ^VXTLT | ^MOVE | Signal only; never held |
| `cash` | DTB3 | DTB3 | FRED 3-month T-bill rate (% p.a.); the cash asset the bond sleeve rotates into |

B/X columns: `["SPY", "TLT", "DTB3"]` — SPY and TLT are traded
assets; the `DTB3` column is the synthetic cash asset (its X is a
gross accrual relative, §7), not a price series.

## 3. Data inputs and point-in-time timing

**Panel contract: SELF-LOADING, daily.** The strategy ignores the
runner's panel entirely (`SELF_LOADING = True`; also
`PIT_MANAGED_UNIVERSE = True`, retained from the sandbox build, so
`Algo.prepare_panel` returns the runner panel untrimmed and unused).
`run(price_df=None)` loads its own daily panel from
`data/vxtlt_overlay_cache.csv` via `ensure_cache` at import
(registration: `"vxtlt_overlay_cache.csv" -> "pull_vxtlt_overlay.py"`
in `data/ensure_cache.py`, present since the sandbox build).
`DATA_SOURCES` declares `csv: ["vxtlt_overlay_cache.csv"]` (yahoo /
fmp / fred / parquet lists empty — all series arrive inside the one
cache file).

Cache columns (`Date, SPY, TLT, VXTLT, MOVE, DTB3`), built by
`data/pull_vxtlt_overlay.py`:

| Column | Source | Notes |
|---|---|---|
| SPY, TLT | Yahoo adjusted closes (total return) | From 2002-01-01 (D3) |
| VXTLT | Cboe official index-history CSV | 2004-01-02 →; Yahoo serves only 1d/5d for ^VXTLT (D1) |
| MOVE | Yahoo ^MOVE close | Yahoo history starts 2002-11-12 (index itself: 1988) (D7) |
| DTB3 | FRED DTB3 (% p.a.) | Business-day series |

Load (`_get_panel`): parse dates, sort, de-duplicate index,
normalize index to `datetime64[ns]` tz-naive, forward-fill `VXTLT`,
`MOVE`, `DTB3` (weekends/holidays, pre-inception gaps in the signal
series). SPY/TLT are not forward-filled.

**No pre-trim:** signals are computed on the full loaded panel and
the evaluation window is set by the strategy's own burn-in (§4) —
the estimation history before the evaluation start is load-bearing
(the expanding z-scores reach back to the estimation anchor), so no
panel trimming may occur before signal computation.

**PIT:** the z-score at close t uses Δvol observations through t,
standardized by the expanding mean/SD through t−1 only (§4). Prices
are adjusted closes known at t. DTB3 for day t accrues on day t
(sandbox convention, D4).

## 4. Signal computation (per trading day t)

For the mode's vol series `V` (VXTLT or MOVE):

1. Daily change: `ΔV_t = V_t − V_{t−1}`.
2. Expanding moments through t−1 only:
   `μ_{t−1} = mean(ΔV_s, s ≤ t−1)`, `σ_{t−1} = std(ΔV_s, s ≤ t−1, ddof=1)`
   (implemented as expanding mean/SD `.shift(1)` — the shift is the
   no-lookahead guarantee).
3. `z_t = (ΔV_t − μ_{t−1}) / σ_{t−1}`. z is NaN until 252 ΔV
   observations have been counted through t−1 (burn-in).
4. Estimation anchor (D2): for VXTLT modes the vol series is first
   restricted to observations on/after 2012-12-01 (first obs
   2012-12-03), so the first valid z — and the evaluation start for
   all VXTLT modes and the control — is 2013-12-04. MOVE modes use
   the full available history (no anchor); first valid z 2003-11-13.
5. Signal state: `active_t = (z_t > c)` for threshold modes; always
   False for the control.

## 5. Portfolio construction and execution timing

**Execution variant (a) — preserved exactly:** the signal at close t
sets the bond sleeve for session t+1 (full close-to-close return).
`in_cash_s = active_{s−1}` (with `in_cash` False on the evaluation
start day). This is the post's research execution ("not strictly
tradable" — signal and official close coincide); the tradable
variants (b) next-day open-to-close and (c) 15:45 ET intraday were
NOT built (no open/intraday VXTLT data in the repo).

Daily walk (evaluation window, starting equity 1.0, sleeves
`spy_v = 0.60`, `bond_v = 0.40`):

For each session s ≥ 1:
1. **Toggle/cost:** if `in_cash_s != in_cash_{s−1}`, charge the bond
   sleeve: `bond_v *= (1 − 0.00025)` (transaction at the prior
   close), increment the switch count. Consecutive signal days are
   one episode — cost is charged only on the state change (D5).
2. **Returns:** `spy_v *= (1 + r_SPY,s)`;
   `bond_v *= (1 + cash_daily_s)` if `in_cash_s` else
   `bond_v *= (1 + r_TLT,s)`, where
   `cash_daily_s = max(DTB3_s/100 − 0.005, 0) / 252`.
3. **Equity:** `eq_s = spy_v + bond_v`.
4. **Monthly rebalance:** if s is the last trading day of its month
   (next session is in a different month) and s is not the final
   session, reset `spy_v, bond_v` to 60/40 of `eq_s`. Monthly
   rebalances are NOT charged (D5).

No weights are emitted before the first valid z (no zero-filling
through the warmup): the result's index starts at the evaluation
start. The engine asserts `in_cash[1:] == active[:-1]` (lookahead
self-check).

## 6. Modes in detail

### vx6040_control
Threshold None; `active` always False; bond sleeve always in TLT.
Exists because the post's claim is relative to a plain 60/40 on the
same window/costs basis. Claim window: 8.82% / 0.67 / −27.65%
(claimed 8.99% / 0.68 / ~−27%).

### vxtlt_c1 (headline)
c = 1.0. Claim window: **10.20% / 0.78 / −25.24%** vs claimed
10.40% / 0.80 / ~−25%. Deltas vs control: CAGR +1.38pp (claimed
+1.41pp), Sharpe +0.12 (claimed +0.12), MaxDD +2.41pp (claimed
~+2pp). 544 toggles; bond sleeve in cash 10.2% of days; zero-cost
counterfactual 10.67% / 0.82 (costs drag ~0.47pp/yr). Mechanism:
TLT's mean daily return on the 329 cash days was −0.146% vs +0.024%
on held days.

### vxtlt_c15
c = 1.5. Claim window: 9.65% / 0.74 / −26.24%. 326 toggles; in cash
5.8% of days. No per-cell claim printed in the post's free text
beyond "all 9 overlays beat baseline".

### vxtlt_c2
c = 2.0. Claim window: 9.79% / 0.74 / −25.48%. 206 toggles; in cash
3.6% of days. (The post's printed c=2 numbers — 10.55% / 0.82 — are
for execution variant (b), reference only.)

All three VXTLT thresholds beat the control on CAGR, Sharpe AND
MaxDD in the claim window — the post's "all variants beat baseline"
claim holds for variant (a). Sub-periods (control → c1 CAGR):
2013–2019 10.77% → 11.61%; 2020 18.67% → 23.14%; 2021–2022
−5.90% → −3.83%; 2023–2026 11.48% → 12.52% — the variant-(a) edge
is not only 2020.

### move_c1 / move_c15 / move_c2 — LABELED DEVIATION (D7)
^MOVE in place of VXTLT, same rule and thresholds, no estimation
anchor, evaluation from 2003-11-13. MOVE is the paper's original
index but NOT the post's instrument: a yield-vol blend across
2y/5y/10y/30y Treasuries, not a TLT-options index; TLT is the long
end, where the paper's effect is weakest. **Verdict: MIXED/NEGATIVE
— kept labeled exactly as built; not promotion evidence.**

Own window 2003-11-13 → 2026-10-22 vs same-window control
(8.35% / 0.64 / −31.40%): move_c1 7.59% / 0.57 / −32.61% (worse on
all three), move_c15 8.12% / 0.62 / −31.52% (worse), move_c2
8.51% / 0.65 / −27.57% (return ~control, MaxDD +3.84pp better). On
the Dec-2013+ claim window: c1 7.56% / 0.56 and c15 8.44% / 0.63
both underperform the 8.82% / 0.67 control; c2 8.85% / 0.67 matches
it with MaxDD −23.75%. The MOVE gate at c=2 is a drawdown reducer,
not a return enhancer, on this host. Worst episode: the GFC —
move_c1 made the control's −31.40% drawdown worse (−32.61%):
stepping out of TLT after vol spikes during an equity-led,
flight-to-quality crisis forgoes the hedge.

## 7. Runner encoding (B / X)

`run()` returns `OverlayResults` with `equity` / `returns` /
`in_cash` / `z` / `n_switches` (the standalone accounting) **plus**
`B` and `X` so the runner's `(B.shift(1) * (X − 1)).sum(axis=1)`
reproduces the standalone equity exactly (max deviation ~1e-14,
asserted in `tests/test_vxtlt_overlay.py`):

- **B** (decision-date, Convention A — no inner shift): row at close
  of day d holds the drifted sleeve values after day d's month-end
  rebalance (if any), normalized to sum to 1, with the bond weight
  placed in `TLT` or `DTB3` according to the NEXT session's
  `in_cash` state (the signal decided at close d).
- **X**: gross relatives built from the same return series the
  engine traded on (`1 + r_SPY`, `1 + r_TLT`,
  `1 + cash_daily` for the DTB3 cash column). On toggle days the
  held bond asset's gross relative is multiplied by
  `(1 − 0.00025)`: the engine charges the 2.5bp cost on the sleeve's
  principal, which a pure weights encoding cannot express
  (documented in the strategy's SOURCE, promotion note (3)).

## 8. Deviations D1–D8 (summary; full text in the strategy SOURCE)

| # | Deviation |
|---|---|
| D1 | VXTLT from Cboe's official history CSV, not FirstRate Data (post's vendor) |
| D2 | Estimation anchored at 2012-12-01 (inferred from the post's Dec-2013 start + 252d burn-in). Sensitivity: full-Cboe-history z-scores give c1 9.73% / 0.74 / −25.15% — still beats control, edge roughly halves |
| D3 | Yahoo adjusted closes for SPY/TLT (repo convention) |
| D4 | Cash accrual (DTB3 − 50bp)/252, floored at 0; DTB3 forward-filled |
| D5 | 2.5bp per toggle on the sleeve; monthly rebalances uncharged; consecutive signal days = one episode |
| D6 | σ = sample SD (ddof=1) |
| D7 | MOVE modes: ^MOVE instead of VXTLT (labeled; MIXED/NEGATIVE) |
| D8 | Sharpe = daily excess-over-DTB3 × √252 (post's convention unstated) |

## 9. Promotion notes (sandbox → root, 2026-10-22)

Plumbing only; no rule, threshold, universe, or cadence change, and
variant (a)'s close-signal → next-session timing is preserved
exactly: (1) `SELF_LOADING` + `DATA_SOURCES` declared (cache
registration already existed); (2) `from_registry` / `__init__`
copy the registry dict incl. nested `tickers`; (3) B/X runner
encoding added (§7) — standalone equity/returns unchanged (root
standalone printout matches the sandbox line for line, full window
and claim window).

## 10. Validation snapshot (run 2026-10-22)

Claim window 2013-12-04 → 2026-09-30 (Sharpe = excess over DTB3):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| vx6040_control | 8.82% | 0.67 | −27.65% |
| vxtlt_c1 | 10.20% | 0.78 | −25.24% |
| vxtlt_c15 | 9.65% | 0.74 | −26.24% |
| vxtlt_c2 | 9.79% | 0.74 | −25.48% |

Full window (each mode's own start → 2026-10-22): control
8.96% / 0.68 / −27.65%; c1 10.33% / 0.79 / −25.24%; c15
9.79% / 0.75 / −26.24%; c2 9.93% / 0.76 / −25.48%; move_c1
7.59% / 0.57 / −32.61%; move_c15 8.12% / 0.62 / −31.52%; move_c2
8.51% / 0.65 / −27.57%.

Worst drawdown (all VXTLT modes + control): the 2022 rates bear —
peak 2021-12-27 → trough Oct 2022; control −27.65% (recovered
2024-09-12) vs c1 −25.24% (recovered 2024-06-04).
