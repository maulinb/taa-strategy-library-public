# Implementation Spec — Valuation-Based Equity % (CAPE timing)

**File:** `strategy_equity_pct.py` (class `EquityPct`)
**Source:** two verified replications + two formalized rules:
1. Solow, Kitces & Locatelli (2011), "Improving Risk-Adjusted Returns Using
   Market-Valuation-Based TAA" (Journal of Financial Planning) —
   `kitces_cape`.
2. Research Affiliates, "Market Timing: Back in the Hunt" (Arnott, Beck,
   Kalesnik; Institutional Investor, Nov 2015) — `ra_contrarian_cape`
   (stock contrarian sleeve only; the paper's +80bp/yr headline is the
   4-way combo).
3. John Kingham (UK Value Investor, practitioner rule) —
   `kingham_continuous`.
4. Benjamin Graham, The Intelligent Investor (1949/1973) 25–75 principle,
   formalized — `graham_2575`.
**Replication status:** verified replication (Kitces, RA); labeled
practitioner rule (Kingham); formalized principle (Graham).
**Spec scope:** the `EquityPct` implementation and all 4 modes in
`EQUITY_PCT_MODE_REGISTRY`.

## 1. Modes

| Mode | Rule | Frequency | Equity range | Bond leg |
|---|---|---|---|---|
| `kitces_cape` | Base 60% equity; CAPE > 90th pct of trailing 30y → 40%; CAPE < 10th pct → 80% | Annual (January check) | {40%, 60%, 80%} | IEF |
| `kingham_continuous` | eq = 1 − (CAPE − Avg/2)/(1.5·Avg), Avg = trailing-30y mean | Monthly | [25%, 85%] | IEF |
| `graham_2575` | eq = min(75%, max(25%, 20/CAPE)) | Annual (January check) | [25%, 75%] | IEF |
| `ra_contrarian_cape` | eq = 100% + (trimmed E/P − median E/P)/(p95 − p5), E/P winsorized at 5th/95th pct of rolling 60y | Monthly | [50%, 150%]; >100% = negative T-bill weight (borrow at T-bill rate) | BIL |

Registry per-mode tickers: modes 1–3 `{equity: SPY, bond: IEF}`,
mode 4 `{equity: SPY, bond: BIL}`.

## 2. Universe (exact tickers and roles)

- Equity leg: `SPY` (registry role `equity`).
- Bond leg: `IEF` (modes 1–3) or `BIL` (mode 4) (registry role `bond`).
- The class takes exactly two funds (`funds=[equity, bond]`); anything else
  raises `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for the mode's two funds.
- **CAPE:** monthly Shiller CAPE from `data/cape_monthly.csv` (multpl.com
  Shiller-PE monthly table, month-start indexed; cross-validated against
  Shiller's own ie_data.xls — mean abs diff 0.25 over 1559 common months).
  Cache-first; refreshed from multpl when >45 days stale; raises if no data.
- **Point-in-time:** CAPE is month-start-dated → shifted to month-end
  (`index + MonthEnd(0)`), then a **1-month publication lag** is applied:
  the signal at end of month m uses CAPE of month m−1 (`ffill().shift(1)`)
  — covers the Shiller earnings reporting lag + multpl timing ambiguity.
- **Signal calendar:** actual last trading day of each calendar month for
  prices; CAPE-derived signals aligned to the same month-ends.

## 4. Signal computation (per signal date T)

All signals below use the lagged CAPE series (signal at T uses CAPE of the
prior month). ROLL_MONTHS = 360 (trailing 30y) for modes 1–3;
ROLL_MONTHS_RA = 720 (trailing 60y) for mode 4.

**`kitces_cape` (annual):**
pct(T) = fraction of the trailing-360m CAPE window ≤ CAPE(T) (computed as
`mean(w <= w[-1])`, min_periods=360).
eq(T) = 0.40 if pct > 0.90; 0.80 if pct < 0.10; else 0.60.
NaN before 30y of CAPE history exists. The January decision carries all
year: `eq.where(month == 1).ffill()`.

**`kingham_continuous` (monthly):**
avg(T) = trailing-360m mean CAPE (min_periods=360).
eq(T) = 1 − (CAPE(T) − avg/2) / (2·avg − avg/2) = 1 − (CAPE − avg/2)/(1.5·avg),
clipped to [0.25, 0.85]. Sanity: CAPE == avg → 66.7%; CAPE == 2·avg →
25% (floor); CAPE == avg/2 → 85% (cap). NaN if avg or CAPE is NaN.

**`graham_2575` (annual):**
eq(T) = (20.0 / CAPE(T)) clipped to [0.25, 0.75] (K=20: CAPE 20 → 50%,
CAPE 27 → 37%, CAPE 15 → 67%). NaN if CAPE is NaN. January decision
carried all year (same `.where(month==1).ffill()`).

**`ra_contrarian_cape` (monthly):**
E/P = 1/CAPE (month-end indexed). Over the rolling 720m window
(min_periods=720): med = median, p5/p95 = 5th/95th percentiles of E/P —
all lagged one month and aligned to month-ends.
trimmed = lagged E/P winsorized (clipped) to [p5, p95].
eq(T) = 1.0 + (trimmed − med)/(p95 − p5), clipped to [0.50, 1.50].
NaN if any of lagged E/P, med, or (p95−p5) is NaN.

## 5. Portfolio construction (per signal date T)

- w_equity(T) = eq(T); w_bond(T) = 1 − eq(T).
- `ra_contrarian_cape` with eq > 1.0: w_bond is negative (borrow at the
  T-bill rate to lever equities; observed max 122% equity, 2009–2012).
- **Pre-signal default:** months with NaN equity % are parked 100% in the
  bond leg (never emit an equity % before the CAPE history exists).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Kitces percentile boundaries | Strict: > 0.90 → 40%; < 0.10 → 80%; exactly 0.90/0.10 → stays 60% |
| Kingham/Graham/RA clamps | Hard clip at the stated bounds (inclusive) |
| Rotate-style binary | n/a — all four modes are continuous or 3-state equity percentages |
| CAPE percentile definition | `mean(window <= current)` (current included in its own window) |

## 7. CAPE data sourcing and refresh

`load_cape()`: read `data/cape_monthly.csv` (month-start indexed CAPE);
if missing or >45 days stale, scrape
`https://www.multpl.com/shiller-pe/table/by-month` (regex on the monthly
table; requires ≥100 parsed rows, else keep the cache). The class shifts
the series to month-end and applies the 1-month lag (§3). Refreshing CAPE
changes history only if multpl revises past values — the cross-validation
against Shiller's ie_data.xls (mean abs diff 0.25) is the quality gate.

## 8. Warmup, validity, and start of track record

- **Warmup is CAPE-history warmup, not price warmup:** Kitces/Kingham/
  Graham need 360 months of CAPE (min_periods=360); RA needs 720 months
  (min_periods=720). `compute_valid_start_date` =
  max(first all-valid price date, first CAPE date + lookback + 2 months).
- The daily track record starts at that date; pre-signal months are parked
  in bonds (sum-to-0 guard → 100% bond leg).
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner may trim the
  price panel to the common valid period. The signal warmup lives on the
  external full-history CAPE series (`data/cape_monthly.csv`, from 1881),
  not on the price panel, so trimming prices destroys nothing the signal
  needs. The only cost of the union-ticker trim (BIL binding at 2007-05-30
  for the shared DATA_SOURCES declaration) is a shorter track record for
  the SPY/IEF modes, not wrong signals. No `prepare_panel` override; no
  code follow-up pending.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly for `kingham_continuous` and
  `ra_contrarian_cape`; annual (January) for `kitces_cape` and
  `graham_2575` (the January decision is forward-filled across the year).
- **Signal → execution:** Convention A — B holds decision-date weights;
  the runner's `B.shift(1)` applies the one-day execution lag. No
  intra-month trading; weights forward-filled daily.
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

`ra_contrarian_cape` at month-end T. Lagged E/P = 1/32 = 3.125%. Rolling
60y window: median E/P 3.50%, p5 2.10%, p95 5.80%.
trimmed = 3.125% (inside [p5, p95], unchanged).
eq = 1.0 + (3.125% − 3.50%)/(5.80% − 2.10%) = 1.0 − 0.375/3.70 = 1.0 − 0.1014
= 89.86% (within [50%, 150%], no clip).
w_SPY = 89.86%, w_BIL = 10.14%. Effective next trading day, held all month.

`kitces_cape` example: CAPE at the 93rd percentile of its trailing 30y →
equity cut to 40% (w_SPY = 40%, w_IEF = 60%) at the January check.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — the Oct 17, 2026 full-library run
(file written 2026-10-18):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `kitces_cape` | 2007-05-30 → 2026-10-16 | 8.68% | 0.818 | −30.79% |
| `kingham_continuous` | 2007-05-30 → 2026-10-16 | 8.45% | 0.727 | −37.17% |
| `graham_2575` | 2007-05-30 → 2026-10-16 | 9.45% | 0.732 | −39.16% |
| `ra_contrarian_cape` | 2007-05-30 → 2026-10-16 | 9.86% | 0.586 | −52.15% |

Docstring validation: Kitces standalone (2002-07 → 2026-10, 4 trades):
8.68%/0.85/−31.39% vs 60/40 8.67%/0.80/−31.39% — a smoother 60/40, no CAGR
edge; the paper's +50bps/yr claim does NOT replicate (+1bp). RA extended
window (VFINX/VFISX, 1991-10 → 2026-10): ours 10.09%/0.69/−50.94% vs 100%
equity 10.95%/0.61/−55.25% — trails buy-and-hold on CAGR (as the paper's
own framework predicts for a sustained high-CAPE era) but beats it on
Sharpe with a smaller MaxDD. Average equity 77–84%; leverage to 122% used
2009–2012.

## 12. Known deviations from the paper / write-up

1. **Kitces:** CAPE from multpl.com cross-validated vs Shiller ie_data.xls
   (mean abs diff 0.25); the rule fires only 4–6× per window; the paper's
   +50bps/yr claim does NOT replicate (+1bp observed).
2. **RA contrarian:** we implement the STOCK contrarian sleeve only; the
   paper's +80bp/yr headline is for the 4-way combo (stock + bond
   contrarian + both 12m trends). The paper tests 1900–2014 on index data
   with a 20-year ramp to the 60y window; we use real ETFs/mutual funds
   (no backfill), so our window starts 1991/2007. Equity >100% is a
   negative T-bill weight (borrow at the T-bill rate).
3. **Kingham:** clamp [25%, 85%] is our spec (practitioner rule, no
   peer-reviewed backtest).
4. **Graham:** K=20 and the January check are our formalization of the
   book's 25–75 principle (no backtest in the book).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [equity, bond]; CAPE series C (month-start)
C_me = C shifted to month-end;  sig = C_me ffill().shift(1)          # 1-month lag
roll360 = trailing 360m window of C_me (min 360);  roll720 = trailing 720m (min 720)
M = actual last trading day of each calendar month in P
for each month-end T in M:
    if mode == kitces_cape:
        pct = mean(roll360(T) <= sig(T))
        eq = 0.40 if pct > 0.90 else (0.80 if pct < 0.10 else 0.60)
        eq = NaN if pct is NaN;  keep only January values, ffill across the year
    if mode == kingham_continuous:
        avg = mean(roll360(T));  eq = clip(1 − (sig − avg/2)/(1.5·avg), 0.25, 0.85)
    if mode == graham_2575:
        eq = clip(20/sig, 0.25, 0.75);  keep only January values, ffill across the year
    if mode == ra_contrarian_cape:
        ep = 1/C_me;  lagged one month to month-ends
        med, p5, p95 = rolling-720m median / 5th / 95th pct of ep
        trimmed = clip(lagged ep, p5, p95)
        eq = clip(1 + (trimmed − med)/(p95 − p5), 0.50, 1.50)
    w[equity] = eq (0 if NaN);  w[bond] = 1 − w[equity]      # pre-signal → 100% bond
    emit w as decision-date weights for T                    # Convention A
# track record starts at max(first all-valid price date, CAPE lookback start);
# daily ffill; runner applies the one-day execution lag (B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
