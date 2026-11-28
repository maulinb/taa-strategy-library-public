# Implementation Spec — 200DMA Defensive Rotation

**File:** `strategy_200dmadefense.py` (class `DMA200Defense`)
**Source:** Original research / practitioner synthesis. The 200-day moving
average as a trend filter is textbook (Murphy 1999; Siegel; Faber 2007 uses
the 10-month MA equivalent). The six defensive rotations tested here (cash,
gold, low-vol equity, managed futures, momentum-selected defense, graduated
de-risking) are the file's own constructions — no single paper publishes
these exact rules. (Per file docstring.)
**Replication status:** original research, not a replication. The 200DMA
trigger is well-documented; the defensive-asset choices are the novel
contribution under test.
**Spec scope:** all 6 modes in `DMA200DEFENSE_MODE_REGISTRY`.

## 1. Modes

All six modes share the identical trigger; they differ only in the
defensive leg taken when SPY is below its 200-day SMA.

| Mode | Defense leg (when SPY < 200d SMA) |
|---|---|
| `dma200_cash` | 100% BIL (cash control) |
| `dma200_gold` | 100% GLD |
| `dma200_lowvol` | 100% USMV |
| `dma200_mgdfut` | 100% DBMF |
| `dma200_bestdefense` | 100% of whichever of {TLT, GLD, BIL, USMV} has the highest trailing 63-trading-day momentum |
| `dma200_graduated` | Equity scaled by distance below the MA: 100% SPY if <5% below; 50% SPY / 50% BIL if 5–10% below; 100% BIL if >10% below |

Per-mode parameters (from `MODE_REGISTRY`):

| Mode | `defense` | universe tickers |
|---|---|---|
| all six | see column 2 of table above | identical `_TICKERS` dict for every mode |

`defense` takes values: `"cash"`, `"gold"`, `"lowvol"`, `"mgdfut"`,
`"bestdefense"`, `"graduated"`. Constants (all modes):
`MA_WINDOW = 200` (trading days), `GRAD_BAND1 = 0.05`,
`GRAD_BAND2 = 0.10`, `DEF_MOM_LOOKBACK = 63` (trading days).

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (`_TICKERS`, identical for all modes):

| Role | Ticker | Used by |
|---|---|---|
| `equity` | SPY | all modes |
| `gold` | GLD | `dma200_gold`, `dma200_bestdefense` |
| `lowvol` | USMV | `dma200_lowvol`, `dma200_bestdefense` |
| `mgdfut` | DBMF | `dma200_mgdfut` |
| `bond_lt` | TLT | `dma200_bestdefense` |
| `bond_im` | IEF | declared but **unused by any mode's logic** |
| `cash` | BIL | `dma200_cash`, `dma200_bestdefense`, `dma200_graduated` |

`_load_prices()` raises `ValueError` if any *needed* ticker is missing
(needed = SPY + the defense leg; bestdefense needs TLT/GLD/BIL/USMV;
graduated needs SPY + BIL). DATA_SOURCES declares yahoo:
BIL, DBMF, GLD, IEF, SPY, TLT, USMV.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (adjusted; `taa_prices.csv` when
  `run_daily_direct` is called with `prices_daily=None`; otherwise the
  runner-supplied panel).
- **Signal calendar:** signals are computed on the **last tradable day of
  each calendar month** — the last row of each calendar month that has at
  least one non-NaN value across the panel (implementation: group rows
  with `notna().any(axis=1)` by `to_period("M")`, `tail(1)`).
- **No lookahead:** the 200-day SMA at signal date is the mean of the 200
  daily closes strictly available on/before the signal date
  (`spy_clean.rolling(200).mean()` on dropna'd SPY, reindexed to the
  daily index). The decision uses the signal-date close vs the
  signal-date MA value; the position is recorded at the signal date and
  takes effect the next trading day (§9).

## 4. Signal computation (per signal date T)

Let S(T) = SPY close on T, and
MA200(T) = (1/200) × Σ_{k=0}^{199} S(T−k) over the last 200 trading-day
closes on/before T (requires 200 valid daily closes; fewer → no signal).

- If S(T) ≥ MA200(T): **risk-on** → 100% SPY.
- If S(T) < MA200(T): defensive branch per mode:
  - `dma200_cash` → 100% BIL; `dma200_gold` → 100% GLD;
    `dma200_lowvol` → 100% USMV; `dma200_mgdfut` → 100% DBMF.
  - `dma200_bestdefense`: compute 63-trading-day momentum
    M_i = P_i(d)/P_i(d−63) − 1 for i ∈ {TLT, GLD, BIL, USMV} at d = the
    latest daily observation on/before T; 100% to the highest-M asset.
    If all four momenta are NaN → 100% BIL.
  - `dma200_graduated`: dist = (MA200(T) − S(T)) / MA200(T)
    (positive = below MA). dist < 0.05 → 100% SPY; 0.05 ≤ dist < 0.10 →
    50% SPY / 50% BIL; dist ≥ 0.10 → 100% BIL.

Comparison is `s >= m` for risk-on: exactly on the MA counts as risk-on.

## 5. Portfolio construction (per signal date T)

Binary (or graduated) allocation; weights always sum to exactly 1.0
(asserted to 1e-10, else `RuntimeError`). No cash residual in the fixed
defensive modes — the defensive asset receives 100%.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| SPY exactly on the 200d MA | `>=` → risk-on (counts as above) |
| bestdefense momentum ties | `Series.idxmax()` → **first** in column order [TLT, GLD, BIL, USMV] wins |
| bestdefense all-NaN momenta | → 100% BIL |
| graduated band edges | dist < 0.05 → 100% SPY (a dist of exactly 0.05 falls to the 50/50 band); dist < 0.10 → 50/50 (exactly 0.10 → 100% BIL) |
| Non-finite SPY or MA at T | no weights emitted for T (skipped) |

## 7. Gates/filters

None — the 200DMA comparison is the only gate. There is no
absolute-momentum filter, no regime overlay, and no re-entry confirmation.

## 8. Warmup, validity, and start of track record

- **Warmup:** the first 199 trading days of SPY history emit no signal
  (rolling-200 needs 200 observations). `first_valid` = first date the
  200d MA is non-NaN.
- Monthly weights before `first_valid` are zero; the track record starts
  at the first month with non-zero weights and is forward-filled from
  there. DBMF (incepted 2019) binds the live start: first live month
  2020-02-28 in the reference data.
- **Panel contract:** DEFAULT (runner's `dropna(how="any")` pre-trim is
  benign). Reasoning: the only warmup the signal needs is 200 trading
  days of SPY history immediately before the trim date, and the binding
  ticker (DBMF, incepted 2019-05) leaves ~200 post-trim trading days of
  SPY history available — the trim destroys nothing the 200-day SMA or
  the 63-day defense momentum needs. The first post-trim signal is
  identical with or without the pre-trim.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the last tradable day of each
  calendar month. Fully rebalanced every month.
- **Signal → execution:** Convention A — the signal decided at the close
  of month-end T is recorded at T; the runner's `B.shift(1)` applies the
  one-trading-day execution lag (effective T+1, no lookahead).
- **Between signals:** target weights held constant (forward-filled daily).

## 10. Worked example

Suppose at month-end T: SPY close = 420.00, MA200(T) = 431.00 →
S(T) < MA200(T), defensive branch. dist = (431 − 420)/431 = 2.55%.
- `dma200_cash` → 100% BIL.
- `dma200_gold` → 100% GLD.
- `dma200_bestdefense` → compute 63-day momenta of TLT/GLD/BIL/USMV;
  e.g. if GLD's is highest → 100% GLD.
- `dma200_graduated` → dist 2.55% < 5% → 100% SPY (still fully in
  equity despite being below the MA — graduated only de-risks at ≥5%).

Weights take effect the next trading day and are held all month.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
window 2020-02-28 → 2026-10-16:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `dma200_cash` | 11.19% | 0.90 | −24.50% |
| `dma200_gold` | 13.27% | 0.87 | −27.82% |
| `dma200_lowvol` | 13.99% | 0.78 | −29.80% |
| `dma200_mgdfut` | 10.44% | 0.74 | −24.22% |
| `dma200_bestdefense` | 12.87% | 0.82 | −25.99% |
| `dma200_graduated` | 13.71% | 0.75 | −28.32% |

## 12. Known deviations

None — original research; there is no source paper to deviate from. Note
that `bond_im`/IEF is declared in the ticker roles but unused by every
mode's logic (§2).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P (columns include the §2 tickers)
spy = P["SPY"].dropna();  MA200 = spy.rolling(200).mean() reindexed to P.index
M = last tradable day of each calendar month in P
if mode == bestdefense: MOM63[i] = P[i]/P[i].shift(63) − 1 for i in {TLT,GLD,BIL,USMV}
for each signal date T in M (chronological):
    d = latest daily index ≤ T
    s, m = spy[d], MA200[d]
    if not (finite(s) and finite(m)):  emit zero weights; continue
    if s >= m:                       w = {SPY: 1.0}
    elif defense == graduated:
        dist = (m − s)/m
        w = {SPY: 1.0}            if dist < 0.05
          = {SPY: 0.5, BIL: 0.5} if dist < 0.10
          = {BIL: 1.0}           otherwise
    elif defense == bestdefense:
        row = MOM63.loc[d].dropna()
        w = {row.idxmax(): 1.0} if row nonempty else {BIL: 1.0}   # ties → first in [TLT,GLD,BIL,USMV]
    else:  w = {DEFENSE_TICKER[defense]: 1.0}
    assert sum(w) == 1.0 (tol 1e-10)
    emit w at T
trim leading zero-weight months; forward-fill daily; each month's weights
effective from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
