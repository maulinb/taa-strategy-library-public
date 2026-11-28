# Implementation Spec — Sentinel: Regime-Aware Canary TAA

**File:** `strategy_sentinel.py` (class `Sentinel`)
**Source:** Original research — regime-aware canary TAA (Oct 2026;
synthesizes the Oct 2026 canary forensics; no paper).
**Replication status:** n/a (original research; "Best risk-adjusted system
in library" per docstring).
**Spec scope:** the single registry mode `sentinel`.

## 1. Modes

| Mode | Rule | Parameters |
|---|---|---|
| `sentinel` | 3-layer monthly TAA: (1) regime classifier → (2) regime-conditional canaries → (3) defensive-asset mapping, with bond guard and dual-falling guard | See §4 for every threshold |

All thresholds are OUR SPEC (A1–A8), chosen from the 8-episode canary
forensics. Key design exclusions: NO TIP canary outside NORMAL (broken in
rates shocks after 2022); NO duration (TLT) in defense — "never defend with
falling bonds"; NO VRP/Zweig early-entry overrides (they hurt).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| `equity` | `SPY` | equity destination |
| `tech` | `QQQ` | 50% of the equity sleeve when QQQ 12m momentum > SPY 12m momentum (growth tilt, A8) |
| `cash` | `BIL` | defensive destination |
| `bond` | `IEF` | short-duration defensive (NORMAL and CREDIT_STRESS regimes) |
| `canary` | `TIP` | signal-only input; in `non_investable` — never held |

`funds = [SPY, QQQ, BIL, IEF, TIP]`; `investable = funds − {TIP}`.
DATA_SOURCES declares yahoo: ["BIL", "IEF", "QQQ", "SPY", "TIP"],
fred: ["BAA", "BAMLH0A0HYM2", "GS10", "TB3MS"].

External signal inputs (not traded):
- **HY spread** (`BAMLH0A0HYM2` via `load_fred_with_fallback`, spliced with
  the BAA−GS10 proxy — FRED restricts HY OAS to ~3y history; where both
  exist HY wins; needs >100 obs else proxy-only). A4 assumes a 1-month FRED
  reporting lag (documented assumption; the code fffills the monthly FRED
  series to daily without an explicit extra shift).
- **Yield curve** (GS10 − TB3MS, monthly FRED, ffilled to daily).
- **VIX / VIX3M** (`^VIX`, `^VIX3M` downloaded at runtime via yfinance).
  A failed/empty download raises instead of degrading the votes (Nov 2026
  attempt-34 fix).
- **Stress ensemble** (`strategy_stress_ensemble.StressEnsemble().stress_score`
  on SPY daily).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner's panel (the 5 Yahoo
  tickers); month-ends via `month_end_by_period` (last trading day).
- All monthly signals use data through the signal month-end only
  (VIX/HY/stress lookups use history strictly ≤ the month-end date).
- Regime thresholds (A1):
  - `CURVE_INV = 0.0` — curve (GS10−TB3MS) < 0 → inverted.
  - `HY_Q = 0.75`, `HY_LOOKBACK_D = 504` — HY > trailing 504d 75th pct.
  - `VIX_Q = 0.75`, `VIX_LOOKBACK_D = 252` — VIX > trailing 252d 75th pct
    (75th pct, not median: less noise).
  - `STRESS_THR = 45.0` — stress < 45 = calming.
  - `TERM_THR = 1.0` — VIX/VIX3M < 1.0 = backwardation ended.

## 4. Signal computation (per month-end T)

### Layer 1 — Regime classifier (priority order; first match wins)

| Regime | Condition (code) |
|---|---|
| `RATES_SHOCK` | curve(T) < 0 **OR** [TIP 6m mom(T) < IEF 6m mom(T) **AND** IEF 6m mom(T) < 0] (TIPS underperforming falling nominals = real yields spiking; catches 2022 before inversion) |
| `CREDIT_STRESS` | HY spread(T) > trailing 504d 75th pct |
| `VOL_SPIKE` | VIX(T) > trailing 252d 75th pct |
| `NORMAL` | none of the above |

All comparisons strict (`<`, `>`). NaN inputs → that clause is False.

### Layer 2 — Regime-conditional canaries (two per regime)

| Regime | Canary (a) | Canary (b) |
|---|---|---|
| `NORMAL` | TIP 13612U momentum > 0 (HAA's canary) | SPY > 10-month SMA |
| `RATES_SHOCK` | IEF 3m mom > BIL 3m mom (bonds beating bills = rates stabilizing) | curve 3m change > 0 (steepening = normalizing) |
| `CREDIT_STRESS` | HY spread 63d change < 0 (spreads tightening) | stress ensemble score < 45 (ensemble calming) |
| `VOL_SPIKE` | VIX/VIX3M < 1.0 (backwardation ended) | VIX **63d** change < 0 (spike abating) |

Each canary is pass/fail (True/False); **missing data → False (fail)** —
the code initializes `c1 = c2 = None` and maps any non-True to fail, so
missing data biases toward defensive, not neutral. **Follow the code.**
Note: the docstring's architecture summary says "VIX 21d change" for the
vol-spike canary, but the code (and A2's "63d (not 21d): less twitchy")
uses the 63-day change. **Follow the code (63d)** — flagged in §11.

### Layer 3 — Allocation

1. **DUAL-FALLING GUARD (A7, overrides everything):** if SPY 6m mom < 0
   AND IEF 6m mom < 0 → **100% BIL** (diversification broken, 2022-style).
2. **Both canaries pass** → 100% equity: 50/50 SPY/QQQ if QQQ 12m mom >
   SPY 12m mom (growth tilt, A8), else 100% SPY.
3. **Exactly one passes (mixed)** → **50% SPY / 50% BIL**. (The A3
   assumption line mentions a "70/30 SPY/QQQ middle state" — the code
   implements 50/50 SPY/BIL. **Follow the code** — flagged in §11.)
4. **Neither passes** → defensive by regime, with the BOND GUARD (A6):
   - BOND GUARD: if IEF 6m mom < 0 (bonds in drawdown) → 100% BIL
     regardless of regime.
   - Else: RATES_SHOCK → 100% BIL; CREDIT_STRESS → 50% BIL / 50% IEF
     (short duration only); VOL_SPIKE → 100% BIL; NORMAL → 100% IEF.
5. Hard invariant: nonzero monthly rows must sum to 1.0 within 1e-10,
   else `RuntimeError`. (All-zero rows are allowed pre-warmup.)

## 5. Portfolio construction

`run_daily_direct(prices_daily)`:
- `B_m` from `_compute_monthly_weights` (also stores `self._regimes`, a
  dict of month-end → regime label, for diagnostics).
- `start` = `compute_valid_start_date` = max(504 trading days on the
  dropna funds panel, 13th monthly bar) — the HY 504d percentile and the
  13-month momentum/SMA windows bind.
- `B_d` = monthly weights ffilled onto daily dates ≥ start; rows summing
  to < 1e-12 are set to 100% BIL.
- Returns `AlgoResult(X_d, B_d)`. **No turnover cost charged in-code.**
- `run(S)` applies `strip_until_all_tickers_valid` first.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule (code) |
|---|---|
| Regime priority | RATES_SHOCK > CREDIT_STRESS > VOL_SPIKE > NORMAL (first match) |
| All regime/canary comparisons | Strict `<` / `>`; equality fails the condition |
| QQQ tilt | Strict `QQQ 12m > SPY 12m`; tie → 100% SPY |
| Missing canary data | Treated as FAIL (defensive bias), not abstain |
| Bond guard | Strict `IEF 6m < 0` → defensive IEF allocations become 100% BIL |

## 7. Warmup, validity, and start of track record

- Constructor: `min_history_months=25`.
- Effective start: max(504 trading days with all 5 funds valid,
  13 monthly bars). Docstring validation window starts 2009-05-29.

## 8. Rebalance schedule and execution timing

- **Monthly rebalance** at month-end closes; weights held constant between
  signals. Convention A decision-date weights; the runner applies
  `B.shift(1)`. (A5: month-end signals apply to the following month.)

## 9. Panel contract

- The strategy does NOT override `Algo.prepare_panel`; the 5-ticker price
  panel comes from the runner (DATA_SOURCES yahoo), subject to the runner's
  default trim; `run(S)` also self-strips.
- FRED series, ^VIX/^VIX3M (yfinance), and the stress ensemble are loaded
  outside the panel contract.

## 10. Reference results (for validation, not for fitting)

Docstring (measured): `sentinel`: **11.54% CAGR / 1.06 Sharpe / −13.17%
MaxDD (2009-05-29 → 2026-10-09)**; 2020: +0.3% vs −33.4% SPY;
2022: −10.0% vs −18.2% SPY. ("Best risk-adjusted system in library.")

## 11. Known deviations and ambiguity flags

1. **Mixed-state allocation, code vs docstring:** A3's assumption line
   says "70/30 SPY/QQQ middle state"; the code implements **50% SPY /
   50% BIL** for exactly-one-canary-passing. **Follow the code.**
2. **VIX abatement window, code vs docstring:** the architecture summary
   says "VIX 21d change < 0"; the code and A2 use the **63-day** change.
   **Follow the code.**
3. **Missing-data semantics:** missing canary inputs vote FAIL (pushing
   defensive), not abstain — unstated in the docstring. **Follow the code.**
4. All thresholds are OUR SPEC from the Oct 2026 forensics (A1–A8); the
   2022 episode showed every static canary breaking in a rates shock,
   which is what the regime-conditional design addresses.
5. No TLT sleeve; no VRP/Zweig early-entry overrides (excluded by design
   after they hurt in forensics).

## 12. Pseudocode

```
INPUT: daily closes SPY, QQQ, BIL, IEF, TIP; FRED (HY OAS/BAA/GS10/TB3MS);
       ^VIX, ^VIX3M (yfinance); stress ensemble on SPY
for each month-end T (all inputs causal through T):
    # Layer 1 (priority order)
    if (GS10-TB3MS)(T) < 0 or (TIP6m(T) < IEF6m(T) and IEF6m(T) < 0): regime = RATES_SHOCK
    elif HY(T) > 75th pct of trailing 504d:                          regime = CREDIT_STRESS
    elif VIX(T) > 75th pct of trailing 252d:                         regime = VOL_SPIKE
    else:                                                            regime = NORMAL
    # Layer 2 (missing data -> fail)
    (c1, c2) per regime table in §4   # VIX abatement uses 63d change
    # Layer 3
    if SPY6m(T) < 0 and IEF6m(T) < 0:                 B = 100% BIL          # dual-falling guard
    elif c1 and c2:   B = 50/50 SPY/QQQ if QQQ12m > SPY12m else 100% SPY
    elif c1 xor c2:   B = 50% SPY / 50% BIL
    else:
        if IEF6m(T) < 0:                             B = 100% BIL          # bond guard
        else: B = defensive map: RATES_SHOCK->BIL; CREDIT_STRESS->50/50 BIL/IEF;
                                  VOL_SPIKE->BIL; NORMAL->IEF
daily: ffill B; runner applies B.shift(1)
```
