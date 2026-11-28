# Implementation Spec — DMS Bamboo (static core + Smart Leverage)

**File:** `strategy_dmsbamboo.py` (class `DMSBamboo`)
**Source:** Randy Harris / Dual Momentum Systems, "Bamboo" (via BestFolio
public specification). URL: https://bestfolio.app/strategies/dms-bamboo.
BestFolio base-Bamboo full backtest (1985-03-29 → 2026-10-08, stand-in
funds): 9.05% CAGR, −23.38% MaxDD; original publication 2024-05.
Dual Momentum Systems: https://dualmomentumsystems.com/
**Replication status:** verified replication of the public spec (base;
+/++ per assumptions A1–A5 in the file header).
**Spec scope:** the `DMSBamboo` implementation and its 3 registry modes
`bamboo` (base), `bamboo_plus` (SSO 2x smart leverage), `bamboo_plusplus`
(UPRO 3x smart leverage).

## 1. Modes

`MODE_REGISTRY` holds 3 modes. Modes are NEVER collapsed — one parameter
table per mode:

| Parameter | `bamboo` | `bamboo_plus` | `bamboo_plusplus` |
|---|---|---|---|
| Label | DMS Bamboo (base) | DMS Bamboo+ | DMS Bamboo++ |
| Equity sleeve (40%) | IWB | IWB → SSO on trigger | IWB → UPRO on trigger |
| Leveraged ticker | — (none) | SSO (2x S&P 500) | UPRO (3x S&P 500) |
| Bond sleeve (20%) | BND | BND | BND |
| Trend sleeve (20%) | DBMF | DBMF | DBMF |
| Gold sleeve (20%) | SGOL | SGOL | SGOL |
| Drawdown trigger | n/a | IWB month-end DD < −15% | IWB month-end DD < −15% |
| Leverage block | n/a | up to 12 months | up to 12 months |
| Rebalance | monthly | monthly | monthly |

All three modes share the static 40/20/20/20 core and the monthly
rebalance; the +/++ modes add the smart-leverage overlay on the 40%
equity sleeve only (A3 — BND/DBMF/SGOL never change).

## 2. Universe (exact tickers and roles)

| Role | Ticker(s) |
|---|---|
| Equity sleeve (drawdown trigger) | IWB |
| Leveraged equity (smart leverage) | SSO (`bamboo_plus`), UPRO (`bamboo_plusplus`), none (base) |
| Bond sleeve | BND |
| Trend sleeve (managed futures) | DBMF |
| Gold sleeve | SGOL |

`all_assets` = sorted set of the mode's tickers (4 for base, 5 for
+/++). Missing ticker → `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Signal calendar:** month-end — actual last trading day of each
  calendar month.
- **Trigger input:** IWB month-end closes; the drawdown is measured
  against the **running (expanding) month-end high** of the panel the
  strategy computes on (see §8 — the header documents "all available
  history" intent; the code as written computes it on the stripped
  panel, which is why the panel contract below is non-default).
- **`DATA_SOURCES`:** Yahoo only
  (`BND, DBMF, IWB, SGOL, SSO, UPRO`); no FRED, no CSV.
- **Binding ticker:** DBMF (inception 2019-05-08) — the real-ticker
  window starts there (BestFolio's 1985 backtest used KMLM→DBMF,
  AGG→BND, SPY→IWB stand-ins). SSO (2006) / UPRO (2009) are not
  binding.

## 4. Signal computation (per signal month-end T)

Let C_IWB(T) be the IWB month-end close.

**Step 1 — drawdown vs running high:**

running_high(T) = max of C_IWB over all month-ends ≤ T in the computed panel
dd(T) = C_IWB(T)/running_high(T) − 1
trigger(T) = dd(T) < −DRAWDOWN_TRIGGER  (strict; A4)

**Step 2 — leverage-block state (month loop, chronological):**

Maintain `lev_remaining` (months left in a leveraged block, starts 0).
For each month-end T after the 12-month warmup (§8):

- If the mode has a leveraged ticker AND `lev_remaining == 0` AND
  `trigger(T)`: `lev_remaining = 12` (A1: a fresh >15% drawdown signal
  can re-enter leverage immediately, even back-to-back 12-month
  blocks).
- `equity_leg = leveraged` if `lev_remaining > 0`, else IWB;
  then `lev_remaining −= 1` if it was > 0.
- The trigger month itself is leveraged (arming and first leveraged
  month coincide); each trigger buys exactly 12 leveraged months.

**Step 3 — static core:**

B(T): equity_leg 40%, BND 20%, DBMF 20%, SGOL 20%.

No early exit (A2): the leveraged sleeve is held the full 12 months
even if IWB makes a new high first.

## 5. Portfolio construction (per signal month-end T)

- **Equity sleeve (40%):** IWB, or SSO/UPRO during an active leverage
  block (+/++ modes only).
- **BND / DBMF / SGOL:** fixed 20% each, monthly-rebalanced, never
  altered by the overlay.
- **Weight invariant:** every non-warmup month sums to exactly 1.0
  (hard `RuntimeError` at 1e-6 on active rows). Warmup months (first
  12 month-ends) emit zero weights — never zero-filled.
- The 40/20/20/20 split is a hard monthly rebalance (unlike Triad++'s
  drifting sleeves) — the strategy re-sets to the static mix every
  month.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Drawdown trigger | Strict `dd < −0.15`; exactly −15.00% does NOT arm |
| Running high | Expanding max of IWB month-end closes; includes the current month (a new high can never trigger) |
| Leverage block length | Exactly 12 monthly weights per trigger (counter 12 → 1) |
| Re-trigger | Allowed immediately after a block ends (A1); no cooldown |
| Early exit | None (A2) — 12 months even through a new high |

## 7. Smart Leverage overlay (`bamboo_plus` / `bamboo_plusplus` only)

Counter-cyclical leverage: 2x (SSO) or 3x (UPRO) exposure is held ONLY
in the 12 months following a >15% IWB month-end drawdown, and only on
the 40% equity sleeve — the BND/DBMF/SGOL sleeves are untouched. The
base mode has no overlay (`leveraged = None`). The design bets that
post-drawdown equity exposure has convex payoff while keeping leverage
off the table in calm markets. Grinding bears are the failure mode:
back-to-back 12-month leveraged blocks with no early exit (A2), and
shallow corrections (<15%) get no boost at all.

## 8. Warmup, validity, and start of track record

- **Warmup:** the first 12 month-ends emit no weights
  (`WARMUP_MONTHS = 12`; `min_history_months = 13`); the code additionally
  requires 13 monthly observations per asset (`compute_valid_start_date`).
- **Running-high subtlety:** the header documents that the running high
  "uses all available history (pre-window IWB data is information
  available at the time — no lookahead)". The code as written computes
  it on the panel AFTER `run()` self-strips to the first-all-valid
  date (DBMF inception, 2019), discarding ~19 years of IWB history the
  documented design consumes.
- Track record starts **2020-05-29** in the reference run for all three
  modes (first non-warmup month on the stripped panel), positions
  effective next trading day.
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — **full untrimmed
  panel**. The drawdown trigger is an expanding indicator over IWB
  whose documented warmup is "all available history"; the runner's
  pre-trim (or the code's self-strip) destroys pre-trim IWB history
  the arming signal legitimately needs (pretrim_analysis bucket (b):
  expanding lookback + ≥1 month of pre-trim history present). The
  strategy should compute the running high on the full panel and trim
  its own track record after — mirroring the PAA precedent (PR #70).
  **Code follow-up pending:** `run()` currently calls
  `strip_until_all_tickers_valid` on all assets before computing;
  honoring this contract requires computing on the full panel and
  trimming the track record inside `run_daily_direct` instead. No
  strategy code was modified for this spec.
  - *Realized-materiality note:* on the current real-ticker window the
    difference is nil — the first post-trim IWB peak (Feb 2020) exceeds
    all pre-trim peaks, so every realized arming event fires identically
    either way. The contract is declared for standing correctness (and
    for any future panel whose trim predates the relevant peak).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — the full 40/20/20/20 (or
  leveraged-equity variant) is re-set every month-end.
- **Signal → execution (Convention A):** the month-end signal is
  recorded at T; the runner's `B.shift(1)` makes it effective the next
  trading day — no lookahead. (Pre-2026-10-13 inner `.shift(1)`
  double-lagged signals to T+2 in the runner; removed.)
- **Between signals:** target weights held constant (forward-filled)
  daily until the next month-end.
- **Daily returns accounting:** Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)),
  weights shifted one trading day against gross returns.

## 10. Worked example

Month-end T: IWB closes 20% below its running month-end high
(`dd = −0.20 < −0.15` ✓), `bamboo_plus` mode, no active block.
- `lev_remaining`: 0 → trigger → set to 12; equity_leg = SSO;
  decrement to 11.
- Weights: SSO 40%, BND 20%, DBMF 20%, SGOL 20%.
Next 11 month-ends: equity_leg stays SSO (`lev_remaining` 11 → 0);
month 13: `lev_remaining == 0`, re-check trigger — if IWB is again
>15% below its running high, a new 12-month SSO block starts
immediately (A1); otherwise back to IWB 40%.
Base `bamboo` mode: IWB 40% every month regardless of drawdown.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
post-Oct-13 timing fix:

- `bamboo`: **12.06% CAGR / 1.34 Sharpe / −10.68% MaxDD**
- `bamboo_plus`: **12.91% CAGR / 1.24 Sharpe / −14.48% MaxDD**
- `bamboo_plusplus`: **13.67% CAGR / 1.10 Sharpe / −20.82% MaxDD**
  (all 2020-05-29 → 2026-10-16).

BestFolio's published card covers only base Bamboo (9.05% / −23.38%,
1985 → 2026, stand-in funds) — not comparable to the real-ticker
2019+ window; no published card numbers exist for the +/++ variants
(as of 2026-10-09). The file header's validation note (base
12.26%/−10.68% on the real-ticker window) predates the Oct 13 timing
fix — use the Oct 17 library figures above.

## 12. Known deviations from the paper / write-up

1. **A1:** the source rule text truncates at "After 12 months of...".
   Implemented: after 12 leveraged months the sleeve reverts to IWB
   regardless of drawdown state; a fresh >15% signal re-enters
   immediately (back-to-back blocks possible).
2. **A2:** no early exit from the leveraged block (held the full 12
   months even through a new high).
3. **A3:** leverage replaces only the 40% equity sleeve.
4. **A4:** trigger is strict (`dd < −15%`).
5. **A5:** 12-month warmup before the first signal.
6. **Window:** real tickers only → starts at DBMF inception (~2019);
   BestFolio's 1985 backtest used stand-in funds (KMLM→DBMF, AGG→BND,
   SPY→IWB).
7. **Execution:** month-end signals effective next trading day
   (library no-lookahead convention).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the mode's tickers (full panel per §8 contract)
Pm = month-end closes (actual last trading day per calendar month)
run_high = expanding max of Pm[IWB]
dd = Pm[IWB]/run_high - 1
lev_remaining = 0
for each month-end T, skipping the first 12 (chronological):
    if lev_ticker is not None and lev_remaining == 0 and dd[T] < -0.15:
        lev_remaining = 12                                   # strict trigger
    eq_leg = lev_ticker if (lev_ticker and lev_remaining > 0) else IWB
    if lev_remaining > 0: lev_remaining -= 1
    w = {eq_leg: 0.40, BND: 0.20, DBMF: 0.20, SGOL: 0.20}
    assert sum(w) == 1.0 (tol 1e-6)
    emit w for signal date T                                  # runner shifts to T+1
# TRIM AFTER signal computation (§8): track record starts at the first
# all-tickers-valid month-end; warmup rows discarded from the record only
# daily: ffill monthly weights; hold constant between month-ends
# portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1
```
