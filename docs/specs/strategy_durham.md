# Implementation Spec — Durham Term-Structure Momentum (FRBNY 2013)

**File:** `strategy_durham.py` (class `DurhamMomentum`)
**Source:** J. Benson Durham (2013), "Momentum and the Term Structure of
Interest Rates," FRB of New York Staff Report No. 657
(https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2377379); local PDF
`docs/literature/ssrn-2377379.pdf`.
**Replication status:** labeled reconstruction (NOT "verified replication":
validation vs paper figures is not yet done — status corrected Oct 12,
2026).
**Spec scope:** the `DurhamMomentum` implementation and its single
registry mode `durham_longonly`. (`DURHAM_MODE_REGISTRY` is aliased as
`MODE_REGISTRY`.)

## 1. Modes

| Mode | `variant` | Rule |
|---|---|---|
| `durham_longonly` | `longonly` | Hold 100% of the top-ranked Treasury bucket by trailing 12-month total return |

One mode only. Parameters: `buckets = ["SHY", "IEF", "TLT"]`,
`lookback_months = 12`.

## 2. Universe (exact tickers and roles)

**Treasury maturity buckets via ETF proxies:** `SHY` = short (1–3y),
`IEF` = intermediate (7–10y), `TLT` = long (20y+). `DATA_SOURCES["yahoo"]
= ["IEF", "SHY", "TLT"]`. All three start 2002-07 (SHY 2002-07-22, IEF
2002-07-22, TLT 2002-07-26).

**Cash leg:** none — fully invested in the single top bucket at all
times.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes of the 3 ETFs from the runner's panel.
- **Signal calendar:** monthly. Month-ends are the actual last trading day
  of each calendar month via `trading_calendar.month_end(px, "last")` —
  no forward-fill ("use actual closes").
- **Score:** trailing 12-month total return, `m.pct_change(12)` on the
  month-end closes — known at the month-end close.

## 4. Signal computation (per month-end T)

**Step 1:** compute the 12-month total return for each bucket from the
month-end closes.

**Step 2:** drop NaN scores; if fewer than 2 valid buckets, no signal
that month.

**Step 3:** rank descending; the top-ranked bucket gets 100%.

**Step 4:** drop leading months with no signal
(`signals.loc[(signals.abs().sum(axis=1) > 0)]`).

## 5. Portfolio construction (per month-end T)

- **Signal-date frame (Convention A):** the monthly signals are dated at
  calendar month-ends (`resample("ME")`), which can fall on weekends;
  each is mapped to the **last trading day on/before it**
  (`px_idx.searchsorted(sig_idx, side="right") − 1`) — the close at which
  the decision is actually made (2026-10-15 fix for the #98 bug class:
  calendar vs trading-day month-ends; the pre-fix inner `.shift(1)`
  double-lagged signals by two trading days).
- `B_sig` = signals reindexed onto the daily index and forward-filled,
  with zeros before the first signal; trimmed to start at the first
  active row.
- **Weight invariant:** exactly one bucket at 1.0 each live month (or 0
  before the first signal). No leverage, no cash.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| 12-month return ties | `sort_values(ascending=False)` order (pandas stable sort — first in column order wins); ties unspecified further |
| Fewer than 2 valid buckets | No signal that month |
| Variant | `longonly` only (the `longshort` variant exists in code but is NOT in the registry) |

## 7. The omitted long/short variant

`variant="longshort"` (long 100% top bucket / short 100% bottom bucket —
the paper's "no absolute duration risk" variant) is implemented in code
but **deliberately omitted from the registry** per the house rule "only
run the ones that work": on ETF proxies it produced −2.4% excess / IR
−0.09 (2003–2026) vs the paper's +207bps / IR 1.01 on their bucket series
(1996–2013). Shorting bond ETFs in a backtest also ignores borrow costs.
Revisit only with the paper's exact maturity-bucket series.

## 8. Warmup, validity, and start of track record

- **Warmup:** the 12-month formation window needs 12 month-end closes;
  the first signal lands 12 months after the panel's start.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. All three buckets start within days of each other (July 2002),
  so **no ticker has pre-trim history to destroy** — the trim is
  legitimate and benign (pretrim_analysis.md bucket (a)). The first
  signal is 2003-07-31 regardless of contract. No `prepare_panel`
  override is needed and none exists.
- The track record starts at the first active signal month-end
  (2003-07-31); weights before sufficient history are forced to 0.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The full 100% rotates to the new top
  bucket at each month-end signal.
- **Signal → execution:** the signal computed from month-end T's close is
  decision-aligned (recorded at T) and effective from the next trading
  day (T+1) via the runner's `B.shift(1)`. No lookahead.
- **Between signals:** target weights held constant (forward-filled)
  daily until the next month-end.
- **Costs:** none modeled.

## 10. Worked example

At the June 2023 month-end the trailing 12-month total returns are:
SHY +1.2%, IEF −2.8%, TLT −9.4%.

Ranking: SHY > IEF > TLT → July 2023 is held 100% SHY (effective from
the first trading day of July). At the July month-end the scores are
recomputed; if TLT's 12-month return now leads, August rotates 100% to
TLT.

## 11. Reference results (for validation, not for fitting)

From the Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `durham_longonly`: **2.60% CAGR / 0.25 Sharpe / −31.44% MaxDD**
  (2003-07-31 → 2026-10-16).

The paper's window (Dec 1996–Jul 2013) is only partially replicable with
these tickers (all start 2002-07); the paper's published results
(long-only duration-neutral: ~120bps excess, IR ~0.79; long-short: ~207
bps excess, IR ~1.01) are NOT replicated here — not yet validated vs
paper figures. The ETF-proxy adaptation is the documented reason the
long-only mode is the surviving one.

## 12. Known deviations from the paper

1. **ETF proxies:** SHY/IEF/TLT stand in for the paper's maturity-bucket
   total-return series; the paper's 1996–2013 window is only partially
   replicable.
2. **Duration neutrality approximated:** the long-only mode holds the
   single top bucket at 100% rather than one of the paper's several
   duration-neutral constructions.
3. **Execution timing:** month-end signals apply to the following month
   with a one-trading-day execution lag (library-wide no-lookahead
   convention).
4. **Long/short variant omitted** from the registry (§7).

## 13. Pseudocode

```
INPUT: daily close panel P (SHY, IEF, TLT)
m = month_end(P, "last")                       # actual last trading day
score = m.pct_change(12)                       # trailing 12m total return
signals = zeros(score.index × buckets)
for each month-end T in score.index:
    row = score.loc[T].dropna()
    if len(row) < 2: continue
    top = row.sort_values(ascending=False).index[0]
    signals.loc[T, top] = 1.0                  # longonly
signals = signals.loc[rows with |w| > 0]       # drop leading no-signal months
# map calendar month-ends to the last trading day on/before each:
B_sig = signals reindexed: index -> px.searchsorted - 1, ffill on daily index
B_sig[dates < first signal] = 0; trim leading flat rows
each month-end's 100% top-bucket weight takes effect the next trading day
```
