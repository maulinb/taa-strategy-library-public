# Implementation Spec — CPI Acceleration Rotation (CPIAccel)

**File:** `strategy_cpiaccel.py` (class `CPIAccel`)
**Source:** Cyril Dujava / Quantpedia (~Feb 2025), "Using Inflation
Data for Systematic Gold and Treasury Investment Strategies"
(practitioner article, not peer-reviewed; saved at
`docs/literature/web/cpiaccel-quantpedia/paper-page.pdf`).
**Replication status:** rule-replicated from the article text. The
article publishes no numeric performance figures (charts only), so
there is no published CAGR/Sharpe/MaxDD to validate against;
validation is internal (rule-conformance checks in `main()` + the
article's 50/50 IEF+GLD benchmark comparison).
**Spec scope:** the single registry mode `cpiaccel`.

## 1. Modes

| Mode | Rule |
|---|---|
| `cpiaccel` | 2 consecutive MoM CPI accelerations → regime UP (GLD if 1m trend up); 2 consecutive MoM decelerations → regime DOWN (IEF if 1m trend up); regime sticky; otherwise SHY |

`CPIACCEL_MODE_REGISTRY = {"cpiaccel": {...}}` — one mode, no
parameters beyond the ticker roles.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Leg |
|---|---|---|
| `gold` | `GLD` | inflation-acceleration leg |
| `bond` | `IEF` | inflation-deceleration leg |
| `cash` | `SHY` | cash leg (default) |

`self.investable = [GLD, IEF, SHY]` (in role order). The binding
(youngest) ticker is **GLD** (incepted 2004-11-18).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for GLD, IEF, SHY (Yahoo
  `auto_adjust=True`).
- **CPI:** FRED `CPIAUCSL` via `load_fred_series` backed by
  `data/fred_cache.csv` (`_load_cpi_monthly`). The cache stamps
  month-start; the loader converts to month-end
  (`to_period("M").to_timestamp("M")`). [D1: revised FRED vintage,
  not BLS as-reported point-in-time.]
- **Publication lag:** at a month-end signal date in calendar month M,
  only CPI through month **M−1** is knowable (CPI for M is released
  mid-M+1). The regime math (§4) is explicitly built on the M−1
  vintage — no lookahead.
- **Signal calendar:** calendar month-ends of the handed price panel
  with real data; a trailing partial month (last grid date ≠ its
  calendar month-end) is dropped.

## 4. Signal computation (per signal month-end m)

**Step 1 — sticky inflation regime from the second derivative of CPI.**

Let `mom_k = CPI_k / CPI_{k−1} − 1` (MoM inflation) and
`chg_k = mom_k − mom_{k−1}` (MoM acceleration), on the month-end CPI
series. At signal month-end m (calendar month M), the latest knowable
CPI month is `known = M−1`:

```
c1 = chg[known]      # latest knowable acceleration
c2 = chg[known − 1mo]
if c1 and c2 both non-NaN:
    if c1 > 0 and c2 > 0:  regime = +1   # UP (strictly positive; 0 does NOT trigger)
    elif c1 < 0 and c2 < 0: regime = −1  # DOWN
    # else: retain previous month's regime (sticky)
regime[m] = previous regime value (NaN until the first trigger fires)
```

**Step 2 — 1-month momentum filter [D4]** on month-end closes:
`gld_mom[m] = GLD[m]/GLD[m−1mo] − 1`,
`ief_mom[m] = IEF[m]/IEF[m−1mo] − 1`.
"Trend UP" = trailing 1-month total return **strictly > 0**.

**Step 3 — allocation:**

```
up   = (regime == +1) and (gld_mom > 0)   → 100% GLD
down = (regime == −1) and (ief_mom > 0)   → 100% IEF
else                                       → 100% SHY
```

Rows before any regime trigger are SHY by construction (regime NaN →
cash) — the documented [D3] behavior, not a warmup artifact. Every
row sums to exactly 1.0 (asserted within 1e-10, `RuntimeError`
otherwise).

## 5. Portfolio construction (per signal date m)

- Exactly one of GLD / IEF / SHY at 100% each month — binary
  rotation, no partial weights, no blending.
- Monthly target weights forward-filled to daily between signals.
- SHY is the default state: mixed CPI prints (no double trigger)
  retain the old regime, but a failed momentum filter or no regime
  yet both land in SHY.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Acceleration trigger | Strict `> 0` / `< 0` on both months; a 0.0 print does NOT trigger (per the article's example) |
| Mixed prints | Regime retained (sticky); no reversion to neutral |
| Momentum filter | Strict `> 0`; exactly 0.0 → cash |
| `chg` lookup miss (pre-CPI history) | Regime unchanged (stays NaN → cash initially) |
| Missing GLD/IEF month-end | Momentum NaN → comparison False → cash |

## 7. Gates/filters

The 1-month momentum filter (§4 Step 2) is the gate: a regime trigger
without a positive 1-month trend in the designated asset leaves the
portfolio in SHY. There is no separate recession/economic gate.

## 8. Warmup, validity, and start of track record

- **Warmup:** the binding constraint is GLD history (Nov 2004) + ~21
  trading days of price momentum. `compute_valid_start_date` =
  `GLD.index[21]` rounded **up** to the calendar month-end
  (2005-01-31 in the reference data). CPI history (1947+) is never
  binding.
- `min_history_months = 6` (class attribute; the effective gate is
  the GLD-based date above).
- `run()` deliberately does **not** call
  `strip_until_all_tickers_valid` — signals are computed on the full
  handed frame ("CPI history must stay whole"; the CPI series comes
  from the independent FRED cache anyway). Warmup is enforced by
  `compute_valid_start_date` via `loc[start_date:]`.
- **Panel contract (Oct 18, 2026): DEFAULT — runner pre-trim to the
  common valid period is benign.** Rationale: the regime's history
  dependency (CPI second derivative) lives in the independently
  loaded FRED cache with full history; the price panel contributes
  only the 1-month GLD/IEF momentum, which needs at most the prior
  month-end (missing → momentum NaN → SHY by the documented D3
  behavior). The binding trim ticker (GLD) has no pre-trim history
  to destroy. **No code follow-up needed.**

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at the month-end close. The
  regime is re-evaluated every month (sticky retention is the only
  memory).
- **Signal → execution:** Convention A — month-end-m weights are
  decision-aligned and take effect on the next trading day (m+1) via
  the runner's `B.shift(1)`. No lookahead (CPI lagged a full month;
  momentum trailing-only).
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

CPIAUCSL (month-end): Aug 100.0, Sep 100.2, Oct 100.5, Nov 100.9,
Dec 101.4.

- MoM: Sep +0.200%, Oct +0.299%, Nov +0.398%, Dec +0.496%.
- Acceleration: chg_Oct = +0.099pp, chg_Nov = +0.099pp,
  chg_Dec = +0.098pp.
- At the **end-December** signal (latest knowable = November):
  c1 = chg_Nov = +0.099 > 0, c2 = chg_Oct = +0.099 > 0 →
  **regime = +1 (UP)**.
- If GLD's December 1-month return > 0 → **100% GLD** effective the
  next trading day. If GLD's 1m return ≤ 0 → 100% SHY despite the UP
  regime (momentum veto).
- At the **end-January** signal (latest knowable = December):
  c1 = chg_Dec > 0, c2 = chg_Nov > 0 → regime stays +1.

A single hot print (only one of c1, c2 positive) leaves the prior
regime untouched — the stickiness that avoids whipsaw on one-off
prints.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `cpiaccel`: **6.60% CAGR / 0.669 Sharpe / −18.97% MaxDD**
  (2005-01-31 → 2026-10-16)

The article publishes no performance figures; the internal benchmark
(50/50 IEF+GLD buy-and-hold, same window) is computed in `main()`
for comparison.

## 12. Known deviations from the article

1. **[D1] CPI vintage:** the article uses BLS as-reported CPI
   (point-in-time, 1994+) spliced with FRED CPIAUCSL for 1981–1994.
   This implementation uses FRED CPIAUCSL (revised vintage) for the
   whole window, with the 1-month publication lag — same caveat
   class as the growth-cycle real-time-data issue.
2. **[D2] Window:** the article runs 1981 → 2024-11 with pre-ETF index
   proxies; this implementation uses ETF prices only (GLD from Nov
   2004), so the window starts 2005-01-31.
3. **[D3] Initial regime:** the article's initial regime is
   unspecified; this implementation starts with NO regime (100%
   SHY) until the first UP/DOWN double-trigger fires.
4. **[D4] "Trend UP":** defined as trailing 1-month total return > 0
   at month-end (the article: "1-month Momentum", "positive
   performance").
5. **Execution:** month-end signal, T+1 execution (library
   Convention A).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [GLD, IEF, SHY] (full handed frame — NOT stripped)
cpi = monthly CPIAUCSL from data/fred_cache.csv, month-start stamps → month-end
mom = cpi / cpi.shift(1) - 1
chg = mom - mom.shift(1)
M = calendar month-ends of P with real data; drop trailing partial month
prev_regime = NaN
for each signal month-end m in M (chronological):
    known = (month of m) - 1 month, as month-end        # 1-month publication lag
    c1 = chg[known]; c2 = chg[known - 1mo]               # KeyError → NaN
    if both non-NaN:
        if c1 > 0 and c2 > 0:  prev_regime = +1
        elif c1 < 0 and c2 < 0: prev_regime = -1
        # else: sticky — keep prev_regime
    regime[m] = prev_regime
    gld_mom = GLD[m]/GLD[m-1mo] - 1; ief_mom = IEF[m]/IEF[m-1mo] - 1
    if regime[m] == +1 and gld_mom > 0:  w = {GLD: 1.0}
    elif regime[m] == -1 and ief_mom > 0: w = {IEF: 1.0}
    else:                                w = {SHY: 1.0}
    assert sum(w) == 1.0 (tol 1e-10)
    emit w as target weights for signal date m
start = GLD.index[21] rounded up to calendar month-end   # 2005-01-31
trim daily track record to start; ffill monthly weights to daily
runner shifts B by 1 trading day (T+1 execution)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
