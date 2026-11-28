# Implementation Spec — Dual Momentum (Antonacci GEM)

**File:** `strategy_dm3.py` (class `DualMomentum`)
**Source:** Gary Antonacci (2014), "Dual Momentum Investing" (book).
**Replication status:** verified replication.
**Spec scope:** the `DualMomentum` class and its 5 registry modes
(`dm_paper`, `dm_gt`, `dm_gt60`, `dm_gtpp`, `dm_gtdual`). **Read §7 first:**
four of the five modes declare parameters the engine ignores — all five
modes are behaviorally identical in the current code.

## 1. Modes

| Mode | Declared params | Engine behavior |
|---|---|---|
| `dm_paper` | `lookback_months: 12` | 12m GEM (§4) |
| `dm_gt` | `lookback_months: 12` | 12m GEM — identical to `dm_paper` |
| `dm_gt60` | `lookback_months: 12`, `equity_weight: 0.6`, `bond_weight: 0.4` | 12m GEM — the 60/40 params are **ignored** |
| `dm_gtpp` | `lookback_months: 12`, `weights: {equity: 0.25, bond: 0.25, gold: 0.25, cash: 0.25}` | 12m GEM — the PP params are **ignored** |
| `dm_gtdual` | `lookback_months: 12`, `dual_momentum: True` | 12m GEM — the flag is **ignored** |

The mode-row rule requires each mode listed separately — but a builder must
know: `compute_monthly_weights` reads only `us`/`intl`/`safe` tickers and
`lookback_months` from the config. `equity_weight`, `bond_weight`,
`weights`, and `dual_momentum` are accepted by `from_registry` (via
`**cfg`/`**kwargs`) and then never read. The Oct-17 runner output confirms:
all five modes are byte-identical (11.27%/0.70/−33.72%, same window).
See §7 for the code follow-up.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Description |
|---|---|---|
| `us` | `SPY` | US equity leg (relative-momentum candidate) |
| `intl` | `VGTSX` | International equity leg (relative-momentum candidate; Vanguard Total International mutual fund) |
| `safe` | `VUSTX` | Safe haven (absolute-momentum fallback; Vanguard Long-Term Treasury — substituted for the paper's aggregate bonds) |

Full traded universe = `SPY, VGTSX, VUSTX`. `^GSPC` appears in
`DATA_SOURCES` but is unused by the engine (benchmark in `main()` only).
Missing-ticker check raises `ValueError` listing the missing names.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`).
- **Monthly closes:** `month_end(prices, "last")` — calendar-month resample,
  last observation, re-labeled with the actual last trading day; then
  `.ffill()`.
- **Momentum:** `mom = prices_m.pct_change(lookback_months)` — the
  N-month total return to each month-end.
- **Signal dates:** month-ends from index `lookback_months` onward
  (`prices_m.index[12:]`) — the first 12 month-ends are skipped.
- `run()` strips via `strip_until_all_tickers_valid` before
  `run_daily_direct`.

## 4. Signal computation (per signal date T)

Let `us = mom(T, SPY)`, `intl = mom(T, VGTSX)` — the 12-month total returns
to month-end T.

- If `us > intl` **and** `us > 0` → **100% SPY**.
- Elif `intl > us` **and** `intl > 0` → **100% VGTSX**.
- Else → **100% VUSTX** (absolute-momentum fallback: the relative winner's
  momentum is not positive, or the two are tied).

Relative momentum picks the stronger market; absolute momentum (winner > 0)
keeps the strategy invested vs the safe haven. NaN momentum values fail
both strict comparisons and fall through to VUSTX.

## 5. Portfolio construction (per signal date T)

- Exactly one 100% position each live month (SPY, VGTSX, or VUSTX). No
  blending, no partial weights, no cash leg.
- **Fixed-shares daily engine** (shared pattern with DGA, §9): monthly
  targets are converted to share counts on rebalance days; between
  rebalances shares are held constant and daily weights drift.
- **Zero-weight signal months hold the existing position** — a fixed-shares
  engine has no cash leg, so a zero target never liquidates (liquidating to
  zero shares would permanently zero wealth; this was bug (a) fixed
  2026-10-12).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Relative tie (`us == intl`) | Falls through to VUSTX (both strict `>` fail) — ties go safe |
| Absolute tie (`winner == 0`) | Strict `> 0` fails → VUSTX |
| NaN momentum | Fails strict comparisons → VUSTX |
| Zero-weight month | Hold existing position (no liquidation) |
| First allocation | Wealth starts at `initial_wealth`; pre-first-rebalance days are 0.0 (wealth untouched) |

## 7. Dead registry parameters (code follow-up — builder-critical)

`DM_MODE_REGISTRY` declares `equity_weight`/`bond_weight` (`dm_gt60`),
`weights` (`dm_gtpp`), and `dual_momentum` (`dm_gtdual`). **None of these
is read anywhere in `DualMomentum`** — `__init__` accepts them only via
`**kwargs` and discards them; `compute_monthly_weights` implements pure
single-lookback GEM for every mode. Consequences:

- All five modes produce identical track records (verified: the Oct-17
  runner CSV shows byte-identical CAGR/Sharpe/MaxDD for all five).
- A builder implementing "the spec" for `dm_gt60` as a 60/40 blend would
  NOT reproduce the code. Replicate the code: all modes = §4 GEM.
- **Code follow-up pending:** either implement the declared gt* variants
  or remove the dead params from the registry. Do not modify the code as
  part of this spec (per task rules); the spec documents current behavior.

## 8. Warmup, validity, and start of track record

- **Warmup:** 12 monthly observations (`prices_m.index[12:]`; the 12m
  momentum needs 13 month-ends including T — the loop starts at the 13th).
- Track record starts at the first non-zero rebalance: **1997-04-30** in
  the reference data (VGTSX inception ~1996-04/05 + 12m).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The runner's pre-trim binds on VGTSX's inception, which is also
  the binding date of the strategy's own strip and of the 12-month
  momentum warmup: at the first live signal (Apr 1997) the window needs
  closes back to Apr 1996 — all present post-trim. No warmup history is
  destroyed (bucket (a)).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Each calendar month-end label in `B_m`
  is mapped to the **actual last trading day** of that month
  (`td_of_month`); every such day with a target row is a rebalance event.
  (A 2026-10-12 fix: comparing trading days to calendar month-end labels
  silently skipped ~30% of rebalances when month-end fell on a weekend,
  and the old engine zeroed wealth before the first rebalance.)
- **Execution engine — fixed shares:** on each rebalance day with a
  non-zero target, `shares = (target × current_value) / price`; between
  rebalances shares are constant and the reported daily B_d drifts
  (`shares×price/value`). The engine's own return series applies
  `B_d.shift(1)` (one-day lag). The returned `AlgoResult` carries drifted
  B_d and X_d from the first rebalance date.
- **No lookahead:** signals use closes through the rebalance day; positions
  earn returns from the next trading day.

## 10. Worked example

Suppose at month-end T: SPY 12m return +16%, VGTSX 12m return +9%.
`us (16%) > intl (9%)` and `us > 0` → **100% SPY** next month. If instead
SPY were −4% and VGTSX −1%: `intl > us` but `intl > 0` fails → **100%
VUSTX**. If SPY +5.0% and VGTSX +5.0% exactly: tie → **100% VUSTX**.
(Mode `dm_gt60` with its declared 60/40 params would, per the registry
labels, suggest a blend — but the engine ignores those params and emits
the same 100% single-asset row; see §7.)

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — Oct 17, 2026 full-library run
(runner path, window 1997-04-30 → 2026-10-16). All five modes identical:

- `dm_paper` / `dm_gt` / `dm_gt60` / `dm_gtpp` / `dm_gtdual`:
  **11.27% CAGR / 0.70 Sharpe / −33.72% MaxDD**

Docstring validation (standalone, Convention A, 2008-06-02→2026-10-09):
8.72%/0.52/−33.72% for `dm_paper` (shorter window; the pre-2026-10-12
figure 8.84% was measured on the buggy rebalance engine and is
superseded). The identical five rows in the CSV are the dead-params
evidence — not five independent validations.

## 12. Known deviations from the paper / write-up

1. **VUSTX for aggregate bonds:** the paper's safe asset is aggregate
   bonds; we substitute Vanguard Long-Term Treasury (VUSTX) — documented.
2. **Dead gt* params** (§7): the registry advertises variants the engine
   does not implement — code follow-up pending.
3. **Execution:** fixed-shares daily engine with T+1 effect (library
   convention).
4. No paper figure on file for direct comparison (validation is vs SPY
   buy-and-hold and SPY-200D on the same window).

## 13. Pseudocode

```
INPUT: daily adjusted closes P for SPY, VGTSX, VUSTX
MTH = month_end(P, "last")  (last-trading-day labels), ffill
mom = MTH.pct_change(12)
B_m = 0 grid over MTH × {SPY, VGTSX, VUSTX}
for each month-end T in MTH[12:] (chronological):
    us, intl = mom(T, SPY), mom(T, VGTSX)
    if us > intl and us > 0:      B_m[T][SPY]   = 1.0
    elif intl > us and intl > 0:  B_m[T][VGTSX] = 1.0
    else:                         B_m[T][VUSTX] = 1.0     # ties/NaN/non-positive → safe
# Execution — fixed shares (NOTE §7: identical for all 5 modes):
for each calendar month-end label with a target row: rebal[ last trading day of that month ] = row
shares = 0; on each rebal day with non-zero target: shares = (target × value)/price
    (zero-weight signal: hold existing shares — never liquidate)
daily B_d = shares×price/value (drifted); position effective next trading day (B_d.shift(1))
portfolio daily return: r(d) = Σ_i B_d[i](d-1) × (P_i(d)/P_i(d-1) − 1)
```
