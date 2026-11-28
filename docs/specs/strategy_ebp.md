# Implementation Spec — Excess Bond Premium (EBP) Recession-Risk Timing

**File:** `strategy_ebp.py` (class `EbpAlgo`)
**Source:** Gilchrist & Zakrajsek (2012), "Credit Spreads and Business Cycle
Fluctuations", AER 102(4) (SSRN 1833158); the tradable series is the Fed's
published EBP release per Favara, Gilchrist, Lewis & Zakrajsek (2016), FEDS
Notes ("Recession Risk and the Excess Bond Premium"), `ebp_csv.csv`
(columns `date`, `gz_spread`, `ebp`, `est_prob`; inspected 2026-10-10: 645
monthly rows, 1973-01-01 → 2026-09-01, `est_prob` ∈ [0.014, 0.999]).
**Replication status:** labeled research build — the papers publish a
recession-risk *probability*, not a trading rule. Every threshold and
weighting below is a TRANSLATION (labeled as such in the file), not paper
spec.
**Spec scope:** the `EbpAlgo` class and its three registry modes.

## 1. Modes

| Mode | Risky leg | Defensive leg | Rule on lagged `est_prob` p |
|---|---|---|---|
| `ebp_regime` | SPY | IEF | p < 0.50 → 100% SPY, else 100% IEF |
| `ebp_regime_bil` | SPY | BIL | p < 0.50 → 100% SPY, else 100% BIL |
| `ebp_gradual` | SPY | IEF | SPY weight = 1 − p (clipped [0,1]); IEF = 1 − SPY weight |

Per-mode parameter table:

| Mode | `tickers` (roles) | THRESHOLD | LAG_MONTHS | Weighting |
|---|---|---|---|---|
| `ebp_regime` | {risky: SPY, defensive: IEF} | 0.50 | 1 | Binary switch |
| `ebp_regime_bil` | {risky: SPY, defensive: BIL} | 0.50 | 1 | Binary switch |
| `ebp_gradual` | {risky: SPY, defensive: IEF} | n/a | 1 | Linear 1 − p |

## 2. Universe (exact tickers and roles)

Per mode (roles read from config, never literals):

- `ebp_regime` / `ebp_gradual`: risky `SPY`, defensive `IEF`.
- `ebp_regime_bil`: risky `SPY`, defensive `BIL`.

`DATA_SOURCES` yahoo lists the union `[BIL, IEF, SPY]`. The EBP series
itself is loaded from the Fed release, cached at `data_cache/ebp_csv.csv`
next to the strategy file (downloaded with a browser User-Agent when
absent; `allow_download=False` raises if missing).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for the mode's two legs.
- **EBP series:** monthly, indexed by **month start** (`date` column). Only
  `est_prob` is used.
- **Publication lag (A2, exact):** `est_prob` dated month m is tradable only
  from the month-end signal of month **m+1**. A signal decided at the close
  of month T reads the value dated month **T−1** (the latest reference
  month whose lagged release precedes T's close). No signal ever uses its
  own month's value. The current *revised* series is lagged one month as a
  conservative stand-in for true real-time vintages (no vintage history
  assumed).
- **Missing `est_prob`:** a month-end with no lagged value produces no new
  signal (row stays 0); the previous signal is carried by forward-fill.

## 4. Signal computation (per month-end T)

**Step 1 — reference month:** `ref = period(T) − 1 month`; `p = est_prob[ref]`
(index re-stamped to monthly periods).

**Step 2 — weights:**

- `ebp_regime` / `ebp_regime_bil`: `w_SPY = 1.0 if p < THRESHOLD (0.50) else 0.0`
  (strict `<`; `p == 0.50` exactly → defensive).
- `ebp_gradual`: `w_SPY = clip(1.0 − p, 0.0, 1.0)`.
- `w_defensive = 1.0 − w_SPY` (IEF or BIL per mode).

Weights always sum to 1.0; no leverage.

**Step 3 — diagnostics:** each month-end also records `ref_period`,
`est_prob_lagged`, and `w_spy` (returned as `monthly_diagnostics`).

## 5. Portfolio construction (per month-end T)

- Two-leg portfolio per §4; the monthly weights are forward-filled onto the
  daily index from the first valid signal onward
  (`B_m.reindex(px).ffill()`, trimmed to start at the first signal).
- The strategy self-trims prices to the first date on which **all of the
  mode's legs** trade (`both.idxmax():`, then ffill).
- `X` = daily gross-return factors of the two legs; `AlgoResult(X, B_sig)`.
- The returned B holds signal-date weights; the runner's `B.shift(1)` turns
  them into holdings — the signal at T is held during month T+1 (header
  example: the 2020-01-31 signal reads `est_prob` dated 2019-12-01 and is
  held through February 2020).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Threshold equality | `p == 0.50` → defensive (strict `<` for risk-on) |
| Gradual clipping | `w_SPY` clipped to [0, 1] (defensive never negative) |
| Missing lagged prob | No new signal; prior signal carried by ffill |
| Sample start | First month-end where all of the mode's legs trade (A5) |

## 7. Publication-lag rule and the runner-path sample start

In the **runner path**, the observed track record starts **2007-05-31 for
all three modes** — including `ebp_regime`/`ebp_gradual`, which do not use
BIL. Reason: the runner pre-trims on the file's declared yahoo union
{BIL, IEF, SPY} (BIL-inception-bound, 2007-05-25) before `run()` is called,
and the strategy's internal A5 trim then finds no earlier all-valid date.
Standalone (full panel given to `run_daily_direct`), the internal A5 logic
would start `ebp_regime`/`ebp_gradual` at the first SPY+IEF month-end
(Aug-2002 signals) and `ebp_regime_bil` at the first SPY+BIL month-end. A
builder reproducing the *published* numbers must apply the runner-path
start (2007-05-31), not the standalone A5 start.

## 8. Warmup, validity, and start of track record

- **Warmup:** none from prices — the signal needs only the lagged EBP
  value (available from 1973). The binding constraint is leg inception
  (SPY 1993-01-29; IEF 2002-07-26; BIL 2007-05-25).
- **Track record (runner path):** 2007-05-31 → latest; see §7 for why the
  runner path binds on BIL for all modes.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. Reasoning: the signal consumes no price history at all (monthly
  EBP value only), and the strategy self-trims to its legs' common valid
  period before computing. The runner's pre-trim is behavior-neutral for
  the signal logic (it only moves the sample start, which §7 documents).
  No `prepare_panel` override exists and none is needed — **no code
  follow-up**.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Signal at month-end-T close; held during month
  T+1 via the runner's `B.shift(1)`. No lookahead: the signal never sees
  month T's own `est_prob`.
- **Turnover:** regime switches only (binary modes trade rarely; the
  gradual mode adjusts monthly).

## 10. Worked example

`ebp_regime`, signal date 2020-01-31: ref = 2019-12; suppose
`est_prob[2019-12]` = 0.62 ≥ 0.50 → w_SPY = 0, w_IEF = 1.0 — held through
February 2020. Next signal 2020-02-29 reads `est_prob[2020-01]`; if it fell
to 0.31 < 0.50 → 100% SPY for March. `ebp_gradual` at p = 0.62 →
SPY 0.38 / IEF 0.62.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
runner-path sample (2007-05-31 → 2026-10-16):

- `ebp_regime`: **11.79% CAGR / 0.73 Sharpe / −33.72% MaxDD**
- `ebp_regime_bil`: **11.39% CAGR / 0.71 Sharpe / −33.72% MaxDD**
- `ebp_gradual`: **10.22% CAGR / 0.77 Sharpe / −29.38% MaxDD**

## 12. Known deviations from the paper / write-up

1. **Everything is a translation:** the papers publish a recession-risk
   probability, not a trading rule. The 0.50 cut and the 1−p weighting are
   the file's own choices (A3/A4).
2. **Revised series lagged one month** instead of true real-time vintages
   (A2) — conservative approximation, disclosed.
3. **Sample starts when the legs trade** (A5), not at the EBP series start
   (1973).
4. **Runner-path start is BIL-bound for all modes** (§7) — an artifact of
   file-level ticker discovery, not strategy logic.

## 13. Pseudocode

```
INPUT: daily closes for the mode's two legs; monthly EBP series (month-start indexed)
px = closes, trimmed to first date both legs trade, ffill'd
prob = est_prob re-indexed to monthly periods
for each month-end T in px:
    ref = period(T) − 1 month
    p = prob[ref];  if isnan(p): continue      # no new signal; ffill carries
    if mode == gradual: w_spy = clip(1 − p, 0, 1)
    else:               w_spy = 1.0 if p < 0.50 else 0.0
    B_m[T] = {risky: w_spy, defensive: 1 − w_spy}
B_d = B_m forward-filled to daily, from the first valid signal
X = px.pct_change()+1 (NaN→1)
return AlgoResult(X, B_d)   # runner applies B.shift(1): signal T held in T+1
```
