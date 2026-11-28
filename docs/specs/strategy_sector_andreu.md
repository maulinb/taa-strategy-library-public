# Implementation Spec — Andreu et al. (2013) industry-ETF momentum (J/K)

**File:** `strategy_sector_andreu.py` (class `SectorAndreuAlgo`)
**Source:** Andreu, Swinkels & Tjong-A-Tjoe (2013), "Can exchange traded
funds be used to exploit industry and country momentum?", Financial
Markets and Portfolio Management 27(2), 127–148 (SSRN 1150972).
**Replication status:** labeled reconstruction of the paper-faithful
J/K long-short (spec recovered 2026-10-10 from the AgPa #73 summary of
the published text; the builder's original spec was wrong on four
points and has been corrected); `andreu_mom` is a practitioner
long-only variant and NOT the paper.
**Spec scope:** the `SectorAndreuAlgo` class and its 3 registry modes
(`MODE_REGISTRY` — note: this file names it `MODE_REGISTRY`, not
`ANDREU_MODE_REGISTRY`).

## 1. Modes

| Mode | J | K | skip | long_short | universe | label |
|---|---|---|---|---|---|---|
| `andreu_jk12_3` | 12 | 3 | 0 | `True` | ETF9 (9 ETFs) | Paper spec: J=12/K=3 worked example, L/S overlapping |
| `andreu_jk6_3` | 6 | 3 | 0 | `True` | ETF9 (9 ETFs) | Paper robustness range: J=6/K=3, L/S overlapping |
| `andreu_mom` | 12 | — | 1 | `False` | 11 ETFs | Practitioner variant (NOT the paper): long-only top-3 12-1, monthly |

Per-mode parameter details:

| Parameter | `andreu_jk12_3` | `andreu_jk6_3` | `andreu_mom` |
|---|---|---|---|
| formation `J` (months) | 12 | 6 | 12 |
| holding `K` (months) | 3 | 3 | 1 (monthly rebalance) |
| `skip` (months) | 0 (paper states no skip) | 0 | 1 |
| `n_top` | 1 (single best/worst per cohort) | 1 | 3 |
| long/short | long-short, dollar-neutral | long-short, dollar-neutral | long-only |

## 2. Universe (exact tickers and roles)

- **ETF9** (paper's 9-ETF universe; XLC/XLRE did not exist in the paper
  window): XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY.
- **11-ETF universe** (`andreu_mom` only): the 9 above + XLC + XLRE.
- Registry ticker roles: `{"cash": "BIL"}` — declared in every mode but
  **never used by the signal logic** (the J/K book is dollar-neutral
  with no cash leg; the mom variant is fully invested). Keep the role
  for registry consistency.
- Data: `data/sector_etf_prices_11.parquet` (11 XL* daily closes),
  self-loaded by `load_sector_panel(universe)`; `DATA_SOURCES` also
  lists the 11 XL* + BIL under yahoo.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the sector parquet.
- **Momentum grid:** `momentum_J` resamples to **calendar month-end
  labels** (`month_end(px, "last")`); the signal's prices are the last
  trading day at or before each label (`t_sig = px.index[px.index <=
  t][-1]`).
- `signal(t) = P(t−skip)/P(t−skip−J) − 1`, known at month-end t; NaN
  unless all J+skip month-end closes are valid (no backfill through
  warmup).

## 4. Signal computation

### 4a. J/K long-short modes (`andreu_jk12_3`, `andreu_jk6_3`)

Paper-faithful Jegadeesh–Titman overlapping cohorts. Each signal
month-end t (with all 9 momentum values non-NaN):

1. Rank the 9 ETFs by J-month return; `w = idxmax`, `l = idxmin`
   (single best / single worst).
2. Record the cohort at `t_sig` (last trading day ≤ t) through `last`,
   where `last` = the trading day BEFORE the last trading day ≤
   t + K calendar month-ends. (Recording stops one day early so that
   after the runner's `B.shift(1)` the position lands exactly on
   [t_sig+1, end] with K live cohorts and no boundary overlap —
   Convention A fix, 2026-10-14.)
3. `B_d[t_sig:last, w] += 1/K`; `B_d[t_sig:last, l] -= 1/K`.

Result: K overlapping cohorts always live; each cohort is 1/K long the
winner and 1/K short the loser. Long side sums to +1.0, short side to
−1.0 — **dollar-neutral, gross 2.0, net 0**.

### 4b. Practitioner variant (`andreu_mom`)

Top-3 by 12-1 momentum (`form=12, skip=1`), equal-weighted 1/3 each,
monthly rebalance: `Bm[t, picks] = 1/3`. Forward-filled to daily, then
`.shift(1)` **baked into the returned `B_d`** (see §9 flag).

## 5. Portfolio construction

- J/K modes: `B_d` holds **Convention-A decision weights** (recorded at
  the signal close); the single execution shift is applied downstream
  (runner's `B.shift(1)`, or `run_daily_direct`'s `B_eff =
  B_d.shift(1)`).
- Leading all-zero rows are trimmed (`_prepare` starts at the first
  non-zero row).

## 6. Tie-breaking and edge cases

| Decision | Rule |
|---|---|
| `idxmax`/`idxmin` ties | pandas `idxmax` returns the first maximal label (column order) — code behavior, not paper-specified |
| Signal month with any NaN momentum (J/K) | Whole month skipped (`mom.loc[t].notna().all()` required) |
| Fewer than `n_top` valid momenta (`andreu_mom`) | Month skipped |

## 7. Costs

`COST_BPS = 0.0002` (2bps) on one-way turnover:
`turnover = B_d.diff().abs().sum(axis=1)/2`;
`port = (B_eff·(X_d−1)).sum() − turnover·COST_BPS`.
(The paper reports gross and a 0.65%/trade break-even — documented
deviation.)

## 8. Warmup, validity, and start of track record

- J/K: needs J+skip valid month-ends per ETF (12 for jk12_3, 6 for
  jk6_3); the track record starts at the first signal month-end with
  all-ETF-valid momentum — 1999-12 (jk12_3) / 1999-06 (jk6_3) in the
  reference data; `andreu_mom` from 2000-02.
- **Panel contract:** no `prepare_panel` override. The strategy
  **self-loads** `data/sector_etf_prices_11.parquet` via
  `load_sector_panel(universe)`; when `prices_daily` is supplied it
  filters to the universe columns. The runner panel contract is
  effectively moot.

## 9. Rebalance schedule and execution timing

- **J/K modes:** a new cohort is formed every month-end and each is
  held K=3 months (overlapping; 1/K gradual build-up — NOT a monthly
  top-N rebalance).
- **`andreu_mom`:** monthly rebalance.
- **Signal → execution:** Convention A — decision weights recorded at
  the signal close, position on from the **next trading day**.

> **Fixed 2026-11-14 (forensic audit batch 2):** the mom branch no
> longer pre-shifts `B_d` — it records decision weights at `t_sig`
> (last trading day ≤ the signal's month-end label) with
> `self._B_is_decision = True`, exactly like the J/K branch, and the
> single execution shift is the runner's `B.shift(1)` (mirrored in
> `run_daily_direct`). Standalone and runner now agree exactly on
> `andreu_mom` (verified: max abs diff 0.0). The docstring's recorded
> `andreu_mom` figures are now 9.80%/0.52/−48.02% (2000-01-31 →
> 2026-10-29). The pre-fix figures were 9.63%/0.51/−48.43%; the
> pre-fix runner path earned new weights one trading day late per
> month and printed lower.

## 10. Worked example

`andreu_jk12_3`, signal month-end t = 2020-01-31. 12-month returns:
best = XLU (+28%), worst = XLE (−12%). `t_sig` = 2020-01-31 (Friday).
Cohort recorded 2020-01-31 → 2020-04-29 (trading day before the last
trading day ≤ 2020-04-30): +1/3 XLU, −1/3 XLE. With the Jan, Feb, Mar
cohorts live, the book holds e.g. +1/3 each in three winners and −1/3
each in three losers. After the runner's shift, the January cohort's
first P&L accrues 2020-02-03.

## 11. Reference results (for validation, not for fitting)

Docstring validation (re-run 2026-11-14, data to 2026-10-29; monthly
signals; 2bps; timing fixed to Convention A 2026-10-14, top-N branch
2026-11-14 — the standalone and runner paths now agree exactly):

| Mode | Window | Result |
|---|---|---|
| `andreu_jk12_3` | paper window →2009-12 | avg **+0.44%/mo** — inside the paper's 0.27–0.67%/mo range |
| `andreu_jk12_3` | full 1999-12 → 2026-10 | **−0.56% CAGR / −0.02 Sharpe / −72.60% MaxDD** |
| `andreu_jk6_3` | paper window →2009-12 | avg **+0.48%/mo** — inside the paper's range |
| `andreu_jk6_3` | full 1999-06 → 2026-10 | **−0.73% / −0.03 / −70.16%** |
| `andreu_mom` | full 2000-01-31 → 2026-10-29 | **9.80% / 0.52 / −48.02%** |

(The "~5%/yr excess" was never claimed for a long-only strategy.)

Runner validation (trial 2026-11-14, 9 modes, 0 omitted; gross,
calendar-year CAGR): `andreu_jk12_3` 2019-06-28 → 2026-11-13:
5.25% / 0.18 / −54.98%; `andreu_jk6_3` 2018-12-31 → 2026-11-13:
1.25% / 0.05 / −56.08%; `andreu_mom` 2019-07-31 → 2026-11-13:
16.25% / 0.83 / −31.50%. Runner windows start 2019 because the
declared 11-ETF universe (XLC valid from 2018-06-19) must be
complete before formation starts, and the J/K overlapping cohorts
build up from there — runner J/K figures are not the standalone
full-window figures. `andreu_mom` standalone and runner equities
agree exactly on the runner window (max diff 0.0).

## 12. Known deviations from the paper

1. Entry at next trading day (paper presumably month-end close; we use
   close-only data) — Convention A.
2. 2bps/trade costs (paper reports gross; notes 0.65% break-even).
3. Country leg not implemented (no country-ETF panel in shared data).
4. `andreu_mom` is not the paper at all (long-only top-3 12-1,
   practitioner variant).

## 13. Pseudocode

```
INPUT: daily closes P for the 9 (or 11) XL* ETFs
pxm = month-end closes (calendar labels)
mom(t) = pxm(t-skip)/pxm(t-skip-J) - 1   # NaN unless J+skip valid closes
# --- J/K long-short ---
B_d = 0 (daily)
for each signal month-end t with all mom non-NaN:
    w, l = argmax(mom(t)), argmin(mom(t))
    t_sig = last trading day <= t
    end   = last trading day <= t + K calendar month-ends
    last  = trading day before end
    B_d[t_sig:last, w] += 1/K
    B_d[t_sig:last, l] -= 1/K
# Convention A: runner shifts once; first P&L over the next trading day
# --- andreu_mom ---
for each month-end t with >=3 valid mom12_1:
    picks = top 3 by mom; Bm[t, picks] = 1/3
B_d = ffill(Bm to daily) at decision dates  # decision weights; runner /
    run_daily_direct applies the single execution shift (fixed 2026-11-14;
    previously pre-shifted here, which double-lagged execution)
```

## 14. Notes / honest ambiguity flags

1. **`andreu_mom` double-shift — FIXED 2026-11-14** (see §9): the mom
   branch records decision weights like J/K; verified standalone ==
   runner (max diff 0.0). No longer a risk.
2. Paper-window robustness red flag (docstring): small J/K/skip
   changes move the paper-window avg/mo from 0.26% to 0.75% — inside
   AND outside the paper's 0.27–0.67% range. Fragile, not robust.
3. Post-2009 the long-short edge decays to ~zero (full-window CAGR
   −0.7% to −0.4%) — momentum crowding / arbitrage away.
4. The registry `tickers` role `{"cash": "BIL"}` is unused by the
   signal logic (no cash leg in either construction) — kept for
   registry consistency.
