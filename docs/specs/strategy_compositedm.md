# Implementation Spec — Composite Dual Momentum (Antonacci)

**File:** `strategy_compositedm.py` (class `CompositeDualMomentum`)
**Source:** Gary Antonacci (2012), "Risk Premia Harvesting Through Dual
Momentum" (SSRN 2042750); AllocateSmartly's tracking
("Antonacci's Composite Dual Momentum"); PortfolioDB strategy card
(11.44% CAGR, Sharpe 0.82, max DD −13.52% over 54 years from 1972);
oronimbus pyTAA README (independent community spec of the identical rule
set, viewed 2026-10-11).
**Replication status:** verified replication (per AllocateSmartly
tracking of the paper; 12m formation, no skip month, four modules as
published). Ours (ETF era): 5.77% CAGR / 0.61 Sharpe (2008-05-30 →
2026-10-08) vs PortfolioDB 11.44% / 0.82 (54y from 1972); card 10Y CAGR
5.04% vs ours 5.77%.
**Spec scope:** the single mode `compositedm_standard`.

## 1. Modes

| Mode | Modules (25% each) | Lookback | Absolute filter |
|---|---|---|---|
| `compositedm_standard` | equities: SPY vs EFA; credit: HYG vs LQD; real_estate: VNQ vs REM; economic_stress: TLT vs GLD | 12 months | 12m return vs BIL (T-bills) |

One mode only. The four modules are independent sleeves of 25% each.

## 2. Universe (exact tickers and roles)

| Role | Tickers |
|---|---|
| equities module | `SPY` (US) vs `EFA` (EAFE) |
| credit module | `HYG` (high yield) vs `LQD` (intermediate credit) |
| real_estate module | `VNQ` (equity REITs) vs `REM` (mortgage REITs) |
| economic_stress module | `TLT` (long Treasury) vs `GLD` (gold) |
| cash (absolute filter + parking) | `BIL` |

`self.investable = sorted({8 module assets} | {BIL})` (sorted order —
matters for `idxmax` tie-breaking, §6). If any of the 9 is missing from
the panel → `ValueError`. Real ETF data only: HYG (2007), REM (2007),
BIL (2007) bind the window start.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for the 9 tickers from the runner's panel.
- **Signal calendar:** month-end = last row of each calendar month
  (`groupby(index.to_period("M")).tail(1)`).
- **Signals:** 12-month total returns `ret_lb = prices_m.pct_change(12)`
  for each of the 8 module assets plus BIL, computed on month-end closes.
- **Point-in-time:** at month-end T the 12m returns use closes ≤ T
  (T−12 through T).

## 4. Signal computation (per signal date T)

`slot = 1/4 = 0.25` per module. For each module pair:

1. `cands` = the pair's 12m returns with NaN dropped; `cash_ret` = BIL's
   12m return at T.
2. If `cands` is empty OR `cash_ret` is NaN → the module's slot goes to
   **BIL** (cash).
3. Else `winner` = the pair asset with the highest 12m return
   (`idxmax`).
4. **Absolute momentum filter:** if `winner_ret > cash_ret` (strict) →
   hold the winner at 0.25; else the module's slot goes to BIL.
5. Each module keeps its 25% slot even in cash — no re-concentration
   into the invested modules.

**Hard invariant:** every monthly row sums to 1.0 (atol 1e-10), else
`RuntimeError`.

## 5. Portfolio construction (per signal date T)

- 4 × 0.25 slots; each slot holds one module winner or BIL.
- Daily: monthly weights forward-filled onto the daily index from
  `compute_valid_start_date`; Convention A via the runner's `B.shift(1)`.
- Daily invariant re-checked (active rows sum to 1.0, atol 1e-10).
- 2026-10-13 audit fix (MINOR): removed the inner `.shift(1)` from
  `run_daily_direct`'s B_d construction — combined with the runner's own
  shift it double-lagged every signal by one extra trading day. B_d is
  now Convention-A signal-date weights.

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| Relative-momentum tie within a pair | `idxmax` → first in the sorted investable order |
| Absolute filter | Strict `winner_ret > cash_ret`; equality → BIL |
| Missing 12m return (either pair asset, or BIL) | Module slot → BIL |
| All four modules in cash | 100% BIL |

## 7. Gates/filters

- The per-module absolute-momentum filter vs T-bills IS the gate.
- No volatility, correlation, or drawdown filters.

## 8. Warmup, validity, and start of track record

- `compute_valid_start_date`: per asset, the 13th valid monthly
  observation (`lookback_months + 1`); the track record starts at the
  max across the 9 assets. Binding: HYG/REM/BIL (2007) → 2008-05-30
  (matches the CSV start).
- `run()` calls `strip_until_all_tickers_valid(S)` before
  `run_daily_direct` (same effective date).
- **Panel contract: DEFAULT (runner trims to common valid period) —
  benign.** The 12m absolute filter vs BIL binds the first live signal:
  no module can go risk until BIL itself has a 12m return, i.e. 12
  months after the trim date (BIL's inception). The pre-trim destroys no
  history any live signal could use.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at each month-end close.
- **Signal → execution:** Convention A — positions decided at T are
  held for the following month; the runner's `B.shift(1)` applies the
  one-day lag (earn from T+1, no lookahead).
- **Between signals:** weights held constant (forward-filled daily); no
  intra-month trading.

## 10. Worked example (illustrative)

At month-end T, 12m total returns: SPY +18%, EFA +9%, HYG +6%, LQD +4%,
VNQ +11%, REM −2%, TLT −5%, GLD +14%, BIL +4.5%.

- equities: winner SPY (18% > 4.5%) → 25% SPY.
- credit: winner HYG (6% > 4.5%) → 25% HYG.
- real_estate: winner VNQ (11% > 4.5%) → 25% VNQ.
- economic_stress: winner GLD (14% > 4.5%) → 25% GLD.
Portfolio: 25% each SPY/HYG/VNQ/GLD. (If TLT's −5% had "won" its pair,
the stress slot would go to BIL instead.)

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**:

- `compositedm_standard`: **5.51% CAGR / 0.69 Sharpe / −16.36% MaxDD**
  (2008-05-30 → 2026-10-16).

Compare: PortfolioDB card 11.44% / 0.82 / −13.52% (54 years from 1972 —
ours is the ETF era only, so the level difference is expected); card 10Y
CAGR 5.04% vs ours 5.77%. 1Y endpoint-sensitive: ours +5.8% (to Sep-2026)
vs published +18.3% (ours +23.0% to Dec-2025, +14.8% to Jun-2026).
The file docstring flags the Oct-13 double-lag fix: re-validate before
quoting its older figures (5.77%/0.61).

## 12. Known deviations from the paper

None material — implemented per AllocateSmartly's tracking of the
paper; module pairs and 12m lookbacks as published:
1. **Window:** ETF era only (2008-05-30 →); the paper/card spans 1972+.
2. **Execution:** month-end signals applied to the next month via the
   library's Convention A (no lookahead).

## 13. Pseudocode

```
INPUT: daily closes for SPY, EFA, HYG, LQD, VNQ, REM, TLT, GLD, BIL
ME = last trading day of each calendar month
ret12 = month-end closes .pct_change(12)
slot = 0.25
for each month-end T in ME:
    row = zeros(9)
    for pair in [SPY/EFA, HYG/LQD, VNQ/REM, TLT/GLD]:
        cands = ret12[pair] at T, dropna; cash = ret12[BIL] at T
        if cands empty or cash NaN: row[BIL] += slot; continue
        winner = argmax(cands)                      # ties → sorted order
        if cands[winner] > cash: row[winner] += slot   # strict
        else: row[BIL] += slot
    assert sum(row) == 1.0 (1e-10)
S = max over assets of 13th valid month-end (≈ 2008-05-30)
B_d = monthly weights ffilled on daily dates ≥ S; earn from T+1 (runner shift(1))
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
