# Implementation Spec — JPMDuration: 5-signal duration framework (labeled reconstruction)

**File:** `strategy_jpmduration.py` (class `JPMDuration`)
**Source:** J.P. Morgan Asset Management, "JPM View", April 2024
(described as a leaked PDF; no public copy located — web search Oct
2026 found no verifiable record of the document or its 5-signal
framework).
**Replication status:** ***LABELED RECONSTRUCTION — DO NOT ATTRIBUTE
TO J.P. MORGAN.*** The signal NAMES (PMI momentum, earnings-revision
momentum, bond price momentum, equity price momentum, carry-to-risk
decile sizing) are the only elements taken from the source
description; every threshold, lookback, vote rule, and the
aggregation/sizing scheme are OUR SPECIFICATION ([R1]–[R6]).
**Spec scope:** the single registry mode `jpmduration`.

## 1. Modes

| Mode | Rule |
|---|---|
| `jpmduration` | Monthly 5-signal duration framework: four macro/market-momentum votes set direction (long/short/neutral duration); a carry-to-risk decile sizes the position. Long-only via TLT/IEF/SHY. |

## 2. Universe (exact tickers and roles)

Per-mode ticker roles (module `_TICKERS`, the single place tickers are
declared):

| Role | Ticker |
|---|---|
| `bond_long` | TLT (long-duration leg) |
| `bond_mid` | IEF (intermediate-duration; the neutral stance) |
| `cash` | SHY (short-duration / cash leg) |
| `equity` | SPY (equity-momentum signal input; not held) |

Investable columns = `[TLT, IEF, SHY]`. SPY is signal-only.

Non-price data (loaded from files, NOT from the price panel):
- **PMI:** monthly ISM Manufacturing PMI from
  `data/jpmduration_macro.csv` (third-party mirror of ISM releases —
  FRED removed the ISM PMI series in Jun 2016 over licensing).
- **Carry inputs:** monthly DGS10/DGS1 (FRED) via `data_loader`
  from `data/fred_cache.csv`.
- **Earnings-revision breadth:** monthly cross-sectional mean of the
  PIT `rev_3m` analyst-grade-revision panel
  (`data/earnrev_revision.parquet`, FMP-sourced; documented IBES EPS
  revision proxy; starts 2011-12 — binds the live start).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for TLT/IEF/SHY/SPY from the runner panel.
- **Month-end grid:** actual last trading-day row per calendar month;
  macro series live on the calendar month-end grid; the two grids are
  aligned positionally (macro value for calendar month M pairs with the
  trading month-end of M).
- **Trailing-month hygiene [R7]:** the last calendar month is dropped
  only when its last trading day is more than 3 days before the
  calendar month-end (a genuinely partial month). A complete month
  ending on a Friday (gap ≤ 3 days) is KEPT — fixed 2026-10-13 (the
  old exact-equality check dropped every such month and left stale
  1-month-old votes via ffill).
- **PMI publication lag [R1]:** at signal month-end i the latest
  knowable PMI is month i−1 (released the 1st business day of i+1) —
  implemented as `pmi_cal.shift(1)`.
- **Costs:** none modeled.

## 4. Signal computation (per month-end T)

Four directional votes, each ∈ {−1, 0, +1} (+1 = long duration,
−1 = short duration):

**[R1] PMI momentum** (3m change, 1m publication lag):
dpmi = PMI(i−1) − PMI(i−1−3). Rising (> +0.5) → −1 (short duration);
falling (< −0.5) → +1 (long); |Δ| < 0.5 → 0 (neutral band
`PMI_NEUTRAL_BAND = 0.5` points).

**[R2] Earnings-revision momentum** (3m change in breadth):
db = breadth(T) − breadth(T−3m). Rising (> +0.02) → −1; falling
(< −0.02) → +1; |Δ| < 0.02 → 0 (`EARNREV_NEUTRAL_BAND = 0.02`).

**[R3] Bond price momentum:** TLT trailing-12m total return.
> 0 → +1; < 0 → −1; exactly 0 or NaN → 0.

**[R4] Equity price momentum:** SPY trailing-12m total return.
> 0 → −1 (risk-on → short duration); < 0 → +1; exactly 0 or NaN → 0.

**Net vote** = sum of the four votes ∈ {−4 … +4}.

**[R5] Carry-to-risk sizing:**
carry = DGS10 − DGS1;
risk = trailing-12m std of monthly ΔDGS10;
CTR = carry / risk;
decile d ∈ 1..10 = rank of CTR vs its own trailing 120 months
(`ceil(10 × rank)`, min 120 valid observations required (`CARRY_DECILE_MONTHS = 120`), else NaN).

**No-input hygiene:** any month-end where PMI, breadth, TLT, SPY, or
the decile is missing gets its net vote masked to NaN and emits
all-zero weights — never forward-filled into a fake position.

## 5. Portfolio construction (per month-end T)

[R6] Long-only mapping of the duration stance, sized by the
carry decile d:

| Net vote | Allocation |
|---|---|
| > 0 (long) | TLT: d/10, SHY: 1 − d/10 |
| < 0 (short) | SHY: (11−d)/10, IEF: 1 − (11−d)/10 |
| = 0 (neutral) | 100% IEF |
| No input (NaN) | 0% (inactive) |

Rationale (ours): high carry-to-risk pays you to own duration, so it
scales long bets up and short bets down. Weights sum to exactly 1.0 on
all active months (asserted to 1e-10).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| PMI band | \|3m Δ\| < 0.5 points → neutral (strict inequalities for ±1) |
| Earnrev band | \|3m Δ\| < 0.02 → neutral |
| Zero 12m momentum | → neutral vote (0), not long/short |
| Decile ties | `rank = (w <= ctr).sum()/len(w)` — ties count toward the higher decile |
| Missing decile | Month masked inactive (no position) |

## 7. Warmup, validity, and start of track record

- `compute_valid_start_date`: binding constraint is the
  earnings-revision panel (starts 2011-12) + 3m breadth change →
  ~2012-03-31; also needs 12m of TLT price history. Recorded window
  starts 2012-04-02 (§11).
- `min_history_months=12` (nominal; the real gates are the file-based
  series above).
- The daily frame is sliced to `start_date`; nothing before is in the
  track record.

## 8. Panel contract

**DEFAULT trim** (no `prepare_panel` override; no
`PIT_MANAGED_UNIVERSE` / `SELF_LOADING`). Two things to keep distinct:

1. The runner trims the 4-ticker PRICE panel `[TLT, IEF, SHY, SPY]` to
   its common valid period. The class's own `run()` deliberately does
   NOT strip again ("Do NOT strip before computing signals").
2. The PMI / DGS10 / DGS1 / earnrev series are loaded from separate
   files, NOT from the price panel — the panel trim cannot touch them,
   and their long histories (PMI from 1948+, 120m carry decile) are
   intact regardless.

The 12m price-momentum legs ([R3]/[R4]) are computed on the trimmed
price panel, so their warmup restarts at the trim date — but the trim
date (≈ SHY inception 2002-07-30) is a decade before the earnrev-bound
live start (~2012-03), so no live signal is affected. The code comment
about the carry decile "needing the full 10y+ yield history" refers to
the file-loaded FRED series, not the price panel — the default trim is
safe here, but only because of that separation. **Reviewer: any future
change that moves macro inputs into the price panel must re-examine
this contract.**

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Fully repositioned every month-end.
- **Signal → execution:** Repo Convention A — B[t] = weights decided
  at close t; the runner's single `B.shift(1)` applies the one-day lag
  (positions effective next trading day). No lookahead; the PMI
  publication lag (§3) is the only deliberate delay.
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

Month-end T. PMI 3m change +0.8 (rising → −1); earnrev breadth 3m
change −0.05 (falling → +1); TLT 12m +4.0% (→ +1); SPY 12m +12%
(→ −1). Net = −1+1+1−1 = 0 → **100% IEF** (neutral). If instead PMI
were falling (−0.9 → +1): net = +2 → long stance; carry decile d=7 →
TLT 70%, SHY 30%.

## 11. Reference results (for validation, not for fitting)

**NOT VALIDATABLE against the source** — no published figures exist
for the framework, and the internals are reconstructed. Internal
statistics are recorded for the record only; the file docstring
carries no headline CAGR/Sharpe. Observed drawdown episodes (own
backtest, 2012-04-02 → 2026-10-14):

- 2020-08-04 → 2022-10-24: **−16.14%**, not recovered as of
  2026-10-14 (2022 hiking-cycle bond bear; net votes deadlocked near
  zero → 100% IEF through the drawdown).
- 2012-06-01 → 2013-09-05: −10.08% (taper tantrum; recovered
  2015-01-05).
- 2016-07-08 → 2018-02-21: −8.99% (recovered 2019-08-05).

Lesson recorded in-file: the "neutral" 100% IEF default is not a safe
harbor in a bond bear market. **Reviewer: run `main()` and record
headline CAGR/Sharpe/MaxDD here if they are to be quoted.**

## 12. Known deviations from the paper / write-up

Everything structural is a deviation by construction ([R1]–[R6] are
our spec — see §4/§5). Data substitutions: PMI from a third-party ISM
mirror (FRED removed the series Jun 2016); earnings revisions via the
repo's FMP analyst-grade-revision panel (IBES unavailable). Long-only
TLT/IEF/SHY mapping of the paper's long/short/neutral stance.

## 13. Pseudocode

```
INPUT: daily closes [TLT, IEF, SHY, SPY] (default-trimmed panel)
       + files: PMI (monthly), DGS10/DGS1 (monthly), earnrev breadth (monthly)
me = trading month-ends; drop trailing partial month if > 3 days short   # [R7]
cal = calendar month-end grid aligned to me
for each month-end T (calendar i):
    dpmi  = PMI(i-1) - PMI(i-4)                       # 1m publication lag
    v_pmi = -1 if dpmi > 0.5 else +1 if dpmi < -0.5 else 0
    db    = breadth(i) - breadth(i-3)
    v_er  = -1 if db > 0.02 else +1 if db < -0.02 else 0
    v_bond = sign(TLT 12m return) with 0/NaN -> 0      # +1 long duration
    v_eq   = -sign(SPY 12m return) with 0/NaN -> 0      # risk-on -> short
    net = v_pmi + v_er + v_bond + v_eq
    CTR = (DGS10 - DGS1) / std_12m(monthly dDGS10)
    d = decile of CTR vs trailing 120m (NaN if < 120 obs)
    if any input missing: emit zero weights; continue
    if net > 0:    w = {TLT: d/10, SHY: 1 - d/10}
    elif net < 0:  w = {SHY: (11-d)/10, IEF: 1 - (11-d)/10}
    else:          w = {IEF: 1.0}
    assert sum(w) == 1.0
    emit w as decision weights for T   # Convention A; runner shifts +1
track record starts ~2012-03-31 (earnrev panel binds)
```
