# Implementation Spec — DMS LT Gain+ / LT Gain++ (single-asset momentum + Smart Leverage)

**File:** `strategy_dmsltgain.py` (class `DMSLTGain`)
**Source:** Dual Momentum Systems (Randy Harris) — "LT Gain 200"
(https://dualmomentumsystems.com/strategies/lt-gain-200), "LT Gain 300"
(https://dualmomentumsystems.com/strategies/lt-gain-300), "LT Gain"
(https://dualmomentumsystems.com/strategies/lt-gain), "Triad 135"
(Smart Leverage spec,
https://dualmomentumsystems.com/strategies/triad-135), blog "TDL and the
Triad Trio" (2022-05-07, momentum-based TDL,
https://dualmomentumsystems.com/?post=tdl-and-the-triad-trio), and the
March 2022 / April 2024 reporting decks.
Local snapshot:
`docs/literature/web/dmsltgain-dualmomentum/paper-page.pdf`.
**Replication status:** labeled reconstruction from public pages/decks
(no published paper; DMS withholds some construction detail).
**Spec scope:** the `DMSLTGain` implementation and its 4 registry modes
(two spec generations × two leverage levels). The four modes are never
blended.

## 1. Modes

`DMS_LTGAIN_MODE_REGISTRY` holds 4 modes in two generations. Modes are
NEVER collapsed — one parameter table per mode:

**Older DMS decks (15% trigger, 12-month deploy cap):**

| Parameter | `lt_gain_plus_15pct` | `lt_gain_plusplus_15pct` |
|---|---|---|
| Label | DMS LT Gain+ (older decks: 15% trigger) | DMS LT Gain++ (older decks: 15% trigger) |
| Drawdown trigger | 15% | 15% |
| Deploy cap | 12 months | 12 months |
| Leveraged ticker | SSO (2x S&P 500) | UPRO (3x S&P 500) |
| Defensive: first month | TLT | TLT |
| Defensive: episode tail | TLT | TLT |
| Defensive: TDL short leg | VGSH | VGSH |
| Citation | DMS LT Gain+ deck (results through 04/30/2024): 15%+ month-end Russell 1000 drawdown → 2x S&P 500 (SSO) for up to 1 year; TLT, or VGSH with Treasury Duration Limiter | DMS LT Gain++ deck (results through 04/30/2024): 15%+ month-end Russell 1000 drawdown → 3x S&P 500 (UPRO) for up to 1 year; TLT, or VGSH with Treasury Duration Limiter |

**Current docs (10% trigger, 13-month deploy cap):**

| Parameter | `lt_gain_plus_10pct` | `lt_gain_plusplus_10pct` |
|---|---|---|
| Label | DMS LT Gain 200 (current docs: 10% trigger) | DMS LT Gain 300 (current docs: 10% trigger) |
| Drawdown trigger | 10% | 10% |
| Deploy cap | 13 months | 13 months |
| Leveraged ticker | SSO (2x S&P 500) | UPRO (3x S&P 500) |
| Defensive: first month | EDV | TMF |
| Defensive: episode tail | TLT | TLT |
| Defensive: TDL short leg | BIL | BIL |
| Citation | DMS LT Gain 200 page: 10%+ month-end drawdown arms Smart Leverage; deploys SSO on Risk On; exits on momentum turn / Risk Off / 13-month cap; TDL: EDV → TLT → short, locked | DMS LT Gain 300 page: 10%+ month-end drawdown arms Smart Leverage; deploys UPRO on Risk On; exits on momentum turn / Risk Off / 13-month cap; TDL: TMF → TLT → short, locked |

Shared across all four: momentum = 25%×1m + 25%×3m + 50%×6m;
risk-on iff WM(IWB) > WM(BIL); momentum-TDL for all modes (see §12.3);
arm and deploy never in the same month (A7).

## 2. Universe (exact tickers and roles)

| Role | 15% modes | 10% modes |
|---|---|---|
| equity (drawdown trigger + risk-on leg) | IWB | IWB |
| cash (absolute-momentum benchmark) | BIL | BIL |
| leveraged (Smart Leverage deployment) | SSO / UPRO | SSO / UPRO |
| def_first (defensive, episode start) | TLT | EDV / TMF |
| def_long (defensive, episode tail) | TLT | TLT |
| def_short (TDL short-duration fallback) | VGSH | BIL |

`investable` = sorted set of the 6 (5 distinct when def_first ==
def_long). Missing ticker → `ValueError`. `DATA_SOURCES` Yahoo:
`BIL, EDV, IWB, SSO, TLT, TMF, UPRO, VGSH`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Signal calendar:** month-end — actual last trading day of each
  calendar month.
- **Momentum input:** month-end closes: 1m/3m/6m trailing total
  returns = `pct_change(1/3/6)` on month-end closes.
- **No external series:** no FRED, no CSV — the TDL is the
  momentum sign test, not the yield-curve variant (see §12.3).
- **Point-in-time:** every input uses month-ends ≤ T. The arming peak
  is the expanding max EXCLUDING the current month (A8).
- **Binding ticker:** VGSH (Yahoo history from 2009-11-23) for the 15%
  modes → real-ticker backtest begins 2010-07-01. The 10% modes are
  bound by the common 8-month warmup.

## 4. Signal computation (per signal month-end T)

Let C_i(T) be the month-end close.

**Step 1 — weighted momentum (all tickers):**

WM_i(T) = 0.25 × r1_i(T) + 0.25 × r3_i(T) + 0.50 × r6_i(T),
rN = P(T)/P(T−N month-ends) − 1.

**Step 2 — regime:**

risk_on(T) = WM_IWB(T) > WM_BIL(T)  (strict; A1 — the older decks say
only "positive momentum"; implemented as the standardized weighted
measure vs BIL for all four modes)

**Step 3 — arming drawdown:**

peak(T) = max of C_IWB over month-ends STRICTLY BEFORE T (A8)
dd(T) = C_IWB(T)/peak(T) − 1

**Step 4 — Smart Leverage state machine** (DORMANT → ARMED →
DEPLOYED; month loop, chronological; first 7 month-ends skipped —
need 7 closes for 6m momentum; NaN WM → skip month):

- **DORMANT:** if `dd(T) ≤ −trigger` AND `peak(T) > spent_peak` →
  ARMED (record `armed_idx`, `trigger_peak = peak(T)`). Holding:
  risk_on ? equity : defensive_pick(T).
- **ARMED:** if `T > armed_idx` (strictly later month — arm and deploy
  can NEVER be in the same month, A7) AND risk_on(T) → DEPLOYED:
  `deployed_n = 1`, holding = leveraged ticker. Elif risk_on →
  holding = IWB (armed, waiting). Else → defensive_pick(T) (stays
  armed through defensive months — no timeout).
- **DEPLOYED:** if NOT risk_on(T) → exit: state = DORMANT,
  `spent_peak = trigger_peak` (the arming drawdown is SPENT — only a
  fresh trigger-sized drawdown from a NEW peak can re-arm),
  `deployed_n = 0`, holding = defensive_pick(T). Else
  `deployed_n += 1`; if `deployed_n > deploy_cap` → exit to IWB
  (cap reached: state = DORMANT, `spent_peak = trigger_peak`,
  holding = IWB); else holding = leveraged ticker.
  - Deploy month counts as `deployed_n = 1`; the cap therefore holds
    the leveraged ticker for exactly `deploy_cap` monthly holding
    periods (12 older / 13 current — A2).

**Step 5 — defensive-leg picker with momentum-TDL one-way lock:**

`defensive_pick(T)`:
- If `tdl_fired` (lock already engaged this episode) → def_short,
  lock stays on.
- Elif `WM_TLT(T) < 0` (A6: sign test on TLT's weighted momentum) →
  def_short, and the lock ENGAGES (`tdl_fired = True`).
- Else → def_first if the previous month was risk-on (first
  defensive month), else def_long.
- The lock CLEARS on any risk-on month (`tdl_fired = False`).
- (2026-10-12 fix: the flag previously existed with lock-clearing
  semantics but was never read to enforce the lock — the TDL was
  re-evaluated monthly instead of locking per episode. Now enforced.)

## 5. Portfolio construction (per signal month-end T)

- **Always 100% in a single ETF:** IWB, SSO/UPRO (deployed), or one of
  the defensive legs. Never a mix, never cash beyond BIL-as-defense.
- The monthly weights frame is built with NaN for undecided months;
  `run_daily_direct` fills decided rows' NaN → 0 before forward-fill
  (otherwise the ffill would carry last month's weights into an
  unlisted column and sums would exceed 1).
- **Weight invariant:** every decided month sums to exactly 1.0
  (hard `RuntimeError` at 1e-6). Undecided (warmup/NaN) months emit
  NaN → 0 after the fill.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Risk-on test | Strict `WM_IWB > WM_BIL`; equality → Risk Off |
| Arming | `dd ≤ −trigger` (non-strict); peak must strictly exceed `spent_peak` |
| Arming peak | Expanding max EXCLUDING the current month (A8) |
| Arm → deploy | Strictly later month (A7); same-month arm+deploy impossible |
| Deploy cap | `deployed_n > cap` exits → exactly `cap` leveraged monthly holdings |
| TDL sign test | Strict `WM_TLT < 0`; exactly 0 → duration-positive path |
| TDL lock | One-way per defensive episode; clears on risk-on |
| Re-arm | Only after a fresh trigger-sized drawdown from a NEW peak (`peak > spent_peak`) |

## 7. Smart Leverage + TDL interplay (strategy-specific mechanism)

The two overlays are independent state machines sharing the regime:
Smart Leverage is a convexity bet — 2x/3x equity ONLY after a deep
drawdown arms it AND momentum turns back up, so leverage rides the
rebound leg, never the crash leg; the deploy cap and spent-peak reset
keep it episodic, never permanent. The TDL is the defensive
duration brain — once long-Treasury momentum goes negative mid-episode,
the short leg locks for the rest of the episode (no whipsaw back to
duration). Failure modes: grinding bears where the deploy cap forces
de-leverage mid-recovery; 2022-style regimes where the defensive leg
itself (TLT/EDV) falls alongside equities.

## 8. Warmup, validity, and start of track record

- **Warmup:** the first 7 month-ends are skipped (6m momentum needs 7
  closes); months with NaN WM are skipped; `compute_valid_start_date`
  requires 8 monthly observations per asset. `min_history_months = 8`.
- `run()` calls `strip_until_all_tickers_valid` on the mode's tickers,
  then computes on the stripped panel.
- Reference track record starts **2010-06-30** for all four modes
  (VGSH binds the 15% modes; the 10% modes share the runner panel),
  positions effective next trading day.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The longest fixed indicator is 7 month-ends; the Smart
  Leverage arming peak is an expanding max, but the file documents it
  as "highest PRIOR month-end close" within the computed frame (A8) —
  unlike Bamboo, no pre-window-history intent is documented, and the
  state machine self-initializes (DORMANT, `spent_peak = −inf`) at the
  first valid month. The strip date is legitimate (tickers genuinely
  start there), and the file's deck validation was produced on this
  path. Trim is benign (bucket (a)). No `prepare_panel` override; no
  code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — the single-ETF position is re-set
  every month-end (regime, leverage state, or defensive leg may change).
- **Signal → execution (Convention A):** the month-end signal is
  recorded at T; the runner's `B.shift(1)` makes it effective the next
  trading day — no lookahead. (Pre-2026-10-13 inner `.shift(1)`
  double-lagged signals to T+2 in the runner; removed.)
- **Between signals:** target weights held constant (forward-filled)
  daily until the next month-end.
- **Daily returns accounting:** Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)),
  weights shifted one trading day against gross returns. Note the file
  header: DMS's decks are computed from MONTHLY total returns, so
  month-end-equity MaxDD comparisons use the monthly series (daily
  MaxDD is deeper — e.g. the 300 variant's TMF first-defensive-month
  Mar 2020: −43.8% intra-month vs +11.9% for the month).

## 10. Worked example

`lt_gain_plus_10pct` (SSO, 13m cap, EDV/TLT/BIL defense). At month-end
T: IWB closes 12% below its highest prior month-end close
(`dd = −0.12 ≤ −0.10` ✓, peak > spent_peak) and WM_IWB < WM_BIL
(risk-off) → ARMED; holding = defensive_pick: WM_TLT(T) = −2.1% < 0 →
TDL fires → BIL (locked for the episode).
Next month T+1: WM_IWB > WM_BIL (risk-on) → DEPLOYED (`deployed_n =
1`); holding = SSO; TDL lock clears. SSO is then held each risk-on
month (`deployed_n` = 2, 3, …); if month T+13 is still risk-on,
`deployed_n` = 14 > 13 → exit to IWB, `spent_peak` = trigger peak.
If any month turns risk-off first → defensive_pick (TDL re-evaluated
fresh) and the arming is spent.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
post-Oct-12 TDL-lock fix and post-Oct-13 timing fix:

- `lt_gain_plus_15pct`: **14.75% CAGR / 0.89 Sharpe / −28.89% MaxDD**
- `lt_gain_plusplus_15pct`: **17.14% CAGR / 0.83 Sharpe / −34.56% MaxDD**
- `lt_gain_plus_10pct`: **14.99% CAGR / 0.86 Sharpe / −26.04% MaxDD**
- `lt_gain_plusplus_10pct`: **18.08% CAGR / 0.70 Sharpe / −43.82% MaxDD**
  (all 2010-06-30 → 2026-10-16; daily MaxDD).

**History:** older-deck validation anchors (through 04/30/2024,
monthly): LT Gain+ 10Y 11.98% / 5Y 15.45% / 3Y 2.58%, MaxDD −26.32%,
avg leverage 123%; LT Gain++ 10Y 14.78% / 5Y 21.11% / 3Y 1.22%, MaxDD
−31.24%, avg leverage 145%. The 15% modes validated within 0.1–1.0pp
of the DMS deck figures (10Y 11.60% vs 11.98%, MaxDD −25.64% vs
−26.32%) with the momentum-TDL engine — materially closer than the
yield-curve-TDL construction. Current-docs anchors (Jan 1980 → Oct
2026, synthetic pre-inception): LT Gain 200 16.0% / −24.1%; LT Gain
300 20.3% / −31.9%. The 2026-10-12 TDL-lock fix moved the four modes
−0.08 to −0.13pp CAGR (short-leg months 20 → 23); Sharpe/MaxDD
essentially unchanged.

## 12. Known deviations from the paper / write-up

1. **A1:** older decks say only "positive momentum" for the equity
   test; implemented as the standardized 25/25/50 weighted measure vs
   BIL for all four modes.
2. **A2:** older deploy cap = 12 months ("up to 1 full year"); current
   = 13 months (documented LTCG-boundary refinement).
3. **A3 (TDL NOTE):** all four modes use the momentum sign-test TDL.
   The older page text describes a yield-curve TDL (30Y−5Y < 1%), but
   that construction had a documented 2-month lifespan (Mar–May 2022);
   DMS replaced it with the momentum sign test in May 2022, and the
   04/30/2024 validation deck was computed with the momentum-TDL
   engine — which validates materially closer on 5Y/3Y/MaxDD.
4. **A4:** 15% "++" defensive long leg = TLT (card components explicit;
   the description text says "extended duration", which could mean
   EDV).
5. **A5:** 10% short leg = BIL (current docs say BOXX; Dec-2022
   inception; same T-bill economics).
6. **A6:** momentum-TDL sign test evaluated on TLT's weighted momentum.
7. **A7:** arm/deploy same-month prohibition applied to all four modes
   (explicit only in the current docs).
8. **A8:** "highest prior month-end close" = expanding max excluding
   the current month.
9. **Execution:** month-end signals effective next trading day
   (library no-lookahead convention); DMS decks use monthly returns.

## 13. Pseudocode

```
INPUT: daily closes for the mode's 6 tickers (equity, cash, leveraged,
       def_first, def_long, def_short)
Pm = month-end closes
WM[i] = .25*pct_change(1) + .25*pct_change(3) + .50*pct_change(6) on Pm
DORMANT, ARMED, DEPLOYED = 0, 1, 2
state = DORMANT; armed_idx = -1; trigger_peak = NaN; spent_peak = -inf
deployed_n = 0; tdl_fired = False; prev_risk_on = True
for each month-end T with index i >= 7 (chronological):
    if NaN(WM_IWB[i]) or NaN(WM_BIL[i]): continue
    risk_on = WM_IWB[i] > WM_BIL[i]                                # strict
    peak = max(C_IWB[0 .. i-1]); dd = C_IWB[i]/peak - 1            # A8
    defensive_pick():                                              # TDL one-way lock
        if tdl_fired: return def_short
        if WM_TLT[i] < 0: return def_short  (and engage lock)
        return def_first if prev_risk_on else def_long
    if state == DORMANT:
        if dd <= -trigger and peak > spent_peak:                   # non-strict arm
            state = ARMED; armed_idx = i; trigger_peak = peak
        holding = IWB if risk_on else defensive_pick()
    elif state == ARMED:
        if i > armed_idx and risk_on:                              # A7: never same month
            state = DEPLOYED; deployed_n = 1; holding = leveraged
        elif risk_on: holding = IWB
        else: holding = defensive_pick()
    else:  # DEPLOYED
        if not risk_on:
            state = DORMANT; spent_peak = trigger_peak; deployed_n = 0
            holding = defensive_pick()
        else:
            deployed_n += 1
            if deployed_n > deploy_cap:                            # exactly cap leveraged months
                state = DORMANT; spent_peak = trigger_peak; deployed_n = 0
                holding = IWB
            else: holding = leveraged
    emit 100% holding for T                                        # runner shifts to T+1
    if risk_on: tdl_fired = False                                  # lock clears
    prev_risk_on = risk_on
# daily: decided months NaN->0, ffill monthly weights; hold constant between month-ends
# portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
