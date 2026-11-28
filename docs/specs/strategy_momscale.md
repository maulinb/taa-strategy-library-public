# Implementation Spec — Momentum-Score Scaling (13612 component-scaling experiment)

**File:** `strategy_momscale.py` (class `MomentumScaling`)
**Source:** Original research (Oct 10, 2026) — follow-up to
`strategy_adapmom.py`; no paper.
**Replication status:** n/a (original research). The `scale_equal` mode is
byte-identical to `adapmom_13612_fixed` (AdaptiveMomentum) by design — an
internal consistency check.
**Spec scope:** the 7 registry modes on `MomentumScaling`.

## 1. Modes

| Mode | Scaling of the 13612 legs | Warmup (months) |
|---|---|---|
| `scale_equal` | (r1+r3+r6+r12)/4 — baseline | 14 |
| `scale_recent` | recency-tilted [0.4, 0.3, 0.2, 0.1] | 14 |
| `scale_distant` | distant-tilted [0.1, 0.2, 0.3, 0.4] | 14 |
| `scale_hurdle` | equal-weight score, require score > 5% to go long | 14 |
| `scale_voladj` | each leg ÷ its own trailing-12m realized vol, then equal-weighted | 26 |
| `scale_perf_adaptive` | weights ∝ each leg's trailing-12m Sharpe (floored at 0, normalized) | 26 |
| `scale_zscore` | each leg z-scored vs trailing-36m history, then equal-weighted | 50 |

All modes share one registry `tickers` dict (module `_TICKERS`):
`{equity: SPY, cash: BIL}`. Algo logic reads `self.config["tickers"]`, never
literals.

## 2. The 13612 legs (all modes)

- Month-end closes: last trading day of each calendar month
  (`groupby(period("M")).tail(1)`).
- Legs: `r1 = pct_change(1)`, `r3 = pct_change(3)`, `r6 = pct_change(6)`,
  `r12 = pct_change(12)` of monthly SPY closes — **Keller 13612 convention:
  no month skip** (matches haa3/adapmom).
- `legs_valid` = all four legs non-NaN (no weights before r12 exists → 14th
  month of data for the simple modes).

## 3. Scaling formulas (per month-end, trailing-only, no lookahead)

- **scale_equal:** `score = legs.mean(axis=1)`.
- **scale_recent / scale_distant:** `score = (legs × [w]).sum(axis=1)` with
  weights [0.4,0.3,0.2,0.1] / [0.1,0.2,0.3,0.4].
- **scale_voladj:** `vols = legs.rolling(12, min_periods=12).std()`
  (std of the leg's **monthly** series); `scaled = legs / vols`
  (zero-vol → NaN); `score = scaled.mean(axis=1)`.
- **scale_zscore:** `μ, σ = legs.rolling(36, min_periods=36).mean()/.std()`;
  `z = (legs − μ)/σ` (zero-σ → NaN); `score = z.mean(axis=1)`.
- **scale_perf_adaptive:** `sharpe = legs.rolling(12, min_periods=12).mean() /
  .std()`; `wpos = sharpe.clip(lower=0)`; `w = wpos / wpos.sum(axis=1)`; if a
  row's Sharpe sum is 0 → equal weights (0.25 each); `score = (legs × w).sum`.
- All rolling windows are trailing with `min_periods =` full window — no
  partial-window estimates; pre-history rows emit zero weights (no flat
  warmup).

## 4. Signal → position (per month-end T)

- Base rule: `long = (score > 0)`; 100% SPY if true, else 100% BIL (binary).
- **scale_hurdle:** `long = (score > 0.05)` — the 5% hurdle applies to the
  raw equal-weight score in return units ([S4]).
- **Quarterly signal clock [S2]** (inherited from adapmom's 13612 modes): the
  monthly long/short boolean is evaluated every month but kept only at
  quarter-ends (Mar/Jun/Sep/Dec month-ends); `quarterly = sig.where(is_qend).ffill()`
  carries the last quarter-end decision forward between quarters. The signal is
  also gated on `score_m.notna() & legs_valid`.
- Rebalance frequency is therefore **quarterly** (weights change only at
  quarter-ends), with the composite re-evaluated monthly.

## 5. Position sizing and rebalancing

- Binary SPY/BIL: `{SPY: sig, BIL: 1−sig}`, sig ∈ {0,1}.
- Rows sum to 1.0 by construction; a 1e-10 sum check raises `RuntimeError` if
  violated (monthly and daily).
- Execution: monthly weights forward-filled to daily; the runner's `B.shift(1)`
  convention applies (docstring NO-LOOKAHEAD section). Note the class's own
  `run_daily_direct` does NOT shift — execution lag is the runner's.
- `compute_valid_start_date` = max over assets of the `need`-th valid month
  (`need` = per-mode warmup in `MODE_WARMUP`); the daily track record starts
  there.

## 6. Costs

No explicit transaction-cost model. Trades per year are low (quarterly clock)
— measured in `main()`'s Panel A/B summaries (trades/yr printed per mode).

## 7. Panel contract

Does NOT override `Algo.prepare_panel` → **default contract applies**: the
runner trims to the common valid period (`dropna(how="any")`) over SPY+BIL
before the strategy runs. `run()` also applies `strip_until_all_tickers_valid`.
Rolling windows (up to 36m of leg history = 48m of prices) are computed on the
trimmed panel — deep-history modes (`scale_zscore`, 50m warmup) therefore start
~2011-07 on real BIL data (BIL from 2007-05).

## 8. Reference results (for validation, not for fitting)

From the module docstring (standalone `main()` path):

- `scale_equal`: **9.13% CAGR / 0.61 Sharpe / −33.72% MaxDD** (2011-07-01 →
  2026-10-09) and **8.73% / 0.61 / −33.72%** (2008-07-02 → 2026-10-09) —
  the second window excludes the deep-history modes (common window for the
  14m-warmup modes). **Byte-identical to `adapmom_13612_fixed`** (consistency
  check — quote only with this caveat).
- `main()` prints Panel A (common window across all 7 modes, starts ~2011-07)
  and Panel B (long window, 14m-warmup modes + adapmom_vol, from 2008-07,
  includes the GFC) with per-mode CAGR/Sharpe/MaxDD/trades-yr — see a fresh
  run's stdout; the docstring records only the `scale_equal` figures above.
- Crisis-year table (2008, 2020, 2022 calendar returns) also printed by
  `main()` — re-run before quoting.

## 9. Pseudocode

```
INPUT: daily closes px[SPY, BIL]
prices_m = last trading day of each month; spy_m = SPY monthly closes
legs = {r1: pct_change(1), r3: pct_change(3), r6: pct_change(6), r12: pct_change(12)}
score_m = scaling formula per mode (§3), trailing-only, min_periods = full window
base = (score_m > 0).astype(float)            # (score > 0.05 for scale_hurdle)
base = base.where(score_m.notna() & legs_valid)
sig_m = base.where(prices_m.index.month % 3 == 0).ffill()   # quarterly clock [S2]
B_m[SPY] = sig_m; B_m[BIL] = 1 − sig_m   (NaN rows → 0/0, no position)
# daily: forward-fill from compute_valid_start_date; runner B.shift(1) executes
```

## 10. Known deviations / maintenance notes

1. All thresholds are OUR SPEC ([S1] labels): 5% hurdle, 12m vol window, 36m
   z-score window, 12m Sharpe window.
2. The quarterly clock ([S2]) is inherited from adapmom's 13612 modes — a
   design choice, not a paper convention.
3. The DRAWDOWN ANATOMY section discusses `adapmom_vol` episodes (2022
   −18.6%, 2020 +17.2%), not momscale modes — it documents the parent
   experiment's behavior; read it as context, not as this file's observed
   drawdowns.
4. `scale_equal` ≡ `adapmom_13612_fixed` byte-identical: any divergence in a
   future run signals a regression in one of the two files.
