# Implementation Spec — DMS Triad / Triad 135 / Triad++ (= Triad 170, current spec)

**File:** `strategy_dmstriadplusplus.py` (class `DMSTriadPlusPlus`)
**Source:** Dual Momentum Systems (Randy Harris) — "Triad" page
(https://dualmomentumsystems.com/strategies/triad/, retrieved Oct
2026) and the 2022-05-07 blog "TDL and the Triad Trio" (Smart Leverage
spec, https://dualmomentumsystems.com/blog/2022-05-07-tdl-and-the-triad-trio).
DMS cards (Jan 1980 → Oct 2026, net of trading friction): Triad
+15.3% CAGR / −13.8% MaxDD / 1.11 MAR; Triad 135 +16.3% / −14.8% /
1.10; Triad 170 +17.7% / −17.8% / 0.99; S&P 500 +12.0% / −51.0%. Smart
Leverage "deployed in about a quarter of all months, in 19 separate
episodes averaging around eight months each."
Local snapshot:
`docs/literature/web/dmstriadplusplus-dualmomentum/paper-page.pdf`.
**Replication status:** labeled reconstruction from public pages (no
published paper; some construction detail withheld by DMS).
**Spec scope:** the `DMSTriadPlusPlus` implementation and its 3 registry
modes `triad` (base), `triad_135` (2x Smart Leverage), `triad_plusplus`
(3x Smart Leverage = current site "Triad 170"). This is the CURRENT
DMS-site Triad specification — a different, superseding spec from the
older BestFolio-spec Triad (7m SMA, 4 fixed sleeves) in
`strategy_dms_triad.py`; do not conflate them.

## 1. Modes

`MODE_REGISTRY` holds 3 modes. Modes are NEVER collapsed — one
parameter table per mode:

| Parameter | `triad` | `triad_135` | `triad_plusplus` |
|---|---|---|---|
| Label | DMS Triad (base, current spec) | DMS Triad 135 (Smart Leverage 2X SSO) | DMS Triad++ = Triad 170 (Smart Leverage 3X UPRO) |
| Equity anchor | IWB | IWB | IWB |
| Defensive first month | EDV | EDV | EDV |
| Defensive fallback | IEF | IEF | IEF |
| Smart Leverage ticker | — (none) | SSO (2x) | UPRO (3x) |
| `leverage_multiple` | 0 | 2 | 3 |
| Sleeve split (nominal) | 30 / 35 / 35 | 30 / 35 / 35 | 30 / 35 / 35 |
| Max notional (DMS naming) | 100% | 135% | 170% |
| Citation | dualmomentumsystems.com/strategies/triad/ | triad page + 2022-05-07 blog (15% trigger) | triad page + 2022-05-07 blog (15% trigger) |

Naming history: the 2022 blog called the leveraged variants Triad+
(2x) and Triad++ (3x); the current site names are Triad 135 and Triad
170 — this file's `triad_plusplus` IS the current Triad 170. All three
modes share the sleeve engine; only the equity-sleeve Smart Leverage
overlay differs (sleeves 1 and 3 are never leveraged).

## 2. Universe (exact tickers and roles)

| Role | Ticker(s) |
|---|---|
| equity anchor (drawdown trigger + trend + risk-on) | IWB |
| defensive first month | EDV |
| defensive fallback | IEF |
| Smart Leverage | SSO (`triad_135`), UPRO (`triad_plusplus`), none (base) |
| Sleeve 1 candidates (real assets) | SGOL, PDBC |
| Sleeve 3 candidates (secondary growth) | VXUS, IWS, DBMF, CLSE |
| Core warmup tickers (first-signal gate) | IWB, IWS, SGOL, IEF, EDV |

Class-level ticker lists (`CORE`, `S1_CANDS`, `S3_CANDS`,
`LEV_TICKERS`) double as the runner's discovery literals.
`investable` = sorted set of core + S1 + S3 candidates + lev tickers.
`DATA_SOURCES` additionally lists SPY (Yahoo) — a discovery superset
name that is NOT in `investable` and never held.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Signal calendar:** month-end — actual last trading day of each
  calendar month.
- **Signal inputs:** month-end closes only.
  - "Eight-month trend line" = 8-month simple moving average of
    month-end closes; strictly above (close > SMA8) passes (A1).
  - "Trailing six-month return" = P(T)/P(T−6) − 1 on month-end closes
    (A2).
- **No external series:** no FRED, no CSV.
- **Point-in-time:** every input uses month-ends ≤ T. The Smart
  Leverage running high starts at the first date IWB has 8 month-ends
  — the state machine intentionally observes pre-window transitions
  (see §8).
- **`DATA_SOURCES`:** Yahoo (`CLSE, DBMF, EDV, IEF, IWB, IWS, PDBC,
  SGOL, SPY, SSO, UPRO, VXUS`); no FRED, no CSV.

## 4. Signal computation (per signal month-end T)

Let C_i(T) be the month-end close, SMA8 the 8-month SMA, R6 the
trailing 6-month return.

**Sleeve 1 — Real Assets (nominal 30%):**
- Candidates with valid SMA8: `s1c` (before PDBC inception Nov 2014
  this is gold-only — mirrors DMS's own history; Triad launched
  gold-only, commodities added 2022).
- `w1 = argmax R6 over s1c` (ties → earlier in `[SGOL, PDBC]` order).
- `h1 = w1` if `C_w1(T) > SMA8_w1(T)` (strict), else IEF.

**Sleeve 2 — U.S. Large Cap (nominal 35%):**
- `eq_now = C_IWB(T) > SMA8_IWB(T)` (strict; A1).
- If risk-on: `eq_hold` = IWB, or the Smart Leverage deployment (§7).
- If defensive: `eq_hold` = EDV on the first defensive month
  (`def_streak == 1`), else IEF. (`def_streak` counts consecutive
  defensive months.)

**Sleeve 3 — Secondary Growth & Diversifiers (nominal 35%):**
- Candidates with valid SMA8: `s3c` from `[VXUS, IWS, DBMF, CLSE]`
  (each gated on 8 months of data).
- `w3 = argmax R6 over s3c` (ties → earlier in listed order).
- `h3 = w3` if `C_w3(T) > SMA8_w3(T)` (strict), else IEF.
- (A6: VXUS's currency-hedged sibling is not modeled — pairing rule
  unspecified.)

**Nominal-weight drift + 5pp guardrail (A7):**
- The 30/35/35 split is NOMINAL: sleeves compound independently
  ("winners are allowed to run"). `sleeve_vals` drift by each sleeve's
  held ticker's month return: `v_i *= P(h_i,T)/P(h_i,T_prev)`,
  renormalized to weights.
- If any sleeve's weight deviates more than **5pp absolute** from
  nominal (strict `>`), reset all three to exactly 30/35/35.
- Monthly weights: `B[T, h_i] += w_i` for the three sleeves.

## 5. Portfolio construction (per signal month-end T)

- Three sleeve holdings `(h1, eq_hold, h3)` at drifted weights
  (nominal at inception and after guardrail resets).
- Sleeves may coincide on the same ticker (e.g. all three in IEF in a
  correlated breakdown — concentration, not diversification, by
  design).
- **Weight invariant:** every emitted month sums to exactly 1.0
  (hard `RuntimeError` at 1e-6).
- Pre-first-signal months (`T < t0`, or NaN SMA8 for IWB) emit zero
  weights — never zero-filled.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trend test | Strict `>`; close == SMA8 counts as defensive |
| Best-of ranking | `max` by 6m return; ties → earlier in the candidate list order ([SGOL, PDBC]; [VXUS, IWS, DBMF, CLSE]) |
| Guardrail | Strict `> 5pp` absolute drift; exactly 5.00pp does not reset |
| Drawdown trigger | `dd ≤ −15.0%` (non-strict; A3 "15% or larger") |
| Arming reset | New IWB month-end high (`dd == 0.0`) disarms |
| Deploy requires | Defensive→equities transition while armed (A4) — not just any risk-on month |
| Deploy data gate | Leveraged ticker must print a valid month-end close; otherwise hold IWB and stay armed (A8) |

## 7. Smart Leverage overlay (`triad_135` / `triad_plusplus` only)

State runs from the first date IWB has 8 month-ends (pre-window
transitions observed, §8):

- **Arm:** IWB month-end drawdown vs its running high `≤ −15%` →
  `armed = True`. A new month-end high (`dd == 0.0`) disarms.
- **Deploy:** only on a defensive→equities transition
  (`eq_prev is False` and now risk-on) while armed (A4): the equity
  sleeve buys SSO (2x) / UPRO (3x) instead of IWB — up to 135% / 170%
  total notional. Requires a valid leveraged month-end close (A8).
- **Exit:** when the sleeve goes defensive again (natural change), or
  the **12-month hard time limit** (`months_held ≥ 12`, A5) — then
  de-leverage into IWB. No redeploy without a fresh
  defensive→equities transition.
- Base `triad` mode: no overlay (`leverage_multiple = 0`).
- Validation: deployment matches DMS stats (~25% of months, 19
  episodes, ~8mo average).

## 8. Warmup, validity, and start of track record

- **Warmup:** no weights before 8 monthly observations for every core
  ticker (IWB, IWS, SGOL, IEF, EDV) — `_first_signal_date` = the max
  over core tickers of their 8th month-end. Sleeve 1/3 candidates are
  gated per-date (NaN SMA8 excluded), so PDBC/CLSE/DBMF/VXUS inceptions
  do NOT delay the first signal.
- **Pre-window state machine:** `run()` strips ONLY on IWB
  (`strip_until_all_tickers_valid(S[[IWB]])` — "its full history is
  needed for the Smart Leverage running-high drawdown; other tickers
  are gated per-date"). The arming/drawdown state runs from IWB's 8th
  month-end, so 2008-09 transitions are observed even though weight
  emission starts later.
- **Code-designed track record start:** ~2008-08 (8th EDV month-end;
  EDV inception Dec 2007). The reference run instead starts
  **2022-09-30** — see panel contract below.
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — **full untrimmed
  panel**. Two independent reasons:
  1. The Smart Leverage state machine is documented and coded to run
     on full IWB history (pre-window 2008-09 transitions observed);
     any pre-trim destroys the running-high history the arming signal
     consumes (pretrim_analysis bucket (b)).
  2. The runner's default trim (first-all-valid across discovered
     tickers) is driven by EXTRA tickers — CLSE (in `investable` but
     only a sleeve-3 candidate, gated per-date by design) — truncating
     the track record to 2022-09-30 although the code is designed to
     emit from ~2008 (pretrim_analysis bucket (c): trim driven by
     extra tickers). The strategy must receive the full panel, strip
     on IWB only (as its `run()` already does), and gate everything
     else per-date.
  **Code follow-up pending:** add the `prepare_panel` override
  returning the panel untrimmed (PAA PR #70 precedent). No logic
  change is needed — `run()`'s IWB-only strip plus the per-date NaN
  gating already implement the contract once the runner stops
  pre-trimming. No strategy code was modified for this spec.
  - *Realized impact:* the Oct 17 library figures below are computed
    on the runner-trimmed 2022-09-30+ window (all three modes print
    identically — no Smart Leverage deployment occurred in that
    window). The file header's validation (++ mode 16.82% CAGR /
    −18.20% MaxDD vs DMS 17.7% / −17.8%) reflects the fuller window.
    Re-run after the contract is honored before quoting.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly signal; sleeves drift between
  guardrail resets (no monthly rebalance to nominal — buy-and-hold
  within the 5pp band).
- **Signal → execution (Convention A):** the month-end signal is
  recorded at T; the runner's `B.shift(1)` makes it effective the next
  trading day — no lookahead. (`B_d` is unshifted signal-date weights;
  the timing workstream's batch 1/3 removed the inner shift here.)
- **Between signals:** target weights held constant (forward-filled)
  daily until the next month-end.
- **Daily returns accounting:** Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)),
  weights shifted one trading day against gross returns.

## 10. Worked example

At month-end T (all sleeves valid): SGOL R6 +18% vs PDBC R6 +9%;
SGOL above its SMA8 → h1 = SGOL. IWB below its SMA8 (3rd straight
defensive month) → eq_hold = IEF. Sleeve 3: DBMF R6 +6% beats
VXUS/IWS/CLSE and is above its SMA8 → h3 = DBMF. No guardrail breach
(weights 29/36/35 — max drift 1pp) → weights: SGOL 29%, IEF 36%,
DBMF 35%.
Smart Leverage (`triad_plusplus`): IWB fell 16% from its running high
two months ago (armed), and this month IWB crosses back above its
SMA8 (defensive→equities transition) → equity sleeve buys UPRO
instead of IWB (≈170% notional with the other sleeves); held until
the sleeve goes defensive or 12 months elapse.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`) — on
the runner-trimmed window (see §8):

- `triad`: **17.80% CAGR / 1.69 Sharpe / −9.22% MaxDD**
- `triad_135`: **17.80% CAGR / 1.69 Sharpe / −9.22% MaxDD**
- `triad_plusplus`: **17.80% CAGR / 1.69 Sharpe / −9.22% MaxDD**
  (all 2022-09-30 → 2026-10-16; identical — no leverage deployment in
  the trimmed window).

DMS cards (Jan 1980 → Oct 2026, proxy histories): Triad +15.3% /
−13.8% / 1.11 MAR; Triad 135 +16.3% / −14.8% / 1.10; Triad 170 +17.7%
/ −17.8% / 0.99. File-header validation on the fuller window:
++ mode 16.82% CAGR / −18.20% MaxDD vs DMS 17.7% / −17.8%; Smart
Leverage deployment matches DMS stats (~25% of months, 19 episodes,
~8mo avg).

## 12. Known deviations from the paper / write-up

1. **A1:** "eight-month trend line" = 8-month SMA of month-end closes;
   strictly above passes.
2. **A2:** "trailing six-month return" = P(T)/P(T−6) − 1 on month-end
   closes.
3. **A3:** 15% trigger = month-end drawdown ≤ −15.0%.
4. **A4:** deploy requires the equity sleeve's own defensive→equities
   transition while armed (not just any risk-on month).
5. **A5:** 12-month hard cap on leverage, then de-leverage into IWB;
   no redeploy without a fresh transition.
6. **A6:** VXUS's currency-hedged sibling not modeled (pairing rule
   unspecified).
7. **A7:** guardrail = strict > 5pp absolute drift vs nominal.
8. **A8:** leveraged ticker must print a valid month-end close to
   deploy; otherwise hold IWB and stay armed.
9. Sleeve 1 runs gold-only before PDBC inception (Nov 2014) —
   mirrors DMS's own history.
10. **Execution:** month-end signals effective next trading day
    (library no-lookahead convention).

## 13. Pseudocode

```
INPUT: full untrimmed daily close panel (§8 contract); investable =
       IWB, IWS, SGOL, IEF, EDV (core) + SGOL, PDBC (S1) + VXUS, IWS, DBMF, CLSE (S3)
       + SSO/UPRO (lev, leveraged modes)
Pm = month-end closes; SMA8 = rolling(8).mean on Pm; R6 = Pm/Pm.shift(6) - 1
t0 = max over core tickers of 8th month-end
# Smart Leverage state (from first IWB 8th month-end, pre-t0 observed):
run_high = -inf; armed = False; deployed = False; months_held = 0
eq_prev = None; def_streak = 0
sleeve_vals = None; prev_hold = None; prev_t = None
for each month-end T (chronological):
    if NaN(SMA8[IWB](T)): prev_t = T; continue
    iwb = Pm[IWB](T)
    run_high = max(run_high, iwb); dd = iwb/run_high - 1
    if dd <= -0.15: armed = True elif dd == 0.0: armed = False      # A3
    eq_now = iwb > SMA8[IWB](T)                                     # A1 strict
    def_streak = def_streak + 1 if not eq_now else 0
    if eq_now:
        if lev_multiple and eq_prev is False and armed:             # A4 transition
            if lev ticker valid at T: deployed=True; months_held=0; armed=False
                                    eq_hold = lev; n_episodes += 1
            else: eq_hold = IWB                                    # A8 stay armed
        elif deployed:
            months_held += 1
            if months_held >= 12: deployed=False; eq_hold = IWB     # A5 cap
            else: eq_hold = lev
        else: eq_hold = IWB
    else:
        deployed=False; months_held=0
        eq_hold = EDV if def_streak == 1 else IEF
    eq_prev = eq_now
    if T < t0: prev_t = T; continue
    s1c = [c in {SGOL,PDBC} with valid SMA8]; w1 = argmax R6 over s1c
    h1 = w1 if Pm[w1](T) > SMA8[w1](T) else IEF
    s3c = [c in {VXUS,IWS,DBMF,CLSE} with valid SMA8]; w3 = argmax R6 over s3c
    h3 = w3 if Pm[w3](T) > SMA8[w3](T) else IEF
    holds = (h1, eq_hold, h3)
    if sleeve_vals is None: wts = [0.30, 0.35, 0.35]; sleeve_vals = wts
    else:
        sleeve_vals[i] *= Pm[h_i](T)/Pm[h_i](prev_t) for each sleeve  # winners run
        wts = sleeve_vals / sum(sleeve_vals)
        if any |wts - nominal| > 0.05: wts = nominal; sleeve_vals reset  # A7
    for i, h in enumerate(holds): B[T, h] += wts[i]
    assert sum(B[T]) == 1.0 (tol 1e-6)
    prev_hold = holds; prev_t = T
    emit B[T] for signal date T                                    # runner shifts to T+1
# daily: ffill monthly weights; hold constant between month-ends
# portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
