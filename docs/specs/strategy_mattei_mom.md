# Implementation Spec — Mattei Momentum Rebalancing (Mattei 2018)

**File:** `strategy_mattei_mom.py` (class `MatteiMomentumAlgo`)
**Source:** Michael D. Mattei (2018), "Enhanced Portfolio Performance
Using a Momentum Approach to Annual Rebalancing," *International Journal
of Financial Studies*, 6, 15 (https://doi.org/10.3390/ijfs6010015).
**Replication status:** LABELED RECONSTRUCTION — ETF proxies stand in
for the paper's index definitions (the paper uses index total returns
1992–2016); direction of the paper's claims, not levels, is the testable
target.
**Spec scope:** the `MatteiMomentumAlgo` class and its 4 registry modes.

## 1. Modes

| Mode | Selection at each year-end (by prior-calendar-year total return) |
|---|---|
| `mattei_top4` | Equal-weight ranks 1–4 (the paper's original "100% Momentum") |
| `mattei_top6` | Equal-weight ranks 1–6 (the paper's diversification improvement) |
| `mattei_middle6` | Equal-weight ranks 2–7 |
| `mattei_bottom6` | Equal-weight ranks 3–8 (contrarian tilt) |

Each mode's registry entry carries `params: {"mode": <mode>}` plus a
`tickers` dict and a `description`. Any unrecognized mode string falls
back to the top-6 rule in `_compute_monthly_weights` (defensive default;
the registry only exposes the four modes above).

## 2. Universe (exact tickers and roles)

Per-mode `tickers` dict (role → ticker), identical for all 4 modes:

| Role | Ticker | Paper index proxied |
|---|---|---|
| `commodities` | DBC | DJ-UBS Commodity Index |
| `usbonds` | AGG | Bloomberg Barclays US Aggregate |
| `globalbonds` | BNDX | JPMorgan Global Govt Bond (unhedged) |
| `intl_stocks` | VEA | MSCI EAFE |
| `lc_growth` | IWF | Russell 1000 Growth |
| `lc_value` | IWD | Russell 1000 Value |
| `reits` | VNQ | FTSE NAREIT All REITs |
| `sm_mid` | IJR | Russell 2500 (→ IJR small-cap core) |
| `cash` | BIL | — |

**Reviewer flag:** the `cash: BIL` role is declared in every mode's
`tickers` dict (and passed to `Algo.__init__`), but **BIL is never
allocated**: `_compute_monthly_weights` builds `B` over
`self.investable` (the 8 class tickers) only, and no code path assigns
weight to `cash`. BIL's only live effect is through
`strip_until_all_tickers_valid` / the default panel trim — its
2007-05-30 inception constrains the track-record start. Either the role
should be removed from the dict or a cash leg should exist; as coded it
is dead configuration with a real start-date side effect.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`) for
  the 9 declared tickers.
- **Signal calendar:** month-end closes = the **last trading day of each
  calendar month** (`_month_end_closes`: `groupby(to_period("M")).tail(1)`
  on rows with any valid data — AGENT_PROCEDURES §2.2 convention).
- **Ranking input:** calendar-year total return per class =
  `prod(1 + monthly_pct_changes in year) − 1`, computed from the
  month-end closes. The January monthly change uses December of the
  prior year, so a year-end rank needs the prior December close (PIT:
  all inputs are realized closes through the ranking year-end).
- **Execution note in the file:** "Signals use calendar-year total
  returns; execution at next trading day's open" — the engine path is
  Convention A (`B.shift(1)` by the runner); there is no separate
  open-price execution in the code.

## 4. Signal computation (per year-end)

For each calendar year `yr` with a following year present in the panel:

1. `yearly[yr, asset]` = product of `(1 + monthly return)` over the
   year's month-ends minus 1. **Partial-year subtlety:** pandas
   `.prod()` skips NaN, so the FIRST year in the panel is ranked on a
   partial year (in the reference data, 2007 from the first valid
   month-end after BIL's 2007-05-30 inception through December). This is
   observed code behavior, not a documented design choice — flagged for
   the reviewer.
2. `ranks = yearly.rank(axis=1, ascending=False, method="first")` —
   ranks 1–8, ties broken by column order (`method="first"` is
   deterministic given the fixed `MATTEI_UNIVERSE` dict order).
3. Picks per mode: top4 → ranks ≤ 4; top6 → ranks ≤ 6; middle6 → ranks
   2–7; bottom6 → ranks ≥ 3.
4. `w = 1.0 / len(picks)`; every month-end of year `yr+1` gets the same
   weights for the picked classes (annual buy-and-hold expressed as
   identical monthly rows).

## 5. Portfolio construction

- Each holding year is fully invested across the picked classes at
  equal weight (`1/len(picks)`; always 4 or 6 names, so 25% or ≈16.67%
  each). Weights sum to 1.0 by construction; no cash, no leverage.
- The monthly weight frame `B` holds NaN for month-ends before the
  first signal year; `run_daily_direct` starts the daily panel at the
  first month-end with non-zero weights and forward-fills.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Year-end ranking ties | `rank(method="first")` — deterministic, broken by `MATTEI_UNIVERSE` dict order |
| First (partial) year | Ranked on available months (NaN-skipping prod); selection still applies to the next year |
| Last calendar year in panel | Never ranked (no following year to apply to) |
| Unknown mode string | Falls back to top-6 rule (unreachable via the registry) |

## 7. Warmup, validity, start of track record, and panel contract

- No explicit `min_history_months` (Algo default 0); the binding
  constraints are (a) the panel trim and (b) needing one full ranking
  year plus a following holding year.
- In the reference data the track record starts with the first holding
  year after the partial ranking year 2007 (BIL inception 2007-05-30).
- **Panel contract:** the strategy does **not** override
  `Algo.prepare_panel` → the **default** applies: runner trims to the
  common valid period (`dropna(how="any")` over the 9 declared columns).
  `run(S)` additionally calls `strip_until_all_tickers_valid(S)`
  (keyed off `S.columns`) — redundant under the runner, load-bearing
  standalone.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** annual. One ranking per year-end; the selected
  classes are held for the entire next calendar year (expressed as
  identical monthly weight rows; no intra-year trading).
- **Signal → execution (Convention A):** `B[t]` = weights decided at
  month-end close t; the runner applies the single execution shift
  `B.shift(1)` — no internal shift in the strategy (added explicitly
  Oct 15, 2026 when the class gained `run_daily_direct`; before that
  the class only had `_compute_monthly_weights` and base `Algo.run`
  fell through to `step()` — see the code comment).

## 9. Costs

- No transaction-cost term in the code. Reported figures are **gross of
  costs** (annual rebalance; turnover is low but unmodeled). Note the
  paper explicitly models transaction costs and taxes and still finds
  the momentum approaches win.

## 10. Reference results (for validation, not for fitting)

**No strategy-level measured figures exist in the code or its outputs.**
The file quotes only the paper's numbers (1992–2011, no costs):

- Paper Table 1: 100% Momentum (top 4) mean ROI 9.36%, std 11.90%,
  Sharpe 0.06 vs buy-and-hold 8.60% / 13.38% / 0.00.
- Paper Table 2: Top 6 and Middle 6 beat all approaches on ending value
  with better Sharpe than 100% Momentum.

Testable claims for validation: momentum > contrarian
(`mattei_top4`/`mattei_top6` > `mattei_bottom6`), and top6 ≥ top4
risk-adjusted. **Do not quote the paper's index-based levels as this
implementation's results** — the ETF-proxy replication will differ in
level. A measured run on current code is owed before any figures are
published.

## 11. Known deviations from the paper

- **ETF proxies** for the paper's 8 index definitions (table in §2);
  signals use calendar-year total returns of the ETFs.
- **Partial first ranking year** (§4): the paper's window starts 1992
  with full history; our panel's first year is partial (BIL inception).
- **Execution:** paper is silent on intra-month execution; we use the
  library Convention A (next-trading-day application).
- **Dead `cash` role** (§2): declared but never allocated — not a paper
  deviation, a code-spec inconsistency to resolve.

## 12. Pseudocode

```
INPUT: daily closes for the 9 declared tickers (default-trimmed panel)
px_m = last trading day of each calendar month
rets_m = px_m.pct_change()
yearly[yr, a] = prod(1 + rets_m[a] over month-ends in yr) - 1   # NaN skipped: first year partial
for each year yr except the last in the panel:
    ranks = yearly[yr] ranked descending, ties by column order (method="first")
    picks = {top4: ranks 1-4, top6: ranks 1-6, middle6: ranks 2-7, bottom6: ranks 3-8}[mode]
    w = 1 / len(picks)
    for each month-end in year yr+1: B[month-end, picks] = w
start = first month-end with non-zero weights
B_d = B forward-filled on trading days >= start
# runner applies B.shift(1): weights effective from next trading day
portfolio daily return: r(d) = sum_i B_d[i](d-1) * (P_i(d)/P_i(d-1) - 1)
```

**Maintenance note for AI agents:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching docstring sections in
`strategy_mattei_mom.py`; stale docs are worse than no docs — mark "needs
review" over wrong. If the ETF mapping changes, update SOURCE deviations
and re-validate direction vs the paper's Tables 1–2.
