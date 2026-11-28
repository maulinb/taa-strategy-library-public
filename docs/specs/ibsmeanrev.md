# Implementation Spec — Quantitativo IBS Mean-Reversion on QQQ (May 2024)

**File:** `strategy_ibsmeanrev.py` (class `IbsMeanRev`)
**Source:** Quantitativo (Substack), "A Mean Reversion Strategy with 2.11
Sharpe" (2024-05-20):
https://www.quantitativo.com/p/a-mean-reversion-strategy-with-211
**Replication status:** LABELED RECONSTRUCTION. All four experiments'
entry/exit rules are stated in prose in the post; headline stats live
in chart images (transcribed in the docstring's PAPER-UNIQUE ITEMS).
**Literature:** `docs/literature/web/quantitativo-ibs-meanrev/`
(source.md, page-text extract; full-page PDF pending a browser capture).
**Panel contract:** SELF_LOADING. Loads daily OHLC from
`data/substack_ohlc.parquet` via `data/ensure_cache.py` (PSQ added to
the builder 2026-10-23; PSQ history starts 2006-06-21 — bear-leg modes
sit in cash before that).
**Validation (2026-10-23, author windows):** `ibs_original_qqq` VERIFIED
(14.25%/2.02/−24.56%/19.9% expo vs 14.6%/1.83/−24.7%/20.0%);
`ibs_dynstop_qqq` VALIDATED-STRUCTURAL; `ibs_regime300_qqq`
VALIDATED-STRUCTURAL; `ibs_longshort` MIXED; `ibs_original_spy` control
matches the author's 18% exposure exactly. Full table in the docstring.

## 1. Modes (never collapsed — one row per mode)

| Mode | Instrument | Entry rule | Exit rule | Regime handling |
|---|---|---|---|---|
| `ibs_original_spy` | SPY | close < band AND IBS < 0.3 | close > yesterday's high | none |
| `ibs_original_qqq` | QQQ | close < band AND IBS < 0.3 | close > yesterday's high | none |
| `ibs_regime300_qqq` | QQQ | same, only if close > 300-SMA | close > yesterday's high | bear = 100% cash |
| `ibs_dynstop_qqq` | QQQ | close < band AND IBS < 0.3 | close > yesterday's high OR close < 300-SMA | none (stop instead) |
| `ibs_longshort` | QQQ / PSQ | same rules on active leg | same exits on active leg | bull: QQQ machine; bear: PSQ machine (own OHLC) |

where `band = rolling-10d high − 2.5 × rolling-25d mean(high−low)`,
`IBS = (close−low)/(high−low)`, SMA = 300-day on the ETF's closes.
Rolling inclusivity, exactly as coded: the 10-day high is the max
INCLUDING day *t*, the 25-day mean range includes day *t*, and the
300-SMA is the simple mean including day *t*, each with `min_periods`
equal to its window (no partial-window values). Bull is strict:
`bull = close > 300-SMA`; equality reads as bear, and before the SMA
is valid bull is False (NaN comparison filled False).

## 2. Signal timing

Daily cadence (genuinely daily — the source is intraday/daily).
Signals are computed at the close of day *t* from OHLC through *t*;
the target weight is held from day *t+1* (library Convention A: the
runner applies `B.shift(1)`). Indicators are computed on the
post-start series only: the mode's `start` date (SPY 1993-01-01, QQQ
1999-01-01 — including `ibs_longshort`, whose start is the QQQ start,
not PSQ inception) truncates the OHLC frame before any rolling
computation, so the warmup below is counted from the mode start, not
from earlier history.
Calendar definition: `td` is the set of days with a non-NaN ETF close
after the mode start; the ETF high/low/close series are reindexed to
`td` and all rolling/SMA computation runs over `td`.
Warmup, per mode (exactly as coded — NOT a uniform 300 days):
- Original modes and `ibs_dynstop_qqq`: entry needs only the 25-day
  range / 10-day high warmup, so positions can exist from day 25.
  For dynstop the SMA stop is inert until the 300-SMA is valid (a NaN
  SMA comparison is False); dynstop is explicitly allowed long while
  the SMA is still invalid.
- `ibs_regime300_qqq`: entry is additionally gated by bull, and bull
  is False until the 300-SMA is valid, so no entry before day 300;
  before that the mode reads as bear/cash (bear day resets the
  machine to flat).
- `ibs_longshort`: before the 300-SMA is valid, bull is False, so the
  regime reads as bear (PSQ machine active if PSQ data exists, QQQ leg
  gated off). In actual data this pre-SMA longshort case is moot —
  PSQ does not exist until 2006-06-21, well after the SMA becomes
  valid — but the rule is as stated for a builder with hypothetical
  early PSQ data.
No zero-filling — weights stay cash until all indicators are valid. A
zero-range day (high == low) makes IBS NaN, so entry cannot fire that
day. The PSQ leg has its own effective warmup: 25 PSQ trading days
after PSQ inception (2006-06-21).
Same-bar entry+exit precedence, exactly as coded: when the machine is
already long and exit fires, it goes flat and entry is NOT
re-evaluated that bar (exit wins, no same-bar re-entry); when the
machine is flat, entry fires regardless of that bar's exit signal
(exit is meaningless when flat).
PSQ signals are computed on the parquet-index series (all parquet
dates ≥ the mode start, INCLUDING NaN rows — a NaN row consumes a
window slot under `min_periods=25`, so window composition after any
PSQ gap differs from a PSQ-dropna calendar), then reindexed onto the
QQQ trading-day calendar `td` with missing days filled False. On top
of that, the loop gates on `psq_ok` (PSQ close non-NaN on that `td`
day): on a bear day where the PSQ close is missing on a QQQ trading
day, the code FORCES the PSQ machine flat, whereas a builder holding
on a False signal would hold the prior position — the forced-flat
rule is the coded behavior. (In the actual backtest both PSQ edges
are moot: QQQ/PSQ calendars coincide after PSQ inception and the
pre-2006 PSQ position is already flat.)

## 3. State machine

Per-leg boolean position: flat → long when entry fires; long → flat
when exit fires; otherwise hold. The two machines in `ibs_longshort`
do NOT both freeze when inactive — the code behaves as follows, and
this section describes the code, not the post (the post does not
specify this edge; labeled assumption A2):
- The QQQ machine updates every day regardless of regime; its weight
  is gated by the bull regime (weight = bull AND position), so in bear
  markets its state keeps evolving but earns nothing.
- The PSQ machine updates only in bear markets; outside bear markets
  it is reset to flat (not frozen). On a flip to bear, the PSQ machine
  therefore starts flat, not from a frozen prior state.
- In `ibs_regime300_qqq` (single machine), a bear day resets the
  machine to flat.
- In `ibs_dynstop_qqq`, the SMA exit fires only once the 300-SMA is
  valid; before that, a NaN SMA comparison is False, so the dynamic
  stop cannot trigger.
- In `ibs_longshort` before the 300-SMA is valid, bull is False, so
  the regime reads as bear: the PSQ machine is active (if PSQ data
  exists) and the QQQ leg is gated off.
- In `ibs_regime300_qqq` before the 300-SMA is valid, bull is False,
  so the mode reads as bear/cash (bear day resets the machine to
  flat) — stated here as well as in §2 so no mode's pre-SMA behavior
  has to be inferred.

Weight formulas, exactly as coded (binary 100%/0%, never both legs,
no leverage; PSQ is held LONG as an inverse ETF, never a short of
QQQ):
- Single-leg modes: `B[ETF] = position` (1.0 long, 0.0 flat),
  `B[cash] = 1.0 − position`.
- `ibs_longshort`: `B[QQQ] = bull AND pos_e`, `B[PSQ] = (NOT bull)
  AND pos_p`, `B[cash] = 1.0 − B[QQQ] − B[PSQ]`.
- The PSQ leg exits only on `close > prior PSQ high` — no dynstop-style
  SMA stop exists for PSQ and no PSQ SMA is computed.

Return-series construction, exactly as coded:
- Risky returns are `1 + close pct_change` with `fill_method=None`
  (no forward-fill): ETF on the `td` calendar; PSQ pct-change computed
  on the parquet-dates series BEFORE alignment to `td` (so a return
  spanning a PSQ gap is preserved, not split).
- The first `td` day's return is NaN (skipped by accounting).
- `X` carries no `RF` return series (see §4).

## 4. Cash leg

Uninvested weight earns 0% in this implementation — not the French
daily risk-free rate, despite the `RF` column label. The code's `B`
frame carries an `RF` column, but its `X` frame carries no `RF`
return series, so both standalone accounting (AlgoResult, NaN
contributions skipped) and runner accounting (RF is not in the
runner's panel, so no series is injected) give the cash weight a
0% return. The `RF` label is repo convention only. The author's cash
convention is unstated; gross-of-costs in both cases. The validated
numbers in the docstring use 0% cash.

## 5. Per-mode parameter table

| Parameter | Value | Source |
|---|---|---|
| Range lookback | 25 days | post, rule 1 |
| High lookback (band) | 10 days | post, rule 3 |
| Band multiplier | 2.5 | post, rule 3 |
| IBS entry threshold | < 0.3 | post, rule 4 |
| Regime SMA | 300 days | post, experiments 3–5 |
| Exit | close > prior day's high | post, rule 5 |

## 6. Known divergences from the source

1. Execution at close vs next-day: the post is silent; we apply the
   library's next-day Convention A (labeled).
2. The author's Sharpe is the Sharpe of the invested-day return stream;
   library all-days Sharpe reads ~sqrt(exposure) lower (documented in
   the docstring's SOURCE section).
3. PSQ pre-2006-06: bear regimes sit in cash (real PSQ did not exist).
4. The 300-SMA filter's exact construction (simple vs adjusted closes)
   is unstated; we use auto_adjusted closes.

## 7. Maintenance

Same contract as the file's MAINTENANCE NOTE: any change to logic,
thresholds, universe, rebalance, or data must update the file
docstring's matching section and this spec. Re-run
`run_validation()` after any change.
