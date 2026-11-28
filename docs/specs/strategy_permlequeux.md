# Implementation Spec — Permanent Portfolio (Lequeux)

**File:** `strategy_permlequeux.py` (class `PermanentPortfolioLequeux`)
**Source:** Nicolas Lequeux, "Permanent Portfolio (Lequeux)", via
BestFolio (published Sep 2, 2026):
https://bestfolio.app/strategies/permanent-portfolio-lequeux. Builds on
Gary Antonacci's "Global Equities Momentum" (2012) dual-momentum
absolute filter.
**Replication status:** labeled reconstruction. The 60% permanent core
and 40% sleeve split are per the card; the cash trigger is an
ASSUMPTION (the card does not spell it out).
**Spec scope:** the single registry mode `lequeux_standard`.

## 1. Modes

| Mode | Rule |
|---|---|
| `lequeux_standard` | 20% VT + 20% TLT + 20% GLD permanent; 40% sleeve rotates monthly among SPY / VEU / BIL on 12-month rate of change, Antonacci-style |

Per-mode parameter table (from `PERMLEQUEUX_MODE_REGISTRY`):

| Mode | `tickers` | `permanent` | `sleeve_assets` | `sleeve_weight` | `lookback_months` |
|---|---|---|---|---|---|
| `lequeux_standard` | `{perm_equity: VT, perm_bond: TLT, perm_gold: GLD, sleeve_cash: BIL}` | `{perm_equity: 0.20, perm_bond: 0.20, perm_gold: 0.20}` | `[SPY, VEU]` | 0.40 | 12 |

Total equity exposure ranges from 20% (sleeve in BIL) to 60% (sleeve in
SPY/VEU).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| `perm_equity` | VT | global equities, permanent 20% |
| `perm_bond` | TLT | long-term Treasuries, permanent 20% |
| `perm_gold` | GLD | gold, permanent 20% |
| `sleeve_cash` | BIL | cash; the sleeve's defensive destination |
| (sleeve asset) | SPY | US equities — sleeve candidate |
| (sleeve asset) | VEU | international equities — sleeve candidate |

`investable = sorted({VT, TLT, GLD, SPY, VEU, BIL})`. Roles are resolved
to tickers in `__init__` (`self.permanent = {tickers[role]: w, ...}`);
logic never uses ticker literals.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the six tickers (Yahoo).
- **Signal calendar:** month-end closes (last observed trading day of
  each calendar month).

## 4. Signal computation (per month-end T)

1. `roc12(T) = P(T).pct_change(12)` on month-end closes for
   SPY, VEU, BIL (index-preserving).
2. Permanent legs: VT/TLT/GLD fixed at 0.20 each, every month.
3. Sleeve: drop NaN ROCs. If the sleeve assets' ROCs are not all valid
   → **warmup: sleeve parked in BIL** (0.40).
4. Otherwise: `best` = higher 12m ROC of SPY vs VEU (descending sort,
   first index). **Antonacci absolute filter:** hold `best` at 0.40 iff
   `roc12[best] > roc12[BIL]` (strict); else the sleeve sits in BIL at
   0.40. This is the ASSUMED cash trigger — the card does not specify
   it; the convention used is "best 12m equity return must beat BIL's
   own 12m return", not a hard 0% hurdle.
5. Every monthly row sums to exactly 1.0 (hard `RuntimeError` at
   atol 1e-10 otherwise).

## 5. Portfolio construction

- Monthly weights ffill'd to daily: `B_d = monthly_weights.reindex(
  combined).ffill().reindex(px.index)` — **no internal shift**;
  Convention A: `B_d[t]` holds decision-date weights and the runner
  applies the single execution lag (comment cites the 2026-10-15
  Convention-A change, #173).
- Daily active rows must sum to 1.0 (atol 1e-10, hard error).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| SPY vs VEU ranking | Descending 12m ROC; first index wins (pandas sort order on ties) |
| Absolute filter | Strict `>`: must beat BIL's 12m ROC; equality → BIL |
| Warmup | Sleeve parked in BIL until all sleeve ROCs valid |

## 7. Not applicable

No separate recession gate; the BIL absolute filter is the defense.

## 8. Warmup, validity, and start of track record

- Class-level warmup: `min_history_months = lookback_months + 1 = 13`.
- `compute_valid_start_date`: every investable asset needs
  `need = 13` monthly observations; start = max over assets of the
  13th observation. Raises `ValueError` below that.
- Real ETF data: VT starts Jun 2008, so the window begins there.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end closes.
- **Signal → execution:** month-end T's signal is decision-aligned in
  B and becomes effective on the next trading day (runner `B.shift(1)`).
  Between signals, weights are held constant (ffill).

## 10. Worked example

At month-end T: 12m ROCs are SPY +14.2%, VEU +9.8%, BIL +4.1%.
Permanent: VT/TLT/GLD 0.20 each. Sleeve: best = SPY (+14.2% >
+4.1%) → SPY 0.40. Portfolio: 20/20/20/40 VT/TLT/GLD/SPY. If instead
SPY were +2.0% and VEU −3.0% (both below BIL's +4.1%) → sleeve 0.40 in
BIL; total equity 20%.

## 11. Reference results (for validation, not for fitting)

From the file docstring (2026-10-10 validation):

- **Ours:** **8.58% CAGR / 0.8143 Sharpe / −19.59% MaxDD**,
  2009-06-30 → 2026-10-08.

The card publishes no strategy-level backtest figures to match (only
the 40%-sleeve description: "Antonacci-style, winner must beat BIL 12m
return").

## 12. Known deviations from the source

1. **Cash trigger assumed** (see §4.4): sleeve → BIL when the best 12m
   equity return fails to beat BIL's own 12m return (Antonacci
   convention), not a hard 0% hurdle. The card does not spell out the
   trigger.

## 13. Pseudocode

```
INPUT: daily adjusted closes for VT, TLT, GLD, SPY, VEU, BIL
Pm = month-end closes
roc12 = Pm[[SPY,VEU,BIL]].pct_change(12)
for each month-end T in Pm:
    w = {VT:0.20, TLT:0.20, GLD:0.20, SPY:0, VEU:0, BIL:0}
    srow = roc12.loc[T].dropna()
    if sleeve ROCs not all valid: w[BIL] = 0.40          # warmup
    else:
        best = argmax(roc12[SPY], roc12[VEU])
        w[best if roc12[best] > roc12[BIL] else BIL] = 0.40
    assert sum(w) == 1.0
    emit w for T
B_d = monthly weights ffill'd to daily (decision-aligned)
runner: rets = (B.shift(1) * (X-1)).sum(axis=1)   # T+1 execution
```

## 14. Panel contract

The strategy does **not** override `Algo.prepare_panel` — the runner's
default (trim to the common valid period, `dropna(how="any")`) applies,
and the 12m ROCs are computed on the trimmed panel (warmup restarts at
the trim date).

## 15. Notes for builders

- `DATA_SOURCES`: yahoo `[BIL, GLD, SPY, TLT, VEU, VT]`; no parquet/csv.
- `PRICE_TYPE = "absolute"`.
- `from_registry` accepts `permanent` as role→weight and resolves roles
  to tickers; sleeve assets are passed as raw tickers.
