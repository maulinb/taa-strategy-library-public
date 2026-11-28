# Implementation Spec — The Volatility Edge (Zarattini, Mele & Aziz 2025, dual-signal VIX ETN)

**File:** `strategy_volatilityedge.py` (class `VolatilityEdge`)
**Source:** Zarattini, Mele & Aziz (2025), "The Volatility Edge: A Dual
Approach for VIX ETNs Trading", Swiss Finance Institute Research Paper
No. 25-91, SSRN 5316487 (https://ssrn.com/abstract=5316487); rules
implemented from Concretum Group's writeup of the same-titled piece
(first author Carlo Zarattini is Concretum Group):
https://concretumgroup.com/the-volatility-edge-a-dual-approach-for-vix-etns-trading/;
rules writeup: https://concretumgroup.substack.com/p/automating-a-volatility-strategy
(IBKR automation article; rules fully transparent + public notebook).
Concretum writeup saved at `docs/literature/web/volatilityedge-concretum/source.md`.
**Replication status:** RULE REPLICATION of the paper's final
(dual-signal) strategy from the published rules; 5th place Quantpedia
Awards 2026. **Promoted 2026-10-17** (full §4.2 promotion checklist
followed; commit 5d4fed3). Validation: 16.31% CAGR vs paper 16.3%
(near-exact) on the clean Oct-2011→May-2025 window; Sharpe 0.82 vs
~1.0 (one-day execution delay vs the paper's same-day MOC).
**Spec scope:** the `VolatilityEdge` implementation and its 2 modes.

## 1. Modes

| Mode | `drift_band` | Rule |
|---|---|---|
| `ve_dual` | 0.02 | Headline dual-signal strategy: rebalance to target only when a leg drifts > 2pp from target (paper's churn control) |
| `ve_dual_dailyrebal` | 0.0 | Sensitivity variant: rebalance to target every day (quantifies what the 2% band saves in turnover) |

Identical signals, sizing, and instruments; only the rebalance trigger
differs. `VE_MODE_REGISTRY` is aliased as `MODE_REGISTRY`.

## 2. Universe (exact tickers and roles)

| Ticker | Role | Notes |
|---|---|---|
| `SPY` | signal only | eRV30 input (10d realized vol) |
| `VIX` | signal only | spot VIX; eVRP input and VIX/100 sizing input |
| `VIX3M` | signal only | term-structure leg (contango vs backwardation) |
| `SVXY` | short-vol leg | −0.5x inverse short-term VIX futures ETP |
| `VXX` | long-vol leg | 1x VIX short-term futures ETN |
| `VIXY` | synthetic/short-fallback leg | 1x VIX ST futures (also the long-vol fallback) |

B/X columns: `["SVXY", "VXX", "VIXY"]` only. Cash is implied: `1 −
Σ(ETN weights)`. There are no ticker roles in the registry (the
registry carries `label`, `drift_band`, `citation` only) — instrument
selection is hard-coded in `run()` per the documented D2 substitution
ladder (§4).

**Data:** self-loaded daily CSVs from `data/volatilityedge/`
(`ve_{VIX,VIX3M,SVXY,VXX,VIXY,SPY}_daily.csv`, Yahoo-sourced, built by
`data/volatilityedge/build_ve_data.py`); `DATA_SOURCES` declares them
under `csv` with empty yahoo/fmp/fred lists. `SELF_LOADING = True` —
`run()` ignores the runner's panel entirely (declare-then-use exempt).

## 3. Data inputs and point-in-time timing

- `_load_panel()`: reads the six CSVs (`close` column), drops rows
  missing VIX/VIX3M/SPY (signals must exist; ETN legs may be NaN
  pre-inception), then keeps **weekdays only** (`dayofweek < 5`) and
  replaces exact 0.0 prices with NaN.
- **eRV30(t)** = `std(SPY simple daily returns, trailing 10, ddof=1) ×
  √252 × 100` — annualized realized vol in VIX points, computed through
  day t.
- **eVRP(t)** = `VIX(t) − eRV30(t)` (the paper's construct: NOT the
  academic VRP = VIX² − realized variance, and not a trailing
  percentile).
- **Term structure:** `contango(t) ⟺ VIX(t) ≤ VIX3M(t)`
  (D3: exact tie → contango; "immaterial in practice").
- Signal at close t uses closes through t (PIT). The paper computes
  signals intraday (3:44 PM ET) and executes MOC the same day; **we
  compute on daily closes and apply at the NEXT close (D1 deviation)** —
  our reactions lag the paper by one trading day (expect
  underperformance in fast spike regimes, i.e. the long-vol leg).

## 4. Signal computation (per trading day t)

Regimes (evaluated on the signal date; execution t+1):

| Regime | Condition | Position |
|---|---|---|
| **R1** | `eVRP > 0` and contango | Short vol, FULL size |
| **R2** | `eVRP ≤ 0` and contango | Short vol, HALF size |
| **R3** | `eVRP ≤ 0` and backwardation | Long vol |
| **R4** | `eVRP > 0` and backwardation | Cash (row stays 0) |

**Sizing:** target vol notional = `VIX(t)/100` of portfolio.
- R1 full short via SVXY (−0.5x): dollar weight = **2 × VIX/100**.
  (D5: no weight cap — `2×VIX/100` exceeds 100% when VIX > 50;
  implemented literally as the stated rule has no cap; max observed
  weight reported in validation.)
- R2 half short: dollar weight = **1 × VIX/100** in SVXY.
- R3 long vol: dollar weight = **VIX/100** in VXX.
- Remainder always (implied) cash.

**Pre-inception instrument ladder (D2, all documented in code):**

| Period | Short leg (R1/R2) | Long leg (R3) |
|---|---|---|
| ≥ 2011-10-04 (SVXY_START) | SVXY | VXX only ≥ 2018-01-25, else VIXY |
| 2011-01-04 – 2011-10-03 | synthetic short via **negative VIXY weight**: full → `−1×` notional, half → `−0.5×` notional | VIXY |
| before 2011-01-04 | cash (row stays 0) | cash (row stays 0) |

Yahoo's VXX series starts 2018-01-25 (`VXX_YAHOO_START`); VIXY
(`VIXY_START` 2011-01-04) is the 1x long-vol fallback 2011→2018. The
paper backtests Jan 2008 → May 2025 with SVXY/VXX, but the paper's own
2008–2011 synthetic method is undisclosed — the 2008–2011 P&L
comparison is apples-to-oranges by construction. **Note:** the
synthetic short uses NEGATIVE VIXY dollar weights — the runner must
support negative weights.

**Costs:** 5 bps one-way on traded notional at each rebalance event
(D6, matching the paper's "5 bps per trade").

## 5. Portfolio construction and the drift-band rebalance loop

For each signal date t in chronological order:

1. Drift the currently-held weights `cur` through today's ETN returns:
   `cur = cur × (1 + r_t) / (1 + cur·r_t)` (weights as fractions of the
   new portfolio value); if the denominator ≤ 1e-12 (wiped out), restart
   flat.
2. Compare with the fresh target `tgt_t`; if `max|cur − tgt_t| >
   drift_band` (0.02 for `ve_dual`, 0.0 for the daily variant):
   rebalance to target and book `cost = 0.0005 × Σ|tgt − cur|`
   (traded notional).
3. Record the post-decision weight as `B[t]`.

- **B is decision-date** (the weight recorded for signal date t applies
  to returns of t+1). The standalone equity is computed internally as
  `port_ret = (B.shift(1) × etn_rets).sum(axis=1) − cost.shift(1)` —
  the cost of the decision at t is charged against t+1's return,
  consistent with next-close execution. The dataclass comment states B
  is "applied t → t+1 via shift in runner": **if the runner applies its
  own Convention-A shift to this B, that is the single correct shift
  (not an additional one)** — the internal `B.shift(1)` in `port_ret`
  is for the standalone equity calc only. Flagged for runner-path
  review: applying two shifts would double-lag.
- `X` = gross ETN returns (`1 + pct_change`, NaN→0 return) on the
  regime index.
- Cash leg is implicit; VIX > 50 can push SVXY weight > 100% (negative
  implied cash = margin), per D5.
- Warmup: eRV30 needs 10 SPY returns; `regime` is `dropna()`'d, so the
  first valid signal date is `regime.index.min()` (~10 trading days
  into the panel). `min_history_days = 15`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| `VIX == VIX3M` exactly | Contango (D3) |
| `eVRP == 0` exactly | R2 (short-half) if contango, R3 (long) if backwardation (`≤` goes to the negative side) |
| Drift exactly 2pp | No rebalance (strict `>`) |
| Duplicate index rows in CSVs | First kept |
| Zero prices in CSVs | Treated as NaN |

## 7. No additional gate

No recession gate. The dual (eVRP × term-structure) signal is the only
input.

## 8. Warmup, validity, and start of track record

- First valid signal ≈ 10 trading days after the panel start (eRV30
  warmup); `regime.dropna()` sets the effective start.
- Pre-2011-01-04: R1/R2/R3 all map to cash rows (no instrument) — the
  book is flat until VIXY exists.
- 2011-01-04 → 2011-10-03: synthetic short via negative VIXY.
- 2011-10-04 →: SVXY short leg live. Long leg fully live (VXX) from
  2018-01-25.

## 9. Rebalance schedule and execution timing

- **Frequency:** daily signal evaluation; actual trades only when a leg
  drifts > 2pp from target (`ve_dual`) or every day
  (`ve_dual_dailyrebal`).
- **Signal → execution:** signal at close t, executed at close t+1
  (one-day delay vs the paper's same-day MOC — D1). The returned B is
  decision-date (see the single-shift note in §5).
- **Return signature (QUIRK):** `run()` returns a custom
  `VolatilityEdgeResults` dataclass (`B`, `X`, `equity`, `regimes`) —
  NOT an `AlgoResult`. The runner/promotion path must handle this type
  explicitly.
- `__main__` prints per-mode CAGR/Sharpe/MaxDD, regime mix, SPY
  correlation, and max |weight|.

## 10. Worked example

Day t: VIX = 20, VIX3M = 22 (contango), SPY 10d realized vol = 12% →
eVRP = 20 − 12 = +8 > 0 → **R1** (short full).

- Notional = 20/100 = 0.20; SVXY target = 2 × 0.20 = **40%** of book,
  60% implied cash.
- If the held SVXY weight drifted to 43% through returns, |43% − 40%|
  = 3pp > 2pp → rebalance to 40%, book 5 bps × 3% traded notional,
  charged to t+1's return.

Day t: VIX = 45, VIX3M = 38 (backwardation), eVRP = −10 → **R3**:
VXX target = 45/100 = 45% (or VIXY pre-2018), 55% implied cash.

## 11. Reference results (for validation, not for fitting)

Measured 2026-10-17 (from the SOURCE block):

- **Clean window Oct 2011 → May 2025:** **16.31% CAGR / 0.82 Sharpe /
  −30.11% MaxDD** vs paper full-window 16.3% / ~1.0 (CAGR near-exact;
  Sharpe gap = D1 one-day delay + D2 pre-2011 synthetic; a same-day
  MOC-approx sensitivity run recovers Sharpe 1.02).
- **Paper window Jan 2008 → May 2025 (ours):** 12.57% / 0.77 (pre-2011
  short leg is the cash/synthetic fallback per D2).
- **Regime mix (ours):** R1+R2 89.2% / R4 7.2% / R3 3.6% vs paper 90%
  short / 6% cash / 4% long (signal logic replicates).
- Verdict in the docstring: VALIDATED on signal logic + tradeable
  window; recommend promotion (promoted 2026-10-17).
- Paper claims: Jan 2008 → May 2025, net of 5 bps/trade: 16.3% CAGR /
  Sharpe ~1.0 / ~15% equity correlation; regime mix 90/6/4.

## 12. Known deviations from the paper / assumptions (D1–D6)

1. **D1 (timing):** paper signals 3:44 PM ET, executes MOC same day; we
   signal on daily closes, execute next close (−1 day lag).
2. **D2 (pre-inception):** SVXY from 2011-10-04; before that synthetic
   short via negative VIXY (2011-01-04 →); cash before 2011-01-04.
   Long leg: VXX from 2018-01-25; VIXY 2011→2018; cash before 2011.
3. **D3 (tie):** VIX == VIX3M → contango.
4. **D4 (eRV30):** sample std (ddof=1) of SIMPLE daily returns.
5. **D5 (no cap):** 2×VIX/100 can exceed 100% (VIX > 50); implemented
   literally.
6. **D6 (costs):** 5 bps one-way on traded notional per rebalance.

## 13. Pseudocode

```
INPUT: daily closes VIX, VIX3M, SPY, SVXY, VXX, VIXY (self-loaded CSVs, weekdays only)
eRV30(t) = std(SPY rets, trailing 10, ddof=1) × √252 × 100
eVRP(t)  = VIX(t) − eRV30(t)
contango(t) = VIX(t) ≤ VIX3M(t)
regime(t) = R1 if eVRP>0 & contango; R2 if eVRP≤0 & contango;
            R3 if eVRP≤0 & backwardation; R4 if eVRP>0 & backwardation
notional(t) = VIX(t)/100
target(t): R1 → SVXY 2×notional (or VIXY −1×notional if no SVXY);
           R2 → SVXY 1×notional (or VIXY −0.5×notional if no SVXY);
           R3 → VXX notional (or VIXY notional if no VXX);
           R4 → 0 (cash);  pre-2011 R1/R2/R3 → 0
cur = 0
for t in regime dates:
    cur = drift cur through today's ETN returns (or flat if wiped out)
    if max|cur − target(t)| > drift_band:
        cost(t) = 0.0005 × Σ|target(t) − cur|;  cur = target(t)
    B[t] = cur
# B is decision-date; weight at t earns return of t+1 (single shift)
equity: r(d) = Σ B(d−1)·r_ETN(d) − cost(d−1)
```

**CODE QUIRKS (as-is):**
- `run()` returns `VolatilityEdgeResults`, not `AlgoResult` — the
  runner must special-case it.
- The "drift-band rebalancing, executed at next close" comment block is
  duplicated verbatim in the source.
- The docstring's `__main__` window note and the SOURCE block quote the
  same validation; the dataclass comment "applied t → t+1 via shift in
  runner" must be read as the ONE shift, not an additional one (§5).
