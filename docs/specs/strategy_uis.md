# Implementation Spec — Logical Invest Universal Investment Strategy (UIS)

**File:** `strategy_uis.py` (class `UniversalInvestmentStrategy`)
**Source:** Logical Invest / Frank Grossmann, Seeking Alpha 2015
("Universal Investment Strategy"); replication code published in full
by QuantStrat TradeR, R-bloggers 2015-02
(https://www.r-bloggers.com/2015/02/the-logical-invest-universal-invest-strategy-a-walk-forward-process-on-spy-and-tlt/);
local PDF
`docs/literature/priority/logicalinvest-uis-universal-investment-strategy.pdf`.
**Replication status:** VERIFIED (complete R code published and
reproduced). Ours on the published window (Dec 2002 → Feb 2015):
13.57% ann return / 10.03% vol / Sharpe 1.35 (Rf=0%) / MaxDD −16.83%,
vs published R replication 13.17% / 9.90% / 1.33 / −16.84% — MaxDD
matches to 0.01pp; return/vol/Sharpe within ~0.4pp/0.15pp/0.02 (deltas
from next-day execution and Yahoo data revisions since 2015).
**Spec scope:** the `UniversalInvestmentStrategy` class and its single
registry mode.

## 1. Modes

| Mode | Description |
|---|---|
| `uis` | Walk-forward max modified-Sharpe over 21 SPY/TLT configs |
| `uis_ext` | Same rule, bond leg TLT→VUSTX |

**Batch E2 `_ext` mode (Nov 25, 2026; low-drawdown audit §2):**
`uis_ext` is the `uis` rule with TLT→VUSTX in the bond leg (VUSTX
tracks the Bloomberg U.S. Long Treasury index vs TLT's ICE 20+ Year —
same long-Treasury exposure family, different index, so a labeled
PROXY, not a same-index splice). Seam: VUSTX first valid 1986-05-19;
window starts 1993-05-28 (SPY Jan 1993 + 72d lookback). Measured
overlap cost (total-return legs, 2002-07-30→2026-11-23): VUSTX exceeds
TLT by +0.06pp/yr CAGR, monthly-return corr 0.992, daily corr 0.981.
Runner-verified (FILE_FILTER trial run 2, Nov 25, 2026, EXIT=0, 79
runs, 0 omitted): 1993-05-28→2026-11-23, 9.69%/0.91/MaxDD-d −24.06%
(MaxDD-m −23.61%), monthly leg. Overlap vs `uis`
(2002-11-29→2026-11-23) −0.71pp CAGR — FAIL (bar 0.30pp). Decomposed
by the T3 method (standalone reproduction to 0.0 max|diff|): holdings
differ in 163/288 overlap months — a systematic ONE-STEP config-index
shift (the mode picks one of 19 candidate allocations per month; the
`_ext` picks cfg_{N-1} where the original picks cfg_N), concentrated
in 2023–2024. The fund-level cost is +0.06pp/yr (wrong sign) — the gap
is entirely selection, not the leg. KNOWN DISCREPANCY: the `_ext` mode
trails its original by 0.71pp/yr on the overlap because VUSTX's
slightly different returns shift the UIS config ranking by one notch.

Single-mode strategy. Registry entry: `{"tickers": {"equity": "SPY",
"bond": "TLT"}, "window": 72, "sd_power": 2.5}`. (`MODE_PARAMS =
list(UIS_MODE_REGISTRY)` — a list of mode names, not param dicts;
harmless.)

## 2. Universe (exact tickers and roles)

- `equity` = **SPY**, `bond` = **TLT** (`required_tickers()` returns
  `[SPY, TLT]`; `load_prices` raises `ValueError` if either is missing
  from `taa_prices.csv`).
- No cash leg: SPY weight 0% = 100% TLT is the defensive extreme.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for SPY + TLT from
  `data/taa_prices.csv` (`load_prices`: both columns, `dropna()` —
  trading days only; window therefore starts at TLT inception
  2002-07-30).
- **Config equity curves** (`config_equity`): 21 configs, SPY weight =
  i·0.05 for i = 0..20, TLT = remainder. Each config is internally
  rebalanced monthly: at each month-end the config weights reset to
  (w, 1−w) and drift with prices within the month — mirrors
  PerformanceAnalytics `Return.portfolio(R, weights,
  rebalance_on="months")`. Implementation: per calendar month, segment
  growth from the anchor (last trading day before the segment) is
  chained via a `carry` vector.
- **Signal at each month-end** (last tradable day of the month,
  `groupby(period).tail(1)`): for every config, trailing 72-trading-day
  annualized total return `(E_t / E_{t−72})^(252/72) − 1` and
  annualized stdev (72d rolling **sample** stdev, `ddof=1`, of daily
  config returns × √252); **modified Sharpe = ann_return /
  ann_vol^2.5**. Hold the argmax config for the next month. Ties →
  first argmax (`idxmax`; the R code's `data==max(data)` flags all
  ties — practically impossible with continuous returns).
- **Execution:** `net = (W_d.shift(1) * C).sum(axis=1)` — the
  month-end decision is explicitly shifted one trading day, so the
  held config earns returns from the **next trading day** (no
  lookahead). This is a deliberate, documented deviation from the R
  replication, which applies the month-end row to the month-end day's
  own return — one day per month difference, direction conservative.
  The file computes equity itself from `net` and returns
  `AlgoResult(X, W)` with W unshifted (decision-date aligned) and X
  = the matching config relatives `(1 + C)` over the cfg columns, so
  the library's internal `B.shift(1)` reproduces `net` exactly —
  consistent both ways. (FIX Nov 14, 2026, branch
  `fix/uis-critical-flat-equity`: X used to be the SPY/TLT asset
  relatives, whose 2 columns did not match W's 21 config columns —
  every `(X-1) * B.shift(1)` product was all-NaN and the
  runner-facing equity silently flatlined at 1.0. X must stay in
  config space unless B is re-expressed in asset space; see the
  docstring SOURCE section.)
- **No weights before the 72d window exists:** month-ends without a
  full 72-day window get no winner (`valid =
  ms.notna().any(axis=1)`); the equity curve starts at the first
  nonzero-weight day (flat before that — no zero-filling). First
  signal 2002-11-29 (72 trading days after TLT inception).

## 4. Signal computation (per month-end T)

```
for each config c in {cfg_0 .. cfg_20}   # SPY weight = 0%, 5%, ..., 100%
    E_c = config equity curve (monthly-rebalanced, §3)
    ann_ret_c(T) = (E_c(T) / E_c(T-72))^(252/72) - 1
    ann_vol_c(T) = std_72d(daily config returns through T) * sqrt(252)   # ddof=1
    ms_c(T) = ann_ret_c(T) / ann_vol_c(T)^2.5
winner(T) = argmax_c ms_c(T)    # first on ties; NaN if no config has 72d history
```

Weights for month T+1: 100% in the winning config's SPY/TLT mix
(the config itself is the 0–100% SPY split, so the portfolio is
always fully invested across SPY+TLT).

## 5. Portfolio construction

- `W_m` (month-end weights over the 21 config columns) is
  forward-filled to daily (`W_d`); `W_d.shift(1)` is the executed
  position. The runner-facing return object is `AlgoResult(X = 1 +
  C, B = W_d)`: X carries the config relatives over the same 21 cfg
  columns as B (this alignment is load-bearing — asset relatives in
  X flatline the runner equity; fixed Nov 14, 2026, see §3).
- Between month-ends the winning config's internal monthly
  rebalancing is already baked into the config equity curves; the
  portfolio holds the winning config passively through the month
  (config weights drift within the month, reset at the next
  month-end — the config, not the portfolio, rebalances).
- Monthly rebalance of the portfolio = switching to the new winning
  config at each month-end (fully rebalanced every month whether or
  not the winner changed).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Winner selection | `idxmax` — first config wins ties |
| Insufficient 72d history | No winner emitted (NaN); no position |
| Config grid | Fixed 5% grid, 0–100% SPY — the grid IS the strategy |

## 7. Warmup, validity, and start of track record

- Warmup = 72 trading days of joint SPY/TLT history; first signal
  2002-11-29; equity starts at the first nonzero-weight day
  (`W_d.sum(axis=1) > 1e-12`). If no signal is ever produced, raises
  `RuntimeError("UIS produced no signals")`.
- **Panel contract:** no `prepare_panel` override — the runner's
  default panel contract applies. **Quirk:** `run(S)` ignores S and
  calls `run_daily_direct()` with no panel, which self-loads
  `taa_prices.csv` directly (`_load`, module-cached — a plain
  `pd.read_csv`, not an `ensure_cache` call; the file is a registered
  cache in `data/ensure_cache.py` → `pull_taa_prices.py` and the runner
  builds it up front). The runner's panel never reaches the strategy; only
  `run_daily_direct(prices_daily)` honors a passed panel (used by
  `run_monthly_direct` and tests).
- Class has no `min_history_months` override (base default applies).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — the winning config is re-picked
  at every month-end and held through the next month.
- **Signal → execution:** month-end close decision → held from the
  next trading day (explicit `W_d.shift(1)` in `run_daily_direct`;
  identical under the library's Convention A). One-day-per-month
  conservative deviation from the R replication (§3).

## 9. Worked example

At month-end T = 2008-10-31, for each of the 21 configs compute the
72-trading-day annualized return and vol through T. Suppose
`cfg_4` (20% SPY / 80% TLT) has ann_ret = +6.0%, ann_vol = 5.0% →
ms = 0.06 / 0.05^2.5 ≈ 107.3, the maximum across configs (equity-heavy
configs score poorly: e.g. `cfg_20` ann_ret = −25%, ann_vol = 40% →
ms deeply negative). Winner = `cfg_4`. From the next trading day
through November month-end the portfolio holds 20% SPY / 80% TLT
(within-month drift per the config's own monthly rebalance).

## 10. Reference results (for validation, not for fitting)

- **Validation window** (Dec 2002 → Feb 2015, `VAL_START`/`VAL_END`):
  **13.57% ann return / 10.03% vol / Sharpe 1.35 (Rf=0%) / MaxDD
  −16.83%** vs published R replication 13.17% / 9.90% / 1.33 /
  −16.84% — VERIFIED (run 2026-10-12, `strategy_uis.py __main__`).
- **Full run** (2002-11-29 → 2026-11-10): **10.24% / 11.44% / 0.90 /
  −23.94%** (run 2026-11-14, Nov 10 data; standalone and runner
  paths now agree — before the Nov 14 B/X fix the runner row was flat
  1.0 / 0.00% CAGR).
- Worst drawdown episodes (full run, all [observed]): Dec 2021 →
  Oct 2022 **−23.94%** (rec Jan 2024; joint stock/bond bear — every
  config had a poor 72-day modified Sharpe); Jan 2018 → Dec 2018
  −18.91% (rec Sep 2019); Dec 2008 → Mar 2009 −16.83% (rec May 2009 —
  matches the published replication's worst drawdown).
- Crisis years: 2008 **+21.6%** vs SPY −36.2%; 2011 +24.7% (flight-to-
  safety rotation into TLT).

## 11. Known deviations from the source

1. Next-day execution via a single shift (R applies the month-end row
   to the month-end day's own return) — one day per month,
   conservative direction.
2. Ties broken by first argmax (R flags all ties; practically
   impossible).
3. No transaction costs (replication also has none).
4. Our run covers TLT inception → latest daily close; validation
   window Dec 2002 → Feb 2015 matches the published replication.

## 12. Pseudocode

```
INPUT: daily adjusted closes for SPY, TLT (taa_prices.csv; self-loaded)
build 21 config equity curves, each monthly-rebalanced to (i*5%, 1-i*5%)
C = daily config returns
for each month-end T (last tradable day):
    if fewer than 72 trading days of history: no signal; continue
    for each config c:
        ms_c = ann_total_return_72d(c,T) / ann_vol_72d(c,T)^2.5
    winner(T) = argmax ms            # first on ties
W_d = winner config weights forward-filled to daily
net = (W_d.shift(1) * C).sum(axis=1)  # T+1 execution
X = 1 + C   # config relatives, cfg columns — MUST match W's columns
B = W_d     # decision-date aligned; runner applies the single shift
equity = cumprod(1 + net) from first nonzero-weight day
```

## Promotion

Promotion package prepared Nov 14, 2026 (branch `promote/uis`); PR #271 opened Nov 22, 2026:
quarantined Oct 31, 2026 after the Oct 30 run flatlined (0.00% CAGR)
on the B/X column mismatch; the fix merged via PR #98 (Nov 14, 2026)
and this promotion is the separate step. Runner trial Nov 22, 2026
(`--strategy strategy_uis`, TAA_OFFLINE=1, pandas 3.1.1, Nov 10 data):
1/1 modes, 0 omitted; uis 10.23%/0.89/−23.94% (2002-11-29 → 2026-11-10),
MaxDD identical to standalone; the −0.01pp CAGR / −0.01 Sharpe vs standalone
is the runner's CAGR/vol Sharpe definition, not a divergence. Current
composition cfg_20 (100% SPY) 100%.
