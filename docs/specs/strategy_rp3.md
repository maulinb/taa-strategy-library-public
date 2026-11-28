# Implementation Spec — RP3 Trend-Tilted Core (Beyond Passive / BestFolio)

**File:** `strategy_rp3.py` (class `RP3TrendTilted`)
**Source:** Beyond Passive / BestFolio (2026), "RP3 Trend-Tilted Core" —
https://bestfolio.app/strategies/rp3-trend-tilted-core
(BestFolio reports, 1973-03-30 → 2026-10-07 with stand-ins:
8.54% CAGR / −12.85% MaxDD / ~1.17 Sharpe).
**Replication status:** adapted-reconstruction — the exact trend formula is
withheld by Beyond Passive; the vol lookback (60d), the risk-adjusted
scaling, and the 3% SMA band are assumptions (A1–A4 in the docstring).
**Spec scope:** the `RP3TrendTilted` class and its 2 registry modes
(`rp3_riskadj`, `rp3_smaband`).

## 1. Modes

| Mode | Trend signal (`trend`) | Signal definition |
|---|---|---|
| `rp3_riskadj` | `riskadj` | z = 12-month total return / annualized trailing-12m vol, clipped to [−1, +1] |
| `rp3_smaband` | `smaband` | +1 if price > 10m SMA × (1+band); −1 if price < 10m SMA × (1−band); else NaN (neutral → whole month skipped, NOT half weight) |

Per-mode parameters (defaults; overridable at construction):

| Parameter | Default | Meaning |
|---|---|---|
| `vol_lookback_d` | 60 | Trailing daily-vol window (trading days) for the inverse-vol RP core (A1) |
| `mom_lookback_m` | 12 | 12-month return window for the `riskadj` signal |
| `sma_lookback_m` | 10 | 10-month SMA window for the `smaband` signal |
| `sma_band` | 0.03 | ±3% band around the 10m SMA (A3) |

## 2. Universe (exact tickers and roles)

Per-algorithm roles, declared once in module `_TICKERS` and referenced by
both modes via `"tickers"`; the Algo logic reads tickers from
`self.config["tickers"]`, never from literals:

| Role | Ticker |
|---|---|
| `equity` | SPY (risk-parity core) |
| `bond_long` | TLT (risk-parity core) |
| `gold` | GLD (risk-parity core) |
| `cash` | BIL (T-bill cash; de-tilted remainder) |

Full traded universe = the 4 tickers above.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (dividend-/split-adjusted; Yahoo
  `auto_adjust=True`), declared via `DATA_SOURCES`
  (`"yahoo": [BIL, GLD, SPY, TLT]`).
- **Signal calendar:** month-ends are the last row present in the panel
  within each calendar month (`groupby(period("M")).tail(1)`), i.e. last
  trading days.
- **Risk-parity weights** are computed on the DAILY panel (trailing 60d
  daily vol) and then sampled at month-ends; **trend signals** are computed
  from month-end closes (riskadj) or month-end SMA (smaband).
- No lookahead: everything uses data through the signal month-end.

## 4. Signal computation (per signal date T)

**Step 1 — risk-parity core weights (from daily data):**

σ_i(T) = std of daily returns of i over the trailing 60 trading days × √252

w^RP_i(T) = (1/σ_i(T)) / Σ_j (1/σ_j(T)),  j ∈ {SPY, TLT, GLD}

(Zero vol is mapped to NaN → excluded.)

**Step 2 — per-asset trend signal s_i(T) ∈ [−1, +1]:**

- `riskadj`: z_i(T) = (12-month total return of i) / (annualized trailing
  252-day daily vol of i at T); s_i(T) = clip(z_i(T), −1, +1).
- `smaband`: d_i(T) = C_i(T)/SMA10_i(T) − 1; s_i(T) = +1 if d > 0.03,
  −1 if d < −0.03, else **NaN** (neutral band). Note: unlike `riskadj`'s
  continuous clip, `smaband` has no s=0 state — neutral is NaN, and the
  NaN guard in Step 4 then skips the **entire month** (all legs, not just
  the neutral asset).

**Step 3 — tilt:**

w_i(T) = w^RP_i(T) × (0.5 + 0.5 × s_i(T))

i.e. full RP weight in an uptrend (s=+1), zero in a downtrend (s=−1).
For `riskadj` (continuous s ∈ [−1,+1]) s=0 gives half weight; `smaband`
has no s=0 state — neutral is NaN → whole month skipped per Step 4.

**Step 4 — cash remainder:**

w_BIL(T) = max(0, 1 − Σ_i w_i(T))

Since each tilt factor ≤ 1, Σ w_i ≤ 1 and the cash weight is non-negative.
Warmup months (any NaN in w^RP or s at T) emit **no weights** (row stays
NaN → zero exposure).

## 5. Portfolio construction (per signal date T)

- Core legs SPY/TLT/GLD get the tilted weights; BIL gets the remainder.
- Monthly, fully rebalanced.

## 6. Tie-breaking and comparison-edge summary

Not applicable — no ranking or threshold crossings; all comparisons are
continuous. The only edge cases: zero trailing vol (→ NaN → warmup skip)
and `max(0, …)` on the cash remainder.

## 7. Warmup and start of track record

- **Warmup is panel-relative and post-trim:** `run()` strips via
  `strip_until_all_tickers_valid` first; the 60d vol, 12m momentum, and
  10m SMA windows are all measured on the trimmed panel.
- Practical binding constraint: BIL (inception May 2007) must be valid
  before any row can be active, and the `riskadj` signal needs 12 more
  months of momentum → the first active month lands ~June 2008
  (docstring validation window starts 2008-06-02).
- No explicit `min_history_months` is set on the class (base default 0);
  warmup is enforced implicitly by the NaN-guard skip in
  `_compute_monthly_weights`, and the track record starts at
  `first_active` (first month-end with non-NaN weights).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly.
- **Execution lag — CODE BEHAVIOR (flag, §11):** `run_daily_direct`
  returns B already shifted one trading day (ffill'd monthly weights, then
  `.shift(1)`). The runner's `_portfolio_returns` applies its OWN
  `.shift(1)`. **Net effect in the library path: T+2 execution** — same
  pre-Convention-A pattern as robustaa (cf. the rvolshifter #143 fix).
  The docstring's "monthly" rebalance language remains approximately
  true.

## 9. Panel contract

Does **not** override `Algo.prepare_panel`. Relies on the runner's default
contract (trim to the common valid period before `run()`), plus
`strip_until_all_tickers_valid` inside `run()`. Does not self-load any
data panel — all prices from the runner's Yahoo panel.

## 10. Reference results (for validation, not for fitting)

Docstring validation (Oct 2026), **mode not labeled in the docstring** —
re-run per mode before quoting:

- Ours: **7.36% CAGR / 1.02 Sharpe / −12.51% MaxDD (2008-06-02 → 2026-10-09)**
  vs BestFolio 8.54% / ~1.17 / −12.85% (1973 → 2026-10-07, with stand-ins).
  MaxDD near-exact; CAGR gap is window-driven (BestFolio's tilt edge sits
  in the 1970s–90s per their own blog).

## 11. Known deviations from the source / write-up

1. **60-day vol lookback** is assumed (A1), not published.
2. **Trend formulas are adapted reconstructions** — Beyond Passive
   withholds the exact formula; `riskadj`'s clip(z, −1, +1) with
   z = 12m return / annualized 12m vol (A2) and the 3% SMA band (A3) are
   our specifications.
3. **Remainder → BIL** (A4): the card text was truncated; T-bills per the
   BestFolio blog.
4. **Real-ETF window only** (GLD 2004 constrains start; A5): BestFolio
   uses VFINX/VUSTX/gold stand-ins back to 1973.

## 12. Honest ambiguity flags

1. **Validation mode unlabeled:** the 7.36%/1.02/−12.51% figures do not
   state which of the two trend variants produced them. Follow the code
   and re-run per mode before attributing.
2. **Double execution lag:** as in §8, the code's internal `.shift(1)`
   plus the runner's `B.shift(1)` gives T+2 in the library path. Note the
   standalone `__main__` validation does NOT apply the internal shift —
   it uses `(res.B * (res.X - 1))` unshifted — so the §10 figures reflect
   T+1 standalone, not T+2.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [SPY, TLT, GLD, BIL]
# (runner pre-trims to common valid period; run() strips again)
M = last row of P in each calendar month
for each signal date T in M:
    for i in [SPY, TLT, GLD]:
        vol_i  = std(daily rets of i, trailing 60d) × √252
        rp_i   = (1/vol_i) / Σ_j (1/vol_j)
    if trend == riskadj:
        s_i = clip( (C_i(T)/C_i(T-12mo) − 1) / (std(daily rets, trailing 252d) × √252), −1, +1 )
    else:  # smaband
        d_i = C_i(T)/SMA10_i(T) − 1
        s_i = +1 if d_i > 0.03 else (−1 if d_i < −0.03 else NaN)
        # NOTE: NaN (neutral) here hits the guard below and skips the WHOLE
        # month for all legs — there is no "half at neutral" state.
    if any rp_i or s_i is NaN: emit no weights (warmup OR smaband neutral); continue
    w_i = rp_i × (0.5 + 0.5 × s_i)
    w_BIL = max(0, 1 − Σ w_i)
    emit w for signal date T
# daily: ffill monthly weights, shift 1 trading day (runner shifts once more — §8)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
