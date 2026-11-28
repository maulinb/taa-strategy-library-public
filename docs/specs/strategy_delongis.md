# Implementation Spec — De Longis & Ellis Macro-Regime TAA

**File:** `strategy_delongis.py` (class `DeLongisRegime`)
**Source:** de Longis, D. & Ellis, C. (2023), "Tactical Asset Allocation,
Risk Premia, and the Business Cycle: A Macro Regime Approach," Journal of
Portfolio Management 49(4). Paper result: information ratios 0.70–0.80
after transaction costs.
**Replication status:** LABELED RECONSTRUCTION — the regime-classification
rule and regime→allocation mapping are [OUR SPEC] (the paper's exact rule is
practitioner-described, not published as code; status corrected Oct 12,
2026). The T-bill variant (`delongis_regime_tbills`) is our adaptation.
**Spec scope:** the `DeLongisRegime` class and its 2 registry modes.

## 1. Modes

| Mode | Recovery | Expansion | Slowdown | Contraction |
|---|---|---|---|---|
| `delongis_regime` | 80% SPY / 20% IEF | 60% SPY / 40% IEF | 20% SPY / 50% IEF / 30% TLT | 10% SPY / 40% TLT / 50% BIL |
| `delongis_regime_tbills` | 80% SPY / 20% IEF | 60% SPY / 40% IEF | 20% SPY / 20% IEF / 10% TLT / 50% BIL | 10% SPY / 20% TLT / 70% BIL |

Both modes share identical universe, regime-classification logic, and
timing. They differ only in the defensive tilts: the T-bill variant routes
slowdown/contraction duration to BIL (our 2022 guard — bonds can crash with
stocks) instead of IEF/TLT. Recovery and expansion tilts are identical
across modes.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Description |
|---|---|---|
| `equity` | `SPY` | US equity leg (also the realized-vol signal asset) |
| `bond` | `IEF` | Intermediate Treasury leg |
| `bond_long` | `TLT` | Long Treasury leg |
| `cash` | `BIL` | T-bill cash leg (defensive remainder) |

Full traded universe = `SPY, IEF, TLT, BIL`. Macro signals come from FRED
series (not tradable): `INDPRO` (PMI proxy), `UNRATE`, `GS10`, `TB3MS`,
`BAA` — loaded from `data/fred_cache.csv` via `_load_macro()`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`) for the
  four traded tickers.
- **Macro (monthly FRED, `data/fred_cache.csv`):**
  - `mfg_3m` = 3-month % change of INDPRO (PMI proxy; FRED NAPM not
    downloadable in this environment)
  - `uer_3m` = 3-month change of UNRATE (percentage points; < 0 = improving)
  - `curve_3m` = 3-month change of (GS10 − TB3MS) (pp; > 0 = steepening)
  - `spread_6m` = 6-month change of (BAA − GS10) (pp; > 0 = widening)
  - `spread_wide` = (BAA − GS10) > 36-month rolling median + 0.75pp
    ([OUR SPEC]; BAA used instead of HY OAS — the HY series has only ~3y
    of history)
  - **One-month reporting lag (no lookahead):** all macro signals are
    shifted by one month (`sig.shift(1)`) — the signal applied at end of
    month T uses macro data for month T−1, because UNRATE/INDPRO for month T
    publish in month T+1.
- **Equity vol (daily, known at month-end close):** SPY 63-day realized vol
  (annualized) and its 252-day rolling median, sampled at month-end.
- **`run()`:** strips the incoming panel via `strip_until_all_tickers_valid`
  before `run_daily_direct`.

## 4. Signal computation (per signal date T)

Regimes are classified per calendar month (Period index); a month-end signal
date T in month M takes the regime label of period M. Classification order
is a strict priority: **contraction > slowdown > recovery > expansion**
(first match wins). All thresholds are [OUR SPEC]:

1. **Contraction** iff `spread_wide` AND `spread_6m > 0` AND `mfg_3m < 0`
   (wide-and-widening credit spreads with falling manufacturing).
2. **Slowdown** iff (`mfg_3m < −0.005` AND `spread_6m > 0.10`) **OR**
   (`high_vol` AND NOT recovery-conditions) — i.e., falling manufacturing
   with widening spreads, **or** an expansion that fails the paper's "low
   vol" qualifier. Recovery-conditions = the full Step-3 conjunction.
3. **Recovery** iff `mfg_3m > 0.005` AND `uer_3m < −0.05` AND
   `curve_3m > 0.10` (rising manufacturing, falling unemployment,
   steepening curve).
4. **Expansion** otherwise.

Units: `mfg_3m` is a ratio (0.005 = 0.5%); `uer_3m`, `curve_3m`,
`spread_6m` are in percentage points; `spread_wide`'s 0.75 is pp above the
36m median.

`high_vol(T)` = 63d SPY realized vol (month-end) > its 252d rolling median
(month-end); months where either is NaN → `high_vol = False`.

The month's tilt (per §1 table) becomes that month-end's target weights.
Months with any NaN macro signal get **no position** (warmup skip).

## 5. Portfolio construction (per signal date T)

- Look up the month's regime; assign the mode's tilt weights to the four
  tickers (§1). Every live month sums to exactly 1.0 (hard `RuntimeError`
  if a non-zero row fails `np.isclose(..., 1.0, atol=1e-10)`).
- Warmup months (NaN regime) get a zero row → 0% invested.
- No leverage, no shorting. Monthly rebalancing between the four tilts
  (turnover concentrated in regime transitions).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Regime priority | contraction > slowdown > recovery > expansion; first match wins |
| Threshold equality | All comparisons strict (`<`, `>`); equality falls through to the next rule |
| `spread_wide` equality | Strict `>` vs (36m median + 0.75pp) |
| NaN macro signal | Month skipped (zero weights), never imputed |
| NaN vol / vol median | `high_vol = False` (expansion keeps its tilt; the downgrade is silently off) |

## 7. Expansion "low vol" qualifier (the paper's guard)

The paper's expansion case assumes calm markets. This implementation
downgrades an expansion month to the **slowdown tilt** when 63d SPY realized
vol exceeds its 252-day median — unless the month simultaneously meets the
full recovery conjunction (`mfg_3m > 0.005` AND `uer_3m < −0.05` AND
`curve_3m > 0.10`), in which case it stays classified by the recovery rule
(the recovery check in Step 3 runs after the slowdown check, and the
slowdown's `hv` branch explicitly excludes recovery-condition months).

Point-in-time note: the vol and median are sampled from daily closes
through month-end T (known at the close). The 252-day median needs ~1 year
of SPY history before it is valid — see §8 for the pre-trim interaction.

## 8. Warmup, validity, and start of track record

- **Price warmup:** 13 monthly observations per traded ticker (for the vol
  signals); `compute_valid_start_date` = max(13th monthly observation
  across the four tickers, first month with a valid macro regime).
- **Macro warmup:** 3m changes need 3 months of FRED; the 36m spread median
  needs 36 months — but NaN months are skipped, not backfilled, so the
  strategy can go live as soon as the *non-median* signals are valid
  (`spread_wide` is simply False until the 36m window fills).
- **Vol warmup:** 63 trading days for vol + 252 trading days for the median
  ≈ 15 months of SPY history before `high_vol` can ever be True.
- Reference track record starts 2008-05-30 (BIL-inception strip + 13m).
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — the strategy needs the
  FULL untrimmed panel (code follow-up pending; do not modify the code).
  Reason: the 252-day SPY vol median legitimately needs ~1 year of pre-trim
  SPY history that really exists (SPY starts 1993; the trim binds on BIL's
  2007-05-30 inception). Trimming before computation delays median validity
  and silently disables the expansion→slowdown vol downgrade for the first
  year of the track record — a bucket-(b) case in `pretrim_analysis.md`.
  The macro signals are unaffected (self-loaded from the FRED cache), but
  the SPY-vol component is not. Until the follow-up lands, published
  numbers reflect post-trim computation.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The full tilt is applied every month
  (positions change only when the regime changes).
- **Signal → execution:** Convention A — `run_daily_direct` returns B_d[t] =
  weights decided at close t; the runner's `B.shift(1)` applies the one-day
  execution lag (T+1). (The pre-2026-10-13 inner `.shift(1)` double-lagged
  signals to t+2 — removed; re-validate before quoting older figures.)
- **Between signals:** month-end weights forward-filled onto each trading
  day until the next signal. No intra-month trading.
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

Suppose for the month ending T (mode `delongis_regime`): INDPRO 3m change =
−1.2% (mfg_3m = −0.012), UNRATE 3m change = +0.3pp, GS10−TB3MS 3m change =
−0.2pp, BAA−GS10 6m change = +0.4pp, spread level 1.9pp vs 36m median 1.3pp
(spread_wide: 1.9 > 1.3+0.75 = 2.05? No → False). Step 1: not contraction
(spread not wide). Step 2: mfg_3m < −0.005 (−0.012 ✓) and spread_6m > 0.10
(0.4 ✓) → **slowdown**. Tilt: 20% SPY / 50% IEF / 30% TLT. In the T-bill
variant the same month gives 20% SPY / 20% IEF / 10% TLT / 50% BIL.
If instead mfg_3m were +0.8%, uer_3m −0.1pp, curve_3m +0.2pp (recovery
conditions met) with high vol: Step 2's hv-branch is excluded by the
recovery conjunction → Step 3 → **recovery**: 80% SPY / 20% IEF.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — Oct 17, 2026 full-library run
(runner path, T+1 execution, window 2008-05-30 → 2026-10-16):

- `delongis_regime`: **8.46% CAGR / 1.03 Sharpe / −26.37% MaxDD**
- `delongis_regime_tbills`: **7.85% CAGR / 1.12 Sharpe / −18.48% MaxDD**

The T-bill variant trades 0.61pp CAGR for a −7.9pp MaxDD improvement
(−26.37% → −18.48%) — the 2022 guard working as designed. (Docstring
validation figures predate the Oct-13 double-lag fix; the CSV figures above
are the current reference. A §8 panel-contract follow-up is pending.)

## 12. Known deviations from the paper / write-up

1. **Regime rule is [OUR SPEC]:** thresholds (0.5%, 0.10pp, 0.75pp, …),
   the INDPRO-as-PMI proxy, the BAA−GS10 credit proxy, the priority order,
   and the tilt table are our specification of the paper's 4-regime concept.
2. **T-bill variant** (`delongis_regime_tbills`) is our adaptation (2022
   guard), not in the paper.
3. **Execution timing:** T+1 (library convention).
4. **Lookahead risk (flagged in file):** real-time regime dating is noisy
   and lagged; backtests with clean regime labels overstate timing ability.
   The one-month FRED reporting lag is enforced, but FRED vintages are
   revised — the cache holds latest vintages, not as-published.

## 13. Pseudocode

```
INPUT: daily closes P for SPY, IEF, TLT, BIL; monthly FRED series (INDPRO, UNRATE, GS10, TB3MS, BAA)
MACRO (monthly, Period-indexed):
    mfg_3m   = INDPRO.pct_change(3);  uer_3m = UNRATE.diff(3)
    curve_3m = (GS10-TB3MS).diff(3);  spread_6m = (BAA-GS10).diff(6)
    spread_wide = (BAA-GS10) > rolling36.median() + 0.75
    shift ALL signals by 1 month (reporting lag)
VOL (daily → month-end):
    vol63 = SPY.pct_change.rolling(63).std()*sqrt(252);  med = vol63.rolling(252).median()
    high_vol(M) = vol63(M) > med(M), else False
for each month M (chronological):
    if any macro signal NaN:  emit zero weights; continue
    regime =
        contraction  if spread_wide and spread_6m > 0     and mfg_3m < 0
        slowdown     elif (mfg_3m < -0.005 and spread_6m > 0.10) or (high_vol and not recovery_cond)
        recovery     elif mfg_3m > 0.005 and uer_3m < -0.05 and curve_3m > 0.10
        expansion    else
    emit the mode's tilt for regime (§1 table); assert sums to 1.0 (1e-10)
# Daily expansion (Convention A):
B_d = monthly tilt weights forward-filled onto trading days from the valid start date
each month's tilt takes effect from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
