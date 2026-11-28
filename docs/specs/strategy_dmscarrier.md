# Implementation Spec — DMS Carrier (credit-spread regime strategy)

**File:** `strategy_dmscarrier.py` (class `DMSCarrier`)
**Source:** Dual Momentum Systems (2026), "DMS Carrier".
URL: https://dualmomentumsystems.com/strategies/carrier.
DMS reports (Jan 1997 → Oct 2026, net of friction): Carrier 13.7% CAGR
/ −16.1% MaxDD / UPI 2.42. Local snapshot:
`docs/literature/web/dmscarrier-dualmomentum/paper-page.pdf`.
**Replication status:** verified replication.
**Spec scope:** the `DMSCarrier` implementation and its single registry
mode `carrier_base` (HY-spread regime → diversified growth mix or 100%
IEF).

## 1. Modes

`CARRIER_MODE_REGISTRY` holds exactly one mode. Modes are NEVER
collapsed — the single mode's full parameter table:

| Parameter | Value |
|---|---|
| Mode key | `carrier_base` |
| Label | DMS Carrier (base, unleveraged) |
| Risk-on mix | IWB 50% / QQQ 20% / DBMF 15% / CLSE 15% |
| Risk-off | IEF 100% |
| Spread threshold | ≥ 6.5% (ICE BofA US High Yield OAS, FRED `BAMLH0A0HYM2`) |
| Re-entry rule | spread > (trailing 6-month max month-end reading − 2.0pp) |
| Spread lookback | 6 months |
| Drift tolerance | 10pp (max abs deviation of any holding vs target) |
| January rebalance | yes |
| Ticker roles | equity=IWB, growth=QQQ, trend=DBMF, managed=CLSE, bond=IEF |
| Citation | Dual Momentum Systems; HY spread ≥ 6.5% and within 2pp of 6m high → 100% IEF; else IWB/QQQ/DBMF/CLSE 50/20/15/15 |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Risk-on weight |
|---|---|---|
| equity (US large-cap) | IWB | 50% |
| growth (growth equity) | QQQ | 20% |
| trend (managed futures) | DBMF | 15% |
| managed (managed equity sleeve) | CLSE | 15% |
| bond (intermediate Treasury, risk-off) | IEF | 100% |

`investable` = sorted set of the 5. `risk_on` / `risk_off` are
role-keyed in the registry and resolved to tickers in `__init__`
(per-algorithm ticker-role convention).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted)
  for the 5 tickers.
- **HY spread (external macro series):** ICE BofA US High Yield OAS
  (`BAMLH0A0HYM2`). History is **hard-coded** in
  `data/bamlh0a0hym2_full.csv` (1996-12-31 → 2026-04-01, sourced from
  github.com/SimoneFarinelli10/hierarchical-copula-aggregation and
  verified identical to FRED on 650 overlapping days, max diff 0.0 —
  A1), extended with live FRED data thereafter via
  `load_fred_with_fallback` and persisted back to the CSV. FRED
  truncated this series to 3-year history (Apr 2026, ICE licensing
  change), which is why the hard-coded history exists.
- **Point-in-time:** spread month-ends are `tail(1)` per calendar
  month, forward-filled onto the price-month index; the regime at
  month-end T uses only spread readings ≤ T. Spot-checked peaks:
  Dec-2008 18.12%, Mar-2020 8.77%, Sep-2002 10.33%.
- **`DATA_SOURCES`:** Yahoo (`CLSE, DBMF, IEF, IWB, QQQ`), FRED
  (`BAMLH0A0HYM2`), CSV (`data/bamlh0a0hym2_full.csv`).
- **Binding ticker:** CLSE (youngest price ticker) — the real-ETF
  window is much shorter than DMS's 1997 proxy start (A3).

## 4. Signal computation (per signal month-end T)

**Step 1 — monthly spread:**

spread_m(T) = last spread reading in calendar month T, ffill'd onto
the price-month index. If NaN → warmup (zero weights, §8).

**Step 2 — regime:**

- `hi6(T)` = max of spread_m over the trailing 6 month-ends ending at
  T (inclusive; `spread_m.iloc[max(0, i−5): i+1].max()`).
- `risk_off(T) = (spread_m(T) ≥ 6.5) AND (spread_m(T) > hi6(T) − 2.0)`
  — both strict except the ≥ on the threshold. Re-entry happens as
  soon as the spread has fallen 2 points from its six-month high, even
  if still elevated (the `> hi6 − 2.0` leg goes false).

**Step 3 — drift-aware holdings simulation (month loop,
chronological):**

- `target(T)` = risk_off ? {IEF: 1.0} : {IWB: 0.5, QQQ: 0.2,
  DBMF: 0.15, CLSE: 0.15}.
- First valid month: `holdings = target` directly.
- Subsequent months: `holdings *= (1 + monthly_returns(T))`;
  renormalize to sum 1 (if sum ≤ 0, leave as-is — then the rebalance
  check below resets it).
- **Rebalance triggers** (reset `holdings = target`):
  1. regime changed since last month, OR
  2. `T.month == 1` (January), OR
  3. `max |holdings − target| > 0.10` (any holding drifts more than
     10pp from target — A2, evaluated at month-ends).
  Otherwise holdings drift (DMS: "winners are allowed to run").

## 5. Portfolio construction (per signal month-end T)

- **Risk-on months:** the drifted holdings around the 50/20/15/15
  target — NOT a hard monthly rebalance. Between triggers the mix
  compounds.
- **Risk-off months:** 100% IEF (same drift/rebalance mechanics; the
  single holding trivially stays at target).
- **Weight invariant:** rows sum to 1.0 whenever the spread is valid
  (renormalization every month); warmup months (NaN spread) emit zero
  weights — never zero-filled.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Spread threshold | `≥ 6.5` — exactly 6.50% triggers the first leg |
| Re-entry drop | Strict `> hi6 − 2.0`; exactly 2.00pp below the 6m high does NOT re-enter |
| Lookback window | 6 month-ends inclusive of T |
| Drift check | Strict `> 0.10` max abs deviation; exactly 10pp does not rebalance |
| January | `T.month == 1` always rebalances |
| NaN spread | No signal (zero weights); `holdings` state is NOT advanced on NaN months |

## 7. Credit-regime gate (strategy-specific mechanism)

The strategy holds a diversified growth portfolio through ordinary
noise and steps aside ONLY when the high-yield credit market signals
genuine stress — a spread that is both absolutely wide (≥6.5%) and
still near its recent extreme (within 2pp of the 6-month high). The
second leg is the re-entry design: as soon as the spread has fallen 2
points from its six-month high, the strategy goes back to risk-on even
if the spread is still elevated — it does not wait for spreads to
normalize. Signal validation in the file header: 16.2% risk-off months
vs DMS ~16%.

## 8. Warmup, validity, and start of track record

- **Warmup:** months with NaN spread emit zero weights (the spread
  history starts 1996, so in practice the price panel binds).
- `run()` calls `strip_until_all_tickers_valid` on the 5 tickers;
  `run_daily_direct` starts the daily frame at the first active
  (non-zero-weight) month.
- Reference track record starts **2022-02-28** (first valid month for
  all 5 tickers), positions effective next trading day.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The regime signal comes from the external spread CSV (full
  1996→ history, not panel-dependent); the price panel drives only the
  holdings drift simulation, which is stateful and self-consistent
  from the first valid month (holdings initialize to target there).
  Trimming pre-trim price history destroys nothing the strategy
  consumes (bucket (a): trim legitimate/benign). No `prepare_panel`
  override; no code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** event-driven — on regime change, every
  January, or on >10pp drift; otherwise buy-and-hold drift.
- **Signal → execution (Convention A):** the month-end regime is
  recorded at T; the runner's `B.shift(1)` makes it effective the next
  trading day — no lookahead. (Pre-2026-10-12 inner `.shift(1)`
  double-lagged signals to T+2 in the runner; removed in the timing
  workstream batch 1/3.)
- **Daily returns accounting:** Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)),
  weights shifted one trading day against gross returns.

## 10. Worked example

At month-end T: HY OAS = 7.2%; trailing 6-month max month-end reading
= 8.8%. 7.2 ≥ 6.5 ✓ and 7.2 > 8.8 − 2.0 = 6.8 ✓ → Risk Off →
target = {IEF: 1.0}. If the previous month was risk-on, the regime
changed → rebalance: 100% IEF effective next trading day.
Next month T+1: spread = 6.4% → first leg fails (6.4 < 6.5) →
Risk On → target = 50/20/15/15 → regime change → rebalance into the
growth mix. If instead spread = 6.6% with 6m max 8.8%: 6.6 > 6.8 is
false → Risk On (re-entry on the 2pp drop, even though 6.6% is still
"elevated").

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `carrier_base`: **15.03% CAGR / 1.06 Sharpe / −17.19% MaxDD**
  (2022-02-28 → 2026-10-16).

DMS published (Jan 1997 → Oct 2026, proxy histories, net of friction):
13.7% CAGR / −16.1% MaxDD / UPI 2.42. The file header's validation
(16.01%/1.10/−17.19%, 2022-03-01 → 2026-10-09) predates the Oct 12–13
timing fixes — use the Oct 17 library figures above. Note: no risk-off
months occurred in the real-ticker window (the 2022-2026 spread never
sustained ≥6.5% within 2pp of its 6m high), so the defensive leg is
unexercised in the reference numbers; the regime signal itself was
validated separately (16.2% risk-off months vs DMS ~16%).

## 12. Known deviations from the paper / write-up

1. **A1:** HY OAS history merged from the Farinelli GitHub CSV
   (1996-2026) + live FRED thereafter (FRED truncated to 3Y in Apr
   2026); verified identical on 650 overlapping days.
2. **A2:** the 10pp drift check is evaluated at month-ends on monthly
   holding returns (DMS describes drift in target bands; frequency
   immaterial per their testing).
3. **A3:** real-ETF window only (DBMF 2019, CLSE constrain the start);
   DMS's 1997 start uses reconstructed proxies.
4. **Execution:** month-end signals effective next trading day
   (library no-lookahead convention).

## 13. Pseudocode

```
INPUT: daily closes for IWB, QQQ, DBMF, CLSE, IEF;
       monthly HY OAS spread_m (CSV 1996-> + FRED refresh), month-end tail(1), ffill'd
TARGET_ON  = {IWB:.50, QQQ:.20, DBMF:.15, CLSE:.15}
TARGET_OFF = {IEF: 1.0}
holdings = None; prev_regime = None
for each month-end T (chronological):
    sp = spread_m[T]
    if NaN(sp): emit zero weights; continue
    hi6 = max(spread_m over last 6 month-ends incl. T)
    regime = "off" if (sp >= 6.5 and sp > hi6 - 2.0) else "on"   # >= then strict >
    target = TARGET_OFF if regime=="off" else TARGET_ON
    if holdings is None: holdings = target
    else:
        holdings *= (1 + monthly_returns(T)); holdings /= sum(holdings)
        if regime != prev_regime or T.month == 1 or max|holdings - target| > 0.10:
            holdings = target
    emit holdings for T                                          # runner shifts to T+1
    prev_regime = regime
# daily: ffill monthly weights; hold constant between month-ends
# portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
