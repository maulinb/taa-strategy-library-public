# Implementation Spec — DMS Global Navigator (dual momentum with Treasury Duration Limiter)

**File:** `strategy_dmsglobalnav.py` (class `DMSGlobalNav`)
**Source:** Randy Harris / Dual Momentum Systems (2026), "Global
Navigator: Dual Momentum ETF Strategy".
URL: https://dualmomentumsystems.com/strategies/global-navigator.
DMS reports (Jan 1980 → Oct 2026, net of friction): Global Navigator
13.9% CAGR / −23.1% MaxDD / MAR 0.60. Local snapshot:
`docs/literature/web/dmsglobalnav-dualmomentum/paper-page.pdf`.
**Replication status:** verified replication.
**Spec scope:** the `DMSGlobalNav` implementation and its single
registry mode `globalnav_base` (base, unleveraged). GN200/GN300 Smart
Leverage variants are NOT implemented (A4).

## 1. Modes

`GLOBALNAV_MODE_REGISTRY` holds exactly one mode. Modes are NEVER
collapsed — the single mode's full parameter table:

| Parameter | Value |
|---|---|
| Mode key | `globalnav_base` |
| Label | DMS Global Navigator (base, unleveraged) |
| Momentum measure | 25% × 1m + 25% × 3m + 50% × 6m trailing total returns |
| Risk-on test | max(mom[IWB], mom[VXUS]) > mom[BIL] |
| Risk-on US | IWB 100% |
| Risk-on Intl | VXUS/DBEF 50/50 on entry, drift after |
| Risk-off (TDL) | EDV first defensive month → TLT after; or BIL (short duration) LOCKED per episode if TLT momentum negative |
| Ticker roles | us=IWB, intl=VXUS, intl_hedged=DBEF, cash=BIL, defense_long=EDV, defense_mid=TLT |
| Citation | Dual Momentum Systems; 25/25/50 1m/3m/6m momentum; IWB vs VXUS vs BIL absolute, IWB vs VXUS relative (VXUS/DBEF 50/50 on intl); TDL defense EDV→TLT or short-duration locked per episode |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Use |
|---|---|---|
| us (US equity, risk-on candidate) | IWB | risk-on US leg; absolute-momentum candidate |
| intl (international equity) | VXUS | risk-on intl leg (paired with DBEF) |
| intl_hedged (hedged intl pair) | DBEF | 50/50 pair with VXUS on intl entry |
| cash (short-duration defense + absolute gate) | BIL | risk-on test benchmark; locked short-duration defense |
| defense_long (long-duration defense) | EDV | first month of a duration-positive defensive episode |
| defense_mid (mid defense + TDL test) | TLT | episode tail; its momentum signs the TDL |

`investable` = all 6 (in registry order). The strategy is always 100%
in a single ETF — except the VXUS/DBEF pair, which is the only
two-ticker state. Missing ticker → downstream failure (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Signal calendar:** month-end — actual last trading day of each
  calendar month.
- **Momentum input:** month-end closes only: 1m/3m/6m trailing total
  returns = `pct_change(1/3/6)` on month-end closes.
- **`DATA_SOURCES`:** Yahoo only
  (`BIL, DBEF, EDV, IWB, TLT, VXUS`); no FRED, no CSV.
- **Point-in-time:** all returns use month-ends ≤ T.
- **Binding tickers:** VXUS/DBEF (2011) — the real-ETF window starts
  there (DMS's 1980 start uses proxies — A3). Short-duration leg is
  BIL for the whole history (DMS specifies BOXX, but BOXX only exists
  since Sep 2023; same T-bill economics — A2).

## 4. Signal computation (per signal month-end T)

**Step 1 — momentum measure (all 6 tickers):**

mom_i(T) = 0.25 × r1_i(T) + 0.25 × r3_i(T) + 0.50 × r6_i(T)

where rN_i(T) = P_i(T)/P_i(T−N month-ends) − 1 on month-end closes.
If any of the 6 momenta is NaN → warmup (zero weights).

**Step 2 — in or out (absolute momentum):**

risk_on(T) = max(mom_IWB(T), mom_VXUS(T)) > mom_BIL(T)  (strict)

**Step 3 — which equities (risk-on):**

- If `mom_IWB(T) ≥ mom_VXUS(T)` → IWB 100%. **Ties go to the U.S.**
- Else (intl wins) → VXUS/DBEF pair: **50/50 on entry, drift after.**
  Entry is detected when holdings is None, or the previous month was
  not risk-on, or the current holdings are not (almost) entirely the
  pair (`holdings[[VXUS, DBEF]].sum() ≤ 0.99`); otherwise the existing
  pair weights are drifted by the month's returns and renormalized.

**Step 4 — which safety (risk-off): Treasury Duration Limiter, decided
ONCE per defensive episode:**

- `first_month` = this is the first risk-off month of the episode
  (`not in_run`).
- On the first month: `tdl_short = (mom_TLT(T) < 0)` — the
  long-Treasury sign test on TLT's own 25/25/50 momentum (A1).
- If `tdl_short`: target = BIL 100%, **LOCKED for the rest of the
  episode** (the lock clears only on the first risk-on month).
- Else: target = EDV 100% on the first defensive month, TLT 100% on
  subsequent defensive months of the same episode.
- A new defensive episode re-runs the sign test fresh.

## 5. Portfolio construction (per signal month-end T)

- **Risk-on US:** IWB 100%.
- **Risk-on intl:** VXUS/DBEF — set 50/50 on entry, then drifted
  (buy-and-hold between re-entries); the pair is re-set to 50/50 only
  on a fresh intl entry.
- **Risk-off:** single-ticker 100% — EDV, TLT, or BIL per the TDL.
- **Holdings mechanics:** single-ticker states are set directly each
  month (`holdings = target`); the intl pair compounds when it
  persists. There is no monthly rebalance of the pair back to 50/50.
- **Weight invariant:** every non-warmup month sums to 1.0 (single
  ticker or normalized pair); warmup months emit zero weights.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Risk-on test | Strict `>` vs BIL; equality → Risk Off |
| US vs intl | `≥` — ties go to IWB (U.S.) |
| TDL sign test | Strict `< 0` on TLT's 25/25/50 momentum; exactly 0 → duration-positive (EDV→TLT path) |
| TDL lock | One-way per episode; decided on the first defensive month only; clears on first risk-on month |
| Intl pair entry | 50/50 reset unless the pair already dominates holdings (> 0.99) and the previous month was risk-on |

## 7. Treasury Duration Limiter (strategy-specific mechanism)

The TDL is the strategy's bond-regime brain: when equities fail the
absolute test, it asks whether long Treasuries have positive momentum.
If yes, the defense rides duration (EDV first — maximum convexity for
the flight-to-safety spike — then TLT); if no, it locks into
short-duration BIL for the whole episode, refusing to bleed in a
bond bear market. The lock is one-way and per-episode: a mid-episode
TLT recovery does NOT unlock duration — only a return to risk-on
resets the test. In the reference window the TDL chose short duration
in most defensive episodes (file header: "TDL to short duration in
most episodes").

## 8. Warmup, validity, and start of track record

- **Warmup:** 6 month-ends for the momentum measure; any NaN momentum
  → zero weights (no position). The code requires no explicit month
  count beyond the NaN guard; `first_active` trims leading zero rows.
- `run()` calls `strip_until_all_tickers_valid` on the 6 tickers, then
  computes on the stripped panel.
- Reference track record starts **2011-12-30** (VXUS/DBEF inception
  binds), positions effective next trading day.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The longest indicator is 6 months; the binding tickers
  (VXUS/DBEF, 2011) have no pre-trim history to destroy; warmup months
  are NaN-gated to zero and trimmed. Trim is legitimate and benign
  (bucket (a)). No `prepare_panel` override; no code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly signal; positions change only when
  the state machine moves (risk on/off transitions, US/intl switches,
  TDL episode starts). The intl pair is never rebalanced back to 50/50
  mid-stay.
- **Signal → execution (Convention A):** the month-end signal is
  recorded at T; the runner's `B.shift(1)` makes it effective the next
  trading day — no lookahead. (Pre-2026-10-13 inner `.shift(1)`
  double-lagged signals to T+2 in the runner; removed.)
- **Between signals:** target weights held constant (forward-filled)
  daily until the next month-end.
- **Daily returns accounting:** Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)),
  weights shifted one trading day against gross returns.

## 10. Worked example

At month-end T: mom = IWB +4.2%, VXUS +5.8%, BIL +0.4%.
max(4.2, 5.8) = 5.8 > 0.4 → Risk On. VXUS > IWB → intl pair:
fresh entry → VXUS 50% / DBEF 50% effective next trading day.
Next month T+1: still risk-on, VXUS still beats IWB, pair persists →
drift the pair by the month's returns (e.g. VXUS 52% / DBEF 48%),
no reset.
Later, month-end S: mom = IWB −3.1%, VXUS −4.0%, BIL +0.3% →
Risk Off. First defensive month: mom_TLT(S) = −1.2% < 0 →
`tdl_short = True` → BIL 100%, locked. The following risk-off months
stay BIL even if TLT momentum turns positive; the lock clears only
when a later month goes risk-on.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
post-Oct-13 timing fix:

- `globalnav_base`: **12.22% CAGR / 0.91 Sharpe / −19.47% MaxDD**
  (2011-12-30 → 2026-10-16).

DMS published (Jan 1980 → Oct 2026, proxy histories, net of friction):
13.9% CAGR / −23.1% MaxDD / MAR 0.60. The file header's validation
(12.28%/0.89/−19.47%, 2012-01-03 → 2026-10-09) predates the Oct 13
timing fix — use the Oct 17 library figures above. Diagnostics on the
reference window: 42 intl months, 25 risk-off months, TDL to short
duration in most episodes.

## 12. Known deviations from the paper / write-up

1. **A1:** the long-Treasury momentum for the TDL sign test is measured
   on TLT with the same 25/25/50 measure.
2. **A2:** short-duration leg = BIL for the whole history (DMS
   specifies BOXX; Sep-2023 inception; same T-bill economics).
3. **A3:** real-ETF window only (VXUS/DBEF 2011 constrain the start);
   DMS's 1980 start uses reconstructed proxies.
4. **A4:** base unleveraged variant only (GN200/GN300 Smart Leverage
   not implemented here).
5. **Execution:** month-end signals effective next trading day
   (library no-lookahead convention).

## 13. Pseudocode

```
INPUT: daily closes for IWB, VXUS, DBEF, BIL, EDV, TLT
Pm = month-end closes; mom[i] = .25*pct_change(1) + .25*pct_change(3) + .50*pct_change(6)
holdings = None; prev_risk_on = None; tdl_short = False; in_run = False
for each month-end T (chronological):
    if any NaN(mom[T]): emit zero weights; continue
    risk_on = max(mom[IWB], mom[VXUS]) > mom[BIL]              # strict
    if risk_on:
        tdl_short = False; in_run = False
        if mom[IWB] >= mom[VXUS]: target = {IWB: 1.0}           # ties -> US
        else:
            if holdings is None or prev_risk_on is not True or pair_sum(holdings) <= .99:
                target = {VXUS: .5, DBEF: .5}                   # entry: reset 50/50
            else:
                target = drifted+renormalized pair              # keep drifting
    else:
        first = not in_run; in_run = True
        if first: tdl_short = (mom[TLT] < 0)                    # TDL decided once
        target = {BIL: 1.0} if tdl_short else {EDV if first else TLT: 1.0}
    holdings = drift-or-set per §5; emit holdings for T         # runner shifts to T+1
    prev_risk_on = risk_on
# daily: ffill monthly weights; hold constant between month-ends
# portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
