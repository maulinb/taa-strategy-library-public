# Implementation Spec — Adaptive Asset Allocation (AAA)

**File:** `strategy_aaa2.py` (class `AdaptiveAssetAllocation`)
**Source:** Butler, Philbrick, Gordillo & Varadi (2012/2015), "Adaptive
Asset Allocation: A Primer" (SSRN 2328254).
**Replication status:** `primer_ex5` verified (paper Exhibit 5);
`extended` is non-paper original research (labeled in code).
**Spec scope:** both modes in `MODE_REGISTRY` (`extended`,
`primer_ex5`). ⚠️ UNUSUAL ENGINE: `run_daily_direct` is a **fixed-shares
engine** — the returned `B_d` holds *actual drifted* portfolio weights
(shares × price / portfolio value), not constant monthly target weights
(§9).

## 1. Modes

| Mode | Momentum | Selection | Weighting | Regime blend | Safe asset |
|---|---|---|---|---|---|
| `primer_ex5` | 6-month simple return | top 5 | min-variance (sample cov), no shorting, ≤35% per asset | none | none (always fully in the 10-asset universe) |
| `extended` | multi-horizon risk-adjusted: (3m ret + 12m ret)/2 ÷ trailing realized daily vol | top 5, **absolute-momentum gate**: only positive scores earn momentum weight | Ledoit-Wolf-shrunk min-var blended with momentum by vol regime, **conviction-scaled** | trailing 63-day portfolio vol vs 15% annualized threshold: high-vol → 0.3 momentum / 0.7 min-var; low-vol → 0.7 / 0.3 | SHY: receives the sweep when risky budget < 30% floor |
| `primer_ex5_ext` | 6-month simple return (same as `primer_ex5`) | top 5 | min-variance (sample cov), no shorting, ≤35% per asset | none | none (always fully in the 10-asset universe) — HYG→VWEHX labeled proxy |

**Batch E2 `_ext` mode (Nov 25, 2026; low-drawdown audit §2):** `primer_ex5_ext` is the `primer_ex5` rule with HYG→VWEHX (same high-yield corporate asset class, different index: Bloomberg U.S. Corporate High Yield vs Markit iBoxx USD Liquid High Yield — a labeled PROXY, not a same-index splice). Seam: VWEHX first valid 1980-01-02; window starts 2006-08-31 (DBC binds + 6m momentum). Measured overlap cost (total-return legs, 2007-04-11→2026-11-23): VWEHX trails HYG by −0.64pp/yr CAGR, monthly-return corr 0.906, daily corr 0.523. Stress throttle 0.5 inherited from `primer_ex5` (Oct-10 test IMPROVED; see `throttle_additions_E2.csv`). Runner-verified (FILE_FILTER trial run 2, Nov 25, 2026, EXIT=0, 79 runs, 0 omitted): 2006-08-31→2026-11-23, 9.44%/0.99/MaxDD-d −19.42% (MaxDD-m −17.15%), daily leg. Overlap vs `primer_ex5` (2007-10-31→2026-11-23) +0.29pp CAGR — PASS (bar 0.30pp, just inside; opposite sign to the fund-level −0.64pp — min-variance reweighting interaction).

Hyperparameters (constructor defaults): `lookback_short=3`,
`lookback_long=12` (months), `vol_lookback=63` (days),
`vol_threshold=0.15`, `momentum_weight_high_vol=0.3`,
`momentum_weight_low_vol=0.7`, `n_select_mom=5`,
`max_weight_per_asset=0.35`, `min_risky_weight=0.3`.

## 2. Universe (exact tickers and roles)

`DEFAULT_UNIVERSE` (10 ETFs, hardcoded — **not** in the registry's
"tickers" dict; the registry carries only `{"safe_asset": "SHY"}`):

`VFIAX` (US large-cap), `IWM` (US small-cap), `EFA` (developed ex-US),
`VWO` (emerging), `VNQ` (REITs), `DBC` (commodities), `GLD` (gold),
`TLT` (long Treasuries), `HYG` (high-yield), `LQD` (investment-grade).

Role: `safe_asset` = `SHY` (extended mode's defensive leg). DATA_SOURCES
declares yahoo: all 12 tickers. ⚠️ AMBIGUITY FLAG: the registry's
"tickers" dict holds only the safe-asset role; the 10-ETF universe is a
module-level constant. A builder must wire the runner's panel to contain
the full 12-ticker set (§8 contract covers this).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (runner panel).
- **`run(S)` pre-processing:** `S_clean, _ =
  self.strip_until_all_tickers_valid(S)` — drops rows before the first
  date on which **all panel columns** are non-NaN (raises `ValueError`
  if none exists). Then `run_daily_direct(S_clean)`.
- **Monthly grid:** `month_end(prices, "last")` from `trading_calendar`
  (calendar month-end labels), `.ffill()`ed. All momentum/returns are
  computed from these month-end closes; volatilities from **daily**
  returns.
- **Signal → trading-day mapping:** monthly signals carry calendar
  month-end labels, but the rebalance engine re-keys them to the **last
  trading day of each calendar month** derived from the actual price
  index (`td_of_month`; §9). No lookahead: every input to a month-m
  signal uses data on/before month m's last trading day.

## 4. Signal computation (per signal month-end m)

### primer_ex5 (paper Exhibit 5)

Signals start at `monthly.index[6]` (7 month-end closes needed).

1. `mom_6m[i] = C_i(m)/C_i(m−6) − 1` for the 10 universe assets (6-month
   simple return; requires 7 consecutive monthly closes).
2. Drop NaNs; need ≥ 5 scored assets, else no weights that month.
3. `top5` = 5 highest 6m returns.
4. Covariance: daily returns of the top-5 over [m−6mo, m], annualized
   (×252). If the window is all-NaN → no weights that month.
5. Weights = `_min_variance_weights(cov)`: SLSQP minimizing w′Σw s.t.
   Σw=1, 0 ≤ w ≤ 0.35; if the optimizer fails → inverse-volatility
   weights (1/σ, normalized). No shorting.

### extended (non-paper)

Signals start at `monthly.index[12]` (13 month-end closes needed).
Let `R` = monthly closes of the 10 assets over [m−24mo, m],
`D` = daily returns of the 10 assets over the same window.

1. **Risk-adjusted momentum:** `score_i = ((ret3m_i + ret12m_i)/2) /
   vol_i`, where ret3m/ret12m are simple returns from month-end closes
   and `vol_i` = trailing realized daily vol: 252-day rolling std
   (`min_periods=63`) of daily returns at the last day ≤ m, annualized
   (×√252). Drop NaN scores; need ≥ 3, else **100% SHY** that month.
2. **Top-5 + absolute-momentum gate:** `top5` = 5 highest scores.
   `pos` = top-5 members with score > 0. `mom_w[i] = 1/5` for i ∈ pos
   (fixed 1/5 denominator — gated-out assets *shrink* the momentum leg,
   they do not concentrate it).
3. **Min-variance leg:** `LedoitWolf().fit(obs).covariance_ × 252`
   where `obs` = dropna'd daily return observations (n_samples × 10)
   over [m−24mo, m]; then `_min_variance_weights` (same optimizer as
   primer_ex5).
4. **Vol regime:** `recent_vol` = 63-day rolling std of the daily
   *mean-across-assets* return at the last day ≤ m, annualized.
   `momentum_weight = 0.3` if `recent_vol > 0.15`, else `0.7`.
5. **Conviction scaling:** `conviction = |pos| / 5`.
   `blend = momentum_weight × mom_w + (1 − momentum_weight) × mv_w × conviction`.
6. **Safe-asset floor:** `risky_sum = blend.sum()`. If `risky_sum <
   0.3` → SHY gets `1 − risky_sum`, universe gets `blend` (unnormalized).
   Else → universe gets `blend / risky_sum` (normalized to 1.0), SHY 0.
   Monthly weights always sum to 1.0 across the 11 tickers.

## 5. Portfolio construction

- **primer_ex5:** 100% in the 10-asset universe every live month (no
  safe asset, no gate). Target weights = min-var weights on the top-5.
- **extended:** 11 tickers (10 + SHY). Target = blend above; SHY sweeps
  the remainder when conviction is weak.
- ⚠️ The monthly *target* weights are NOT what `B_d` reports. The
  fixed-shares engine (§9) converts targets to share counts at each
  rebalance and `B_d` records the **drifted actual weights**
  (shares × price / portfolio value). A reader of `B_d` sees drifting,
  not constant, weights.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Momentum ranking ties | `nlargest(5)` — pandas keeps first-encountered order among ties (universe order, deterministic within a pandas version) |
| Score exactly 0.0 (extended gate) | strict `> 0` → excluded from `pos` |
| Regime vol exactly 0.15 | strict `>` → low-vol branch (0.7 momentum) |
| Defensive-bond momentum exactly equal (n/a — no bond comparison here) | — |
| Optimizer failure (min-var) | fallback to inverse-volatility weights |
| Zero-weight monthly signal | **hold existing shares** (the engine does NOT liquidate; a fixed-shares engine with zero shares would permanently zero wealth) |
| `risky_sum` exactly 0.3 | floor does not bind (`<` is strict) → universe normalized to 1.0 |

## 7. Gates/filters

- **extended:** absolute-momentum gate (only positive risk-adjusted
  scores earn momentum weight, §4); 63-day vol-regime blend (0.15
  threshold); 30% risky floor with SHY sweep.
- **primer_ex5:** none — always fully invested in the top-5 min-var
  basket (paper-faithful).

## 8. Warmup, validity, and start of track record

- **primer_ex5:** 7 monthly closes (6m momentum) + 6 months of daily
  returns for the covariance window. First live signals well before the
  track-record start.
- **extended:** 13 monthly closes for the 12m momentum leg; 252 trading
  days (min 63) for realized vol; 24 months of daily observations for
  the Ledoit-Wolf fit; 63 days for the regime vol.
- **Track-record start** = first date with non-zero *target* weights
  (`start_date`): reference 2007-10-31 (primer_ex5), 2008-04-30
  (extended).
- **Panel contract:** FULL PANEL IN, self-trim — **code follow-up
  pending**. Reasoning: every indicator here (6m/12m momentum,
  252-day realized vol, 24-month Ledoit-Wolf fit, 63-day regime vol) is
  a rolling window that legitimately consumes pre-trim history; the
  runner's `dropna(how="any")` pre-trim would restart all warmups at the
  trim date and delay/shift the first signals (pretrim bucket (b),
  heuristic). The strategy already self-trims correctly inside
  `run_daily_direct` (`strip_until_all_tickers_valid` + first-nonzero
  start). The runner should hand this strategy the **untrimmed panel**
  (via the `prepare_panel` contract / WARMUP_CORRECT-style opt-out) and
  let it trim its own track record. **Do NOT modify the strategy code in
  this task** — flagged for the runner-side change per AGENT_PROCEDURES
  §7.1.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Each calendar month-end label in the
  monthly grid is re-keyed to that month's **last trading day**
  (`td_of_month`, derived from the price index) — this fixed the Oct-12
  bug where weekend month-end labels silently skipped ~30% of
  rebalances.
- **Fixed-shares engine:** at each rebalance date with non-zero target
  weights, `shares = (w_target × current_value) / price`; between
  rebalances shares are held constant and `B_d[date] = shares × price /
  portfolio_value` (drifted actual weights). Pre-first-allocation days
  hold wealth at initial (no zero-wealth collapse — the Oct-12 fix (a)).
- **Execution timing:** the target decided from month m's data is
  applied at month m's last trading day's close; returns accrue from
  the next trading day (the engine values `current_value = (shares ×
  px)` on the same close, so the first earned return is the next day's —
  no lookahead).
- **Daily returns accounting:** `rets = (B_d.shift(1) × (X_d − 1)).sum()`,
  `X_d = pct_change().add(1).fillna(1)` — the shift(1) is inside the
  engine (the engine does not rely on the runner's shift).

## 10. Worked example (extended mode, signal month m)

Suppose the 5 highest risk-adjusted scores are
{SPY: +0.9, QQQ-proxy…} — concretely: scores SPY +0.9, IWM +0.4, EFA
−0.1, VNQ +0.2, DBC +0.05 (rest lower). `pos` = {SPY, IWM, VNQ, DBC}
(4 of 5; EFA gated out). `mom_w` = 0.2 each on the 4 (fixed 1/5
denominator → momentum leg sums to 0.8). Suppose min-var weights
`mv_w` = 0.1 each on the 10 assets; `recent_vol` = 0.22 > 0.15 →
`momentum_weight` = 0.3; `conviction` = 4/5 = 0.8.
`blend` = 0.3 × mom_w + 0.7 × 0.8 × mv_w = 0.06 on each of the 4 pos
assets + 0.056 on every asset → `risky_sum` = 0.3×0.8 + 0.56×1.0 =
0.80 ≥ 0.3 → universe leg normalized: each pos asset 0.116/0.80…;
concretely SPY gets (0.06+0.056)/0.80 = 14.5%, non-pos assets
0.056/0.80 = 7.0%; SHY 0. If instead only 1 score were positive,
`risky_sum` would fall below 0.3 and SHY would sweep the remainder.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

| Mode | CAGR | Sharpe | MaxDD | Window |
|---|---|---|---|---|
| `extended` | 6.52% | 0.76 | −19.56% | 2008-04-30 → 2026-10-16 |
| `primer_ex5` | 9.23% | 0.93 | −19.68% | 2007-10-31 → 2026-10-16 |

(File docstring's older figures — primer_ex5 9.34%/0.9038/−23.19% from
2008-06-02, extended 6.53%/0.7507/−19.56% — were measured on earlier
runner paths and are superseded; the table above is the reference.
The Oct-9 extended numbers were measured pre the Oct-12 rebalance-engine
fix and are likewise superseded.)

## 12. Known deviations from the paper

1. **extended mode** is non-paper original research: absolute-momentum
   gate, conviction scaling, vol-regime blend, Ledoit-Wolf shrinkage,
   and the SHY floor are all library additions (labeled in code).
2. **primer_ex5** is paper-faithful per the file's verification, with
   the library-standard T+1 execution timing.
3. Fixed-shares engine: `B_d` reports drifted actual weights, not the
   constant monthly targets — unusual vs the rest of the library.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P (must contain the §2 12 tickers)
S = strip rows before first date all columns of P are non-NaN
M = calendar month-end closes of S (ffill);  D = daily returns of S
for each mode:
  primer_ex5:
    for m in M[6:]:                                   # 7 closes needed
      r6 = C(m)/C(m−6m) − 1 for 10 assets; drop NaN; need ≥5
      top5 = 5 highest r6
      Σ = cov(daily rets of top5 over [m−6mo, m]) × 252
      target[m] = minvar(Σ)   # SLSQP: min w′Σw, Σw=1, 0≤w≤0.35; fallback 1/σ
  extended:
    for m in M[12:]:                                  # 13 closes needed
      score = ((ret3m + ret12m)/2) / trailing252dDailyVol   # per asset
      drop NaN; if <3 scored: target[m] = {SHY: 1.0}; continue
      top5 = 5 highest scores; pos = {score > 0}
      mom_w = 1/5 on pos
      Σ_LW = LedoitWolf(daily obs [m−24mo,m]) × 252; mv_w = minvar(Σ_LW)
      mw = 0.3 if trailing63dVol(mean daily ret) > 0.15 else 0.7
      conviction = |pos|/5
      blend = mw×mom_w + (1−mw)×mv_w×conviction
      if blend.sum() < 0.3:  target[m] = {SHY: 1−blend.sum()} ∪ blend
      else:                  target[m] = blend / blend.sum()   # SHY 0
# Fixed-shares engine (§9):
re-key each month-end label m → last trading day of that calendar month
start = first re-keyed date with nonzero target
shares = 0; value = initial_wealth
for each trading day d ≥ start:
    if d is a rebalance date and target[d] nonzero:
        shares = (target[d] × value) / P[d]        # zero target → HOLD shares
    value = (shares × P[d]).sum()
    B_d[d] = (shares × P[d]) / value               # drifted actual weights
rets = (B_d.shift(1) × (X_d − 1)).sum();  equity = (1 + rets).cumprod()
```
