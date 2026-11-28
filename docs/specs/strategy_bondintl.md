# Implementation Spec — US vs International Bond Dual Momentum (original synthesis)

**File:** `strategy_bondintl.py` (class `BondIntlDualMom`)
**Source:** Original synthesis — Antonacci (2013/2014) dual-momentum
framework applied to two bond pairs. Framework citation: Gary Antonacci,
"Risk Premia Harvesting Through Dual Momentum" (JPM 2013; book 2014).
Honest priors: Asness-Moskowitz-Pedersen (2013, JFE) — FI momentum factor
not significant on its own; Jostova et al. (2013, RFS) — bond momentum
concentrated in non-investment-grade (prior: em_dualmom > bnd_dualmom);
Geczy & Samonov — government-bond momentum weakest of all asset classes.
**Replication status:** original research — no paper publishes this rule;
no published figures to validate against.
**Spec scope:** the two registry modes below.

## 1. Modes

| Mode | Legs (roles) | Lookback |
|---|---|---|
| `bnd_dualmom` | `us`=BND, `intl`=BNDX, `cash`=BIL | 12−1 months |
| `em_dualmom` | `us`=HYG, `intl`=EMB, `cash`=BIL | 12−1 months |

Both modes: identical rule — hold 100% of the higher-return leg iff its
trailing 12−1m return is positive, else 100% BIL; monthly.

## 2. Universe (exact tickers and roles)

Per mode from registry config (`self.us`, `self.intl`, `self.cash`;
`self.legs = [us, intl]`; `self.investable = legs + [cash]`):
- `bnd_dualmom`: BND (US aggregate), BNDX (currency-hedged international
  aggregate), BIL (gate).
- `em_dualmom`: HYG (US high yield), EMB (EM dollar sovereign), BIL (gate).

Ticker roles come from config; logic never uses ticker literals.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner panel (subset to the
  mode's 3 tickers).
- **Signal calendar:** month-end = last row of each calendar month group.
- 12−1m return at month-end T uses closes through month T−1 only
  (skips the most recent month) — see §4. No lookahead.
- **Code path note:** `run_daily_direct` computes monthly picks/weights
  on the panel as passed in, then trims the track record via
  `compute_valid_start_date`. `run()` additionally strips to
  all-tickers-valid first. Under the current default panel contract
  (see §8), monthly picks are computed on the pre-trimmed panel.

## 4. Signal computation (per signal date T = month-end)

Let M_i(M) be the month-end close of leg *i* in month M. Parameters:
`lookback_months n = 12`, `skip_months k = 1`.

- Trailing 12−1 return: `trail_ret_i(T) =
  (M_i(T−1) / M_i(T−12) − 1)`.
  Code: `closes_m.shift(1).pct_change(n − k)` = `pct_change(11)` on the
  one-month-lagged series — i.e. the 11-step (12-calendar-month, skipping
  the last) return ending at T−1.
- `pick(T)`:
  - If either leg's trailing return is NaN → `np.nan` (warmup; no position).
  - Else `best = row.idxmax()` (first in column order on ties; column
    order = `[us, intl]`).
  - Return `best` if `row[best] > 0.0` (strict), else `"cash"`.

## 5. Portfolio construction (per signal date T)

- Binary 100%/0%: the picked leg (BND/BNDX or HYG/EMB) or BIL gets 1.0.
- NaN picks → zero row (no position).
- Hard invariant enforced in code: every nonzero monthly row must sum to
  exactly 1.0 (tolerance 1e-10; violation raises `RuntimeError`); the
  same check is repeated on the daily forward-filled weights.
- Daily execution: monthly weights reindexed to the union of monthly and
  daily indices, forward-filled, reindexed to daily, `fillna(0.0)`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Leg-return ties | `idxmax` → first in `[us, intl]` order wins |
| Absolute gate | Strict `> 0.0`; 0.0 goes to BIL |
| Either leg NaN | Whole pick is NaN (warmup) — never a partial pick |
| Daily leading gaps | `fillna(0.0)` — zero weights |

## 7. Gates/filters

The BIL absolute-momentum gate (winner must have a positive trailing
return) is the only gate — it is the rule's core in bond bear markets
(e.g. 2022). No regime overlay, no volatility filter.

## 8. Warmup, validity, and start of track record

- **Signal warmup:** 13 months of history for both legs (`min_history_months
  = 14` on the Algo base). The code docstring notes "no weights before 13
  months of history exist for both legs."
- **Track-record start:** `compute_valid_start_date` = max(first
  non-NaN pick, first valid BIL date). BNDX starts 2013-06-04, so
  `bnd_dualmom` history begins ~2014-06-30; HYG/EMB both start 2007, so
  `em_dualmom` starts ~2008.
- **Panel contract (Oct 18, 2026) — CODE FOLLOW-UP PENDING:** bucket (b)
  of the pre-trim analysis. The 12−1m trailing return consumes 12
  pre-signal month-ends; the runner's default `dropna(how="any")` trim
  destroys that history and delays the first live pick by up to 12
  months vs the strategy's own logic. **Recommended contract: full
  untrimmed panel in (compute-first, trim after)** — the strategy already
  trims its own track record in `run_daily_direct`; it needs a
  `prepare_panel` override returning the panel untrimmed. Runner change →
  branch + PR + Maulin's merge per §7.1. DO NOT modify code in this task.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly, fully rebalanced each month-end.
- **Signal → execution:** Convention A — `B_d[t]` = weights decided at
  month-end close *t*; the runner's `B.shift(1)` applies the one-day lag
  (2026-10-13 fix removed the stacking in-code shift). Positions effective
  the first trading day of month M+1, held (forward-filled) all month.

## 10. Worked example (`em_dualmom`)

Month-end T: 12−1m trailing returns HYG +6.3%, EMB +4.1%. best = HYG,
+6.3% > 0 → 100% HYG for month M+1.
If HYG −2.0%, EMB −0.4%: best = EMB but ≤ 0 → 100% BIL.
A tie at +1.0% goes to HYG (first in `[us, intl]` order).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, File =
`strategy_bondintl.py`):

- `bnd_dualmom`: **2.57% CAGR / 0.66 Sharpe / −8.67% MaxDD**
  (2014-06-30 → 2026-10-16).
- `em_dualmom`: **1.76% CAGR / 0.24 Sharpe / −26.55% MaxDD**
  (2014-06-30 → 2026-10-16).

Note: the docstring's earlier headline figures (bnd 2.57%/0.78/−8.67%
2014-07-02→2026-10-11; em 4.15%/0.63/−26.55% 2009-01-05→2026-10-11) were
measured under the pre-fix (double-shifted) timing path and are
superseded by the table above — notably the em_dualmom start date
(2014-06-30 in the runner vs 2009-01-05 in the docstring smoke test;
the runner window binds on the common valid period of the mode's panel).

## 12. Known deviations

None from a source paper (original synthesis). Flagged assumptions in
the code docstring: A1 12−1m momentum (a 12−0 variant untested); A2 BNDX
(hedged) as the international comparator (not unhedged BWX); A3 binary
100/0 allocation. Absolute gate uses total return (not excess over cash).

## 13. Pseudocode

```
INPUT: daily closes for the 3 mode tickers
closes_m = month-end closes
trail_ret(T) = closes_m(T-1)/closes_m(T-12) - 1 per leg   # 12-1
for each month-end T:
    if either leg NaN: emit zero row; continue
    best = argmax(trail_ret)          # us first on ties
    pick = best if trail_ret[best] > 0 else "cash"
    w = zeros; w[pick] = 1            # "cash" -> BIL
assert nonzero rows sum to 1.0
trim track record to max(first valid pick, first BIL date); ffill to daily
weights decided at month-end T; effective next trading day (runner shift)
```

---

**Spec metadata:** author batch_006, 2026-10-18. Reviewer: pending
(independent review per AGENT_PROCEDURES §4.4). Code ambiguities flagged:
none — the 12−1 construction (`shift(1).pct_change(11)`) verified against
the comment; the runner-vs-docstring start-date difference on
em_dualmom is noted in §11 as a window-binding difference, not a logic
ambiguity.
