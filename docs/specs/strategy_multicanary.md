# Implementation Spec — Multi-Canary Vote

**File:** `strategy_multicanary.py` (class `MultiCanary`)
**Source:** Original combination (Oct 2026) — four-canary ensemble vote:
Keller & Keuning HAA canary (TIP 13612U momentum) + StressEnsemble score + VIX regime + HY spread regime.
**Replication status:** original research (all thresholds are our spec; flagged assumptions A1–A4).
**Spec scope:** the single registry mode `multicanary_vote`.

## 1. Modes

| Mode | Rule |
|---|---|
| `multicanary_vote` | 4 canaries vote each month-end: ≥3 risk-on → 100% SPY; ≤1 → 100% BIL; else 50/50 |

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `tickers.equity` | `SPY` — risk-on destination |
| `tickers.cash` | `BIL` — risk-off destination (also the fallback when no canary is computable) |
| `tickers.canary` | `TIP` — the HAA canary asset |
| `funds` (role-less universe list) | `SPY, BIL, TIP` |

`investable = sorted(set(funds))` = `BIL, SPY, TIP`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner's Yahoo panel
  (`DATA_SOURCES["yahoo"] = BIL, SPY, TIP, ^VIX`); only SPY/BIL/TIP enter `funds`.
- **Canary (a): TIP momentum** — `taa_common.signals.mom_13612u(TIP_monthly)`,
  i.e. the mean of 1/3/6/12-**month** returns (`(r1+r3+r6+r12)/4`), computed on
  month-end closes. Vote risk-on iff `mom > 0` (strict). *Note: "13612U" here means
  1/3/6/12-month returns — do not confuse with movement's 3/6/9/12/15-month average.*
- **Stress (b):** `StressEnsemble().stress_score(prices=SPY daily)` resampled to
  month-end; vote risk-on iff `score < 40` (strict). See `strategy_stress_ensemble.py`
  for the score's own construction (equal-weighted 4-component).
- **VIX (c):** `^VIX` downloaded at runtime via `yfinance` (from 400 business days before
  the panel start), forward-filled to the panel calendar; vote risk-on iff
  `VIX(T) < trailing-252-trading-day median of VIX` at T. The 252d median requires a
  full 252 observations (`min_periods=252`). A failed/empty download raises
  instead of degrading the vote (Nov 2026 attempt-34 fix).
- **HY spread (d):** FRED `BAMLH0A0HYM2` (ICE BofA US High Yield OAS), spliced with a
  `BAA − GS10` proxy **before** the HY OAS history starts (the splice keeps the long
  history; wherever OAS exists it overrides the proxy). Series forward-filled to the
  panel calendar; vote risk-on iff `spread(T) < trailing-504-trading-day median`
  (24 months) with `min_periods=252`.
- All month-end extractions use the last observation per calendar month
  (`groupby(to_period("M")).tail(1)`). All signals are trailing/observable at T —
  no lookahead (assumption A3).

## 4. Signal computation (per signal date T, month-end)

Count computable canaries (`counted`) and risk-on votes (`votes`):

| Canary | Available iff | Vote +1 (risk-on) iff |
|---|---|---|
| (a) TIP 13612U | `tip_mom` non-NaN | `mom > 0` |
| (b) stress | stress score non-NaN | `score < 40.0` |
| (c) VIX | level and 252d median both non-NaN | `VIX < median` |
| (d) HY spread | level and 504d/252min median both non-NaN | `spread < median` |

**Partial-availability scaling (assumption A4):** components requiring history are
*skipped* and the thresholds scale to the available count:

```
on_thr  = max(2, round(3 × counted / 4))
off_thr = min(1, round(1 × counted / 4))
```

Examples: 4 available → on ≥3, off ≤1; 3 available → on ≥2, off ≤1; 2 available →
on ≥2, off ≤0; 1 available → on ≥2 (unreachable → can never be fully risk-on), off ≤0.

**Allocation rule:**

- `counted == 0` → 100% BIL (defensive default).
- `votes >= on_thr` → 100% SPY.
- `votes <= off_thr` → 100% BIL.
- else → 50% SPY / 50% BIL.

## 5. Portfolio construction

`B` is month-end × [BIL, SPY, TIP]; every monthly row sums to 1.0 by construction
(one of the three allocations above). TIP never receives weight (it is a signal
input only). In `run_daily_direct`, any daily row whose forward-filled weights sum
to ~0 gets 100% BIL (`B_d.loc[zero, cash] = 1.0`) — a backstop so the book is never
uninvested.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| TIP canary | strict `mom > 0`; exactly 0.0 votes risk-off |
| Stress | strict `< 40.0`; exactly 40.0 votes risk-off |
| VIX / HY | strict `< median`; equality votes risk-off |
| Vote bands | `>=` on-threshold (risk-on), `<=` off-threshold (risk-off); between → 50/50 |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 25`.
- `compute_valid_start_date`: `prices_daily[funds].dropna()` must have ≥ 25×21 = 525
  daily observations; start = the 526th observation date (`index[25*21]`).
  (In practice the HY 504-day rolling median and VIX 252-day median are the
  binding warmups for full 4-canary voting; partial voting applies earlier per §4.)
- **Panel contract (Oct 18, 2026):** does NOT override `Algo.prepare_panel` — relies
  on the runner's default panel. `run()` applies `strip_until_all_tickers_valid(S)`
  (trim-to-common-valid-period) before `run_daily_direct`. VIX is downloaded
  separately at runtime and HY/FRED data via `data_loader`; none of these need
  pre-trim panel history beyond the trimmed frame (the 252d/504d medians are
  computed on the runtime-downloaded series, whose own warmup predates the panel).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Full rebalance every month-end.
- **Signal → execution (Convention A):** `B` is decision-aligned; the runner applies
  `B.shift(1)` so the month-end-T signal earns returns from T+1. `main()` applies the
  same shift explicitly. No lookahead.
- **Between signals:** monthly weights forward-filled onto daily trading days.

## 9. Reference results (for validation, not for fitting)

Not recorded in the docstring — "Validation: not yet validated". **Do not quote
CAGR/Sharpe/MaxDD for this strategy; re-run before quoting.** `main()` prints
window/CAGR/Sharpe/MaxDD from a 2005+ Yahoo download when run.

## 10. Known deviations from the source

None — original research. All thresholds are our spec: stress < 40, trailing medians,
3/1 vote cutoffs, the counted-scaling rule (flagged assumptions A1–A4).

## 11. Ambiguity flags (code is normative; say so)

1. **Unreachable risk-on with 1 available canary:** `on_thr = max(2, round(3×1/4)) = 2`
   with only 1 vote possible, so the portfolio can never reach 100% SPY when exactly
   one canary is computable; `off_thr = min(1, round(1/4)) = 0`, so 1 vote → 50/50 and
   0 votes → 100% BIL. Follow the CODE (this is the literal formula's output, not a bug).
2. **`counted == 0` → 100% BIL** while the 50/50 branch is the "neutral" state — a month
   with no computable canaries is fully defensive, not neutral.
3. **`funds` vs `tickers`:** `funds = ["SPY","BIL","TIP"]` is the role-less download/
   column universe; the named roles (`equity`, `cash`, `canary`) drive all logic.
   `TIP` and the `cash` role's BIL both appear in `funds` but TIP never gets weight.
4. **Docstring citation mismatch:** the DRAWDOWN ANATOMY section references HAA-style
   canary behavior (Mar 2020 −5% to −12%) as "observed in validation", but the SOURCE
   block says "Validation: not yet validated". Treat the drawdown figures as
   provisional/illustrative until a validation run lands.

## 12. Pseudocode

```
INPUT: daily closes P for [SPY, BIL, TIP]; runtime ^VIX; FRED BAMLH0A0HYM2/BAA/GS10
M = last trading day of each calendar month in P
hy = OAS spliced with (BAA−GS10) before OAS history; ffilled to P's calendar
for each T in M:
    votes = 0; counted = 0
    if mom13612u(TIP)(T) valid:  counted+=1; votes += mom>0
    if stress(SPY)(T) valid:     counted+=1; votes += score<40
    if VIX(T), med252(T) valid:  counted+=1; votes += VIX<med252
    if hy(T), med504(T) valid:   counted+=1; votes += hy<med504
    if counted==0: w = 100% BIL; continue
    on_thr = max(2, round(3·counted/4)); off_thr = min(1, round(1·counted/4))
    w = 100% SPY if votes≥on_thr elif votes≤off_thr 100% BIL else 50/50
    emit w for T                                    # effective T+1 via runner shift
B_d = monthly weights ffilled to daily; all-zero daily rows → 100% BIL
daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
