# Implementation Spec — Significant-Days SPY Mean-Reversion

**File:** `strategy_sigdays.py` (class `SignificantDays`)
**Source:** Quantpedia, "Automated Trading Edge Analysis"
(https://quantpedia.com/automated-trading-edge-analysis/?a=6080); saved PDF
snapshot at `docs/literature/web/sigdays-quantpedia/paper-page.pdf`
(captured 2026-10-17).
**Replication status:** rule replication from the published article text (the
article's own tables/figures of risk-return characteristics were not
retrievable; only the qualitative findings are stated).
**Spec scope:** the single mode `sigdays`.

## 1. Modes

| Mode | Rule |
|---|---|
| `sigdays` | Long variant only: long 100% SPY the day after a "significant" down day (day t's return among the 25 lowest of the trailing 250 daily returns); otherwise 100% BIL. One-day hold — a fresh signal is evaluated every day. |

The article's short variant (short after the highest-return days) is NOT
implemented: the article itself reports it works only during bear markets
and its edge is "not so straightforward" (our deviation 1).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Use |
|---|---|---|
| `spy` | SPY | the traded asset |
| `cash` | BIL | idle leg (T-bill ETF, ~4% risk-free carry over the measured window) |

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return SPY (auto-adjusted) + BIL from the runner's
  price cache.
- **Significant day:** on day t, `r_t` = SPY's total daily return. Day t is
  significant iff `r_t` ranks among the **25 lowest of the trailing 250
  daily returns** — i.e. at/below the trailing 10th percentile. Computed as
  `q = r.rolling(250, min_periods=250).quantile(25/250, interpolation="lower")`
  and `significant = (r <= q) & r.notna() & q.notna()`. Full 250-day window
  required (no lookahead); tie-breaking by count (the `<=` convention).
- **Our deviation:** SPY total-return series rather than the article's
  price-return series (dividend-yield noise relative to the bounce edge);
  idle days earn BIL rather than zero-return cash.

## 4. Signal computation (per date t)

- If day t is significant: `B[t, SPY] = 1.0`.
- Else: `B[t, BIL] = 1.0`.
- Warmup mask: no weights before the 250-day window is full.
- The result trims leading no-position rows (never emits pre-data weights).

## 5. Execution timing

**Convention A:** the runner applies `B.shift(1)` — the position is taken
for the day AFTER the significant day, matching the article's "go long the
next day". One-day hold; a new signal is evaluated every day.

**Integration note:** the class defines `run(price_df) -> SigDaysResults`
(a dataclass with B / X / equity) rather than the library's standard
`run_daily_direct() -> AlgoResult` path. Callers must use `run()` and apply
the shift themselves (as the module's own `main()` does).

## 6. Warmup

`min_history_days = 252` (250-day window + 2). The 10th-percentile signal is
defined only after 250 valid trailing daily returns; the leading
no-position period is trimmed from the result.

## 7. Panel contract

**Runner default panel (no `prepare_panel` override).** `run()` reads SPY
and BIL from the supplied price frame (raises if SPY is missing), dedupes
the index, forward-fills zeros→NaN, and proceeds. No self-loading.

## 8. Reference results (for validation, not for fitting)

Measured on SPY+BIL, **2008-05-27 → 2026-10-13** (docstring SOURCE block):

- `sigdays`: **5.69% CAGR / 0.58 Sharpe / −16.89% MaxDD**; in SPY on 10.1%
  of days (matches the ~25/250 design share).

No published CAGR/Sharpe/MaxDD figures were available from the article, so
validation is qualitative: average next-day return after a significant day
is **+0.18%** with a **57.8% hit rate**, vs unconditional **+0.05% / 54.0%**
— the positive-edge character the article claims is confirmed, though no
printed figure exists to match against.

## 9. Known deviations / ambiguity flags

1. Long variant only (short variant unreliable per the article itself).
2. Idle days in BIL rather than idle cash.
3. SPY total-return rather than price-return series.
4. `run()` returns `SigDaysResults`, not `AlgoResult` — the runner must
   adapt (see §5).

## 10. Pseudocode

```
INPUT: daily SPY, BIL closes (runner panel)
r = SPY.pct_change()
for each day t (t >= 250th day):
    q_t = 10th percentile of r over the trailing 250 days (inclusive of t)
    significant_t = (r_t <= q_t)
    B[t] = 1.0 SPY if significant_t else 1.0 BIL
trim leading no-position rows
# Runner B.shift(1): hold SPY on the day AFTER the significant day; one-day hold.
```
