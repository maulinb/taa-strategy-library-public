# Implementation Spec — Bond Class Momentum Rotation (original synthesis)

**File:** `strategy_bondclass_mom.py` (class `BondClassMom`)
**Source:** Original synthesis — building blocks from Jostova, Nikolova,
Philipov & Stahel (2013) "Momentum in Corporate Bond Returns"
(non-investment-grade momentum), Ilmanen (2011) "Expected Returns" ch. 9–10
(duration/credit timing framework), Antonacci (2014) "Dual Momentum
Investing" (absolute-momentum cash gate), Asness-Moskowitz-Pedersen (2013)
"Value and Momentum Everywhere" (caution: fixed-income momentum factor not
significant).
**Replication status:** labeled original synthesis — no source paper
implements ETF-level bond class rotation; there are no published figures
to validate against.
**Spec scope:** the three registry modes below.

## 1. Modes

| Mode | Sleeve ETFs (roles) | Rule |
|---|---|---|
| `credit_mom` | `hy`=HYG, `ig`=LQD, `treasury`=TLT, `cash`=BIL | Top-1 of 3 by trailing 6m total return; BIL gate |
| `duration_mom` | `long`=TLT, `intermediate`=IEF, `short`=SHY, `cash`=BIL | Top-1 of 3 by trailing 6m total return; BIL gate |
| `tips_mom` | `tips`=TIP, `nominal`=IEF, `cash`=BIL | Top-1 of 2 by trailing 6m total return; BIL gate |

All three modes: `lookback_months=6`, 100% to the winner, monthly.

## 2. Universe (exact tickers and roles)

Per mode (`self.risky` = all roles except `cash`; `self.investable` =
sorted union of risky + cash):
- `credit_mom`: HYG, LQD, TLT + BIL
- `duration_mom`: TLT, IEF, SHY + BIL
- `tips_mom`: TIP, IEF + BIL

Ticker roles come from the registry config; logic reads `self.tickers`
and `self.risky`, never ticker literals.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner panel (subset to the
  mode's `investable` set).
- **Signal calendar:** month-end = last row of each calendar month group
  (`groupby(index.to_period("M")).tail(1)`; PeriodIndex converted to
  month-end timestamps).
- Signals use monthly closes through month *M* only (no lookahead).
- **IMPORTANT code path note:** `run_daily_direct` computes monthly
  weights on the panel as passed in, then separately trims the track
  record via `compute_valid_start_date`. `run()` calls
  `strip_until_all_tickers_valid(S)` before `run_daily_direct`. Under the
  current default panel contract (see §8), the monthly weights are
  therefore computed on the pre-trimmed panel — the strategy does NOT
  itself re-expand the history.

## 4. Signal computation (per signal date T = month-end)

Let P_i(M) be the month-end close of asset *i* in month M.

- Trailing 6-month total return: `mom_i(M) = P_i(M)/P_i(M−6) − 1`
  for each risky asset.
- Drop NaN: `m = mom.loc[M].dropna()`; if empty → no position (zero row).
- Winner: `top = m.idxmax()` — pandas `idxmax` returns the FIRST
  occurrence in column order on ties (column order = `self.risky` =
  registry dict order excluding cash).
- If `m[top] > 0` (strict): weight 1.0 to `top`.
- Else (winner's 6m return ≤ 0): weight 1.0 to BIL (absolute-momentum
  gate, Antonacci-style).

## 5. Portfolio construction (per signal date T)

- Binary 100%/0%: the winner or BIL gets 1.0; everything else 0.0.
- Weight invariant: every non-warmup month-end row sums to exactly 1.0
  (constructed as such; no renormalize step).
- Daily execution: monthly weights reindexed to the union of monthly and
  daily indices, forward-filled, then reindexed to the daily price index
  (post-`compute_valid_start_date` trim). `fillna(0.0)` for leading gaps.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Momentum ties | `idxmax` → first in `self.risky` column order wins |
| Gate | Strict `> 0`; a 0.0 winner goes to BIL |
| NaN momentum (any leg) | Dropped from that month's ranking; empty → no position |
| Daily ffill gaps before first month-end | `fillna(0.0)` — zero weights |

## 7. Gates/filters

The BIL absolute-momentum gate (§4) is the only gate. No regime overlay,
no volatility filter, no turnover control.

## 8. Warmup, validity, and start of track record

- **Signal warmup:** 7 months — 6-month lookback + 1 (shift) — no weights
  emitted before 7 months of price history. `min_history_months =
  lookback_months + 1 = 7`.
- **Track-record start:** `compute_valid_start_date` = max first-valid
  date across the investable set, additionally requiring ~252 daily
  observations per asset (raises `ValueError` below that).
- **Panel contract (Oct 18, 2026) — CODE FOLLOW-UP PENDING:** this strategy
  is in the pre-trim analysis's bucket (b): the 6-month lookback consumes
  pre-trim month-ends, so the runner's default `dropna(how="any")` trim
  delays the first live signal by up to 6 months relative to the
  strategy's own logic and discards valid warmup history. **Recommended
  contract: full untrimmed panel in (compute-first, trim after)** — the
  strategy already trims its own track record in `run_daily_direct` via
  `compute_valid_start_date`; it needs a `prepare_panel` override that
  returns the panel untrimmed. DO NOT modify code in this spec task; the
  override must go through the normal runner-change process
  (branch + PR + Maulin's merge per §7.1).

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Fully rebalanced at each month-end.
- **Signal → execution:** Convention A — `B_d[t]` carries the weights
  decided at month-end close *t*; the runner's `B.shift(1)` applies the
  one-day execution lag (2026-10-13 fix removed the stacking in-code
  `.ffill().shift(1)`). Positions take effect on the first trading day of
  month M+1 and are held (forward-filled) through the month.

## 10. Worked example (`credit_mom`)

Month-end M, 6-month trailing returns: HYG +4.2%, LQD +1.8%, TLT −0.5%.
Winner = HYG, m[top] = +4.2% > 0 → 100% HYG for month M+1.
If instead all three were negative (e.g. HYG −1.0% best), the month gets
100% BIL. A tie at +3.0% between HYG and LQD goes to HYG (first in risky
order hy/ig/treasury).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, File =
`strategy_bondclass_mom.py`):

- `credit_mom`: **5.76% CAGR / 0.51 Sharpe / −18.86% MaxDD**
  (2007-11-30 → 2026-10-16).
- `duration_mom`: **1.66% CAGR / 0.15 Sharpe / −25.31% MaxDD**
  (2007-11-30 → 2026-10-16).
- `tips_mom`: **3.56% CAGR / 0.64 Sharpe / −10.13% MaxDD**
  (2007-11-30 → 2026-10-16).

## 12. Known deviations

None from a source paper — this is an original synthesis. Design choices
documented in the code docstring: 6m lookback (bond trends are
shorter-lived than equity trends), top-1 concentration, BIL (not SHY) as
the zero-duration safe haven. Honest literature prior: ETF-level bond
momentum is weaker than the single-bond literature (Asness et al. find no
significant FI momentum factor).

## 13. Pseudocode

```
INPUT: daily closes for the mode's investable set
prices_m = last row of each calendar month
for each month-end M:
    mom[i] = prices_m[i](M)/prices_m[i](M-6) - 1 for i in risky
    drop NaN; if none: emit zero row; continue
    top = argmax(mom)            # first in risky order on ties
    w = zeros; w[top] = 1 if mom[top] > 0 else w[cash] = 1
weights computed on the (possibly pre-trimmed) input panel
trim track record to max first-valid date; ffill monthly weights to daily
weights decided at month-end M; effective next trading day (runner shift)
```

---

**Spec metadata:** author batch_006, 2026-10-18. Reviewer: pending
(independent review per AGENT_PROCEDURES §4.4). Code ambiguities flagged:
none — tie-breaking via `idxmax` first-occurrence semantics confirmed by
reading the call.
