# Implementation Spec — DMS Triad (BestFolio-spec 7-month SMA distance)

**File:** `strategy_dms_triad.py` (class `DMSTriad`)
**Source:** Randy Harris / Dual Momentum Systems, "Triad" (via BestFolio's
public specification). URL: https://bestfolio.app/strategies/dms-triad.
BestFolio full backtest (1985-08-30 → 2026-10-07): 10.63% CAGR, −14.90%
MaxDD. Dual Momentum Systems: https://dualmomentumsystems.com/
**Replication status:** verified replication of the public spec.
**Spec scope:** the BestFolio-spec `DMSTriad` (mode `triad_standard`):
four sleeves, 7-month SMA distance, bond fallback in every sleeve. This
is a DIFFERENT, superseded specification from the current DMS-site Triad
(30/35/35 sleeves, 6m selection / 8m trend) implemented in
`strategy_dmstriadplusplus.py` — do not conflate them.

## 1. Modes

The registry `DMS_TRIAD_MODE_REGISTRY` contains exactly one mode. Modes
are never collapsed; the single mode's full parameter table:

| Parameter | Value |
|---|---|
| Mode key | `triad_standard` |
| Label | DMS Triad (standard) |
| S1 | IWB (anchor leg), weight 1/3 |
| S2 candidates | IWS, VXUS, weight 1/3 |
| S3 candidates | SGOL, DBC, weight 1/6 |
| S4 | always best bond, weight 1/6 |
| Bond universe ("best bond") | VGIT, VCSH, VGSH |
| Signal | 7-month SMA distance = (close − SMA7)/SMA7 on month-end closes |
| Sleeve rule | equity/candidate leg if distance ≥ 0, else best bond |
| Rebalance | monthly |
| Citation | Dual Momentum Systems via BestFolio: monthly 7m SMA distance; S1 1/3 IWB, S2 1/3 best IWS/VXUS, S3 1/6 best SGOL/DBC, S4 1/6 best bond; losers → best bond |

## 2. Universe (exact tickers and roles)

| Role | Ticker(s) |
|---|---|
| S1 anchor | IWB |
| S2 candidates | IWS, VXUS |
| S3 candidates | SGOL, DBC |
| Bond fallback pool | VGIT, VCSH, VGSH |

All 8 tickers are held at various times (equity legs or the best-bond
fallback). `self.all_assets = self.investable` = the sorted set of the 8.
A missing ticker raises `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Signal calendar:** month-end — actual last trading day of each
  calendar month (`groupby(index.to_period("M")).tail(1)`).
- **Signal input:** month-end closes only. The 7-month SMA is the mean
  of the 7 most recent month-end closes including the signal month.
- **`DATA_SOURCES`:** Yahoo only
  (`DBC, IWB, IWS, SGOL, VCSH, VGIT, VGSH, VXUS`); no FRED, no CSV.
- **Point-in-time:** SMA and distance use only month-ends ≤ T.
  `min_history_months = 8`.

## 4. Signal computation (per signal month-end T)

Let C_i(T) be the month-end close of asset i.

**Step 1 — 7-month SMA distance (all 8 assets):**

SMA7_i(T) = mean of C_i over the 7 month-ends ending with T (inclusive)
dist_i(T) = (C_i(T) − SMA7_i(T)) / SMA7_i(T)

If any of the 8 distances is NaN → no position that month (zero
weights; warmup).

**Step 2 — best bond:**

best_bond(T) = argmax of dist over {VGIT, VCSH, VGSH} (A2/A4; first-max
in the listed order on ties — pandas `idxmax`).

**Step 3 — sleeve picks:**

- **S1 (1/3):** IWB if dist_IWB(T) ≥ 0, else best_bond.
- **S2 (1/3):** s2_pick = argmax dist over {IWS, VXUS}; s2_pick if
  dist ≥ 0, else best_bond.
- **S3 (1/6):** s3_pick = argmax dist over {SGOL, DBC}; s3_pick if
  dist ≥ 0, else best_bond.
- **S4 (1/6):** always best_bond (A3 — completes the truncated source
  sentence).

## 5. Portfolio construction (per signal month-end T)

- Weights are accumulated additively per sleeve: `B.loc[T, leg] +=
  sleeve_weight`, so if (e.g.) S1 fails its trend test AND S4 always
  buys best_bond, the best bond can receive 1/3 + 1/6 = 1/2 or more in a
  single month. Every sleeve's loser flows to the same best-bond
  ticker — concentration in the fallback is by design.
- Sleeve weights: 1/3, 1/3, 1/6, 1/6 — sum to 1.0 every non-warmup
  month (hard `RuntimeError` at 1e-6 on active rows if not).
- Warmup months (any NaN distance) emit zero weights — never
  zero-filled with a position.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trend test | `dist >= 0` — exactly 0.0 (close == SMA7) counts as PASSING (stays in the equity/candidate leg) |
| Best-of ranking | `idxmax` over the candidate list in registry order: S2 ties → IWS before VXUS; S3 ties → SGOL before DBC; bonds ties → VGIT before VCSH before VGSH |
| Best-bond definition | Highest 7m SMA distance among VGIT/VCSH/VGSH (A2) — not yield, not duration |
| S4 | Unconditionally best bond (A3) |

## 7. Four-sleeve bond-fallback design (strategy-specific)

The Triad's conservatism comes from structure, not from a single
defensive trigger: every sleeve independently retreats to the best bond
when its own trend test fails, and S4 is permanently in bonds. In a
broad trend breakdown all four sleeves can pile into the same
best-bond ticker (up to 100% in one bond ETF) — this is the documented
behavior, not a bug. The 7-month SMA distance is a slow signal by
design: fast crashes are ridden down before the fallback triggers, and
choppy markets whipsaw sleeves between equity and bonds monthly.

## 8. Warmup, validity, and start of track record

- **Warmup:** 7 month-end closes for the SMA; the code requires 8
  monthly observations per asset (`compute_valid_start_date`,
  `need_months = sma_months + 1`) and emits no weights before 7 valid
  month-ends. The binding ticker is **VXUS** (inception 2011) — the
  real-ticker window starts ~2011 (A5: BestFolio's 1985 backtest used
  stand-in funds).
- `run()` calls `strip_until_all_tickers_valid` on the 8 tickers, then
  computes on the stripped panel.
- Track record starts **2011-08-31** in the reference run (first
  non-zero month), positions effective next trading day.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The indicator needs only 7 month-ends; VXUS has NO pre-trim
  history to destroy (it genuinely starts in 2011), so the trim is
  legitimate and benign (bucket (a)). No `prepare_panel` override; no
  code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The portfolio is fully rebalanced
  every month on the signal schedule.
- **Signal → execution (Convention A):** the month-end signal is
  recorded at T; the runner's `B.shift(1)` makes it effective the next
  trading day — no lookahead. (Pre-2026-10-13 inner `.shift(1)`
  double-lagged signals to T+2 in the runner; removed.)
- **Between signals:** target weights held constant (forward-filled)
  daily until the next month-end.
- **Daily returns accounting:** Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)),
  weights shifted one trading day against gross returns.

## 10. Worked example

At month-end T, 7m SMA distances (%): IWB +2.1, IWS −0.8, VXUS +1.2,
SGOL +3.0, DBC −1.5, VGIT +0.9, VCSH +0.4, VGSH +0.2.
Best bond = VGIT (+0.9).
- S1 (1/3): IWB +2.1 ≥ 0 → IWB 1/3.
- S2 (1/3): best of IWS/VXUS = VXUS (+1.2 ≥ 0) → VXUS 1/3.
- S3 (1/6): best of SGOL/DBC = SGOL (+3.0 ≥ 0) → SGOL 1/6.
- S4 (1/6): VGIT 1/6.
Weights: IWB 33.33%, VXUS 33.33%, SGOL 16.67%, VGIT 16.67%.
If instead IWB were −0.5: S1 → VGIT, giving VGIT 1/3 + 1/6 = 50%.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
post-Oct-13 timing fix:

- `triad_standard`: **8.50% CAGR / 1.02 Sharpe / −12.03% MaxDD**
  (2011-08-31 → 2026-10-16).

BestFolio's published card (1985-08-30 → 2026-10-07, stand-in funds
pre-2011): 10.63% CAGR / −14.90% MaxDD. The window gap is structural
(real tickers only, VXUS from 2011) — the two are not directly
comparable; the window is stated in the report.

## 12. Known deviations from the paper / write-up

1. **A1:** 7-month SMA distance = (close − SMA7)/SMA7 on month-end
   total-return closes; "distance ≥ 0" ⟺ close ≥ SMA7 (implementer's
   formalization).
2. **A2:** "best bond" = highest 7m SMA distance among VGIT/VCSH/VGSH
   (implementer's formalization).
3. **A3:** S4's truncated rule text ("always best...") completed as
   "always best bond".
4. **A4:** "best of" candidates ranked by 7m SMA distance.
5. **A5:** real-ticker start ~2011 (VXUS inception) vs BestFolio's
   1985 stand-in backtest — window stated, not directly comparable.
6. **Execution:** month-end signals apply to the following month's
   first trading day (library no-lookahead convention).
7. Triad+/Triad++, Bamboo variants and LT Gain variants are NOT
   implemented here (rules not public; subscription-only).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for IWB, IWS, VXUS, SGOL, DBC, VGIT, VCSH, VGSH
Pm = month-end closes (actual last trading day per calendar month)
for each month-end T with >= 7 month-ends of history (chronological):
    dist[i] = Pm[i](T)/mean(Pm[i] over last 7 month-ends incl. T) - 1, all 8
    if any NaN(dist): emit zero weights; continue
    bb = argmax dist over {VGIT, VCSH, VGSH}            # ties -> listed order
    w = zero vector
    w[IWB if dist[IWB] >= 0 else bb] += 1/3             # S1
    s2 = argmax dist over {IWS, VXUS}
    w[s2 if dist[s2] >= 0 else bb] += 1/3               # S2
    s3 = argmax dist over {SGOL, DBC}
    w[s3 if dist[s3] >= 0 else bb] += 1/6               # S3
    w[bb] += 1/6                                       # S4, always best bond
    assert sum(w) == 1.0 (tol 1e-6)
    emit w for signal date T                            # runner shifts to T+1
# daily: ffill monthly weights; hold constant between month-ends
# portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
