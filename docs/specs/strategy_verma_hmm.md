# Implementation Spec — Verma HMM Regime Rotation (verma_hmm)

**File:** `strategy_verma_hmm.py` (class `VermaHMMRotation`)
**Source:** Ajay Kumar Verma, Nunik Srikandi Putri & Neo Paul Lesupi,
"Regime-Based Portfolio Allocation Using Hidden Markov Models and
Reinforcement Learning", arXiv:2605.27848 [q-fin.PM] (May 2026),
https://arxiv.org/abs/2605.27848.
**Replication status:** faithful re-implementation of the RULE-BASED
rotation strategies (Top-1 and 60/40). The `hmm_rl` mode uses the paper's
published learned policy pi* verbatim from their Table 5 (labeled
reconstruction: the policy was learned on the authors' 70% training sample
by tabular policy iteration; we apply it to our own HMM state estimates).
**Spec scope:** the `VermaHMMRotation` class and its registry modes
(`MODE_REGISTRY`), including the `_ext_gcf` low-drawdown extension modes.

## 1. Modes

| Mode | Rule | Fit | Universe |
|---|---|---|---|
| `hmm_top1` | Top-1 (100% highest state-conditional mean) | walk-forward | SPY / TLT / GLD |
| `hmm_6040` | 60/40 (60% top / 40% second-best) | walk-forward | SPY / TLT / GLD |
| `hmm_rl` | RL pi* (Table 5: states 0,1 -> 100% SPY; state 2 -> 100% GLD) | walk-forward | SPY / TLT / GLD |
| `hmm_top1_insample` | Top-1 | insample (full-sample Viterbi, non-causal — source validation only) | SPY / TLT / GLD |
| `hmm_rl_ext_gcf` | RL pi* | walk-forward | SPY / TLT / GOLD (chain-linked GC=F -> GLD) |
| `hmm_6040_ext_gcf` | 60/40 | walk-forward | SPY / TLT / GOLD (chain-linked GC=F -> GLD) |

`hmm_top1_insample` is NOT extended: its full-sample fit is the design
(audit: needs-his-call), so no `_ext_gcf` twin exists.

Per-mode parameter table (shared constants across modes):

| Parameter | Value | Meaning |
|---|---|---|
| `N_STATES` | 3 | Gaussian HMM states (BIC-selected: 3-state BIC 17385 < 2-state 18010, paper Table 1) |
| `MIN_TRAIN_DAYS` | 750 | 3 years minimum history before the first fit |
| `REFIT_EVERY` | 252 | trading days (~annual) between expanding-window refits |
| `RL_POLICY_RANK` | Table 5 pi* | rank 0,1 -> 100% SPY; rank 2 -> 100% GLD |

## 2. Universe (exact tickers and roles)

Roles are per-algorithm, declared identically in every mode's registry
entry (`tickers` dict):

| Role | Ticker | Meaning |
|---|---|---|
| `equity` | SPY | equity leg |
| `bond` | TLT | bond leg (crisis flight-to-safety) |
| `gold` | GLD (originals) / GOLD (ext modes) | gold leg |

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo: SPY, TLT, GLD; `DATA_SOURCES["yahoo"]`
  also declares GC=F for the `_ext_gcf` modes).
- **Returns:** daily LOG returns of SPY/TLT/GLD (`lr = log(px/px.shift(1))`).
- **Execution lag:** 1 day (action at t earns t+1) — the runner's
  `run_daily_direct` applies `B.shift(1)`; the paper's baseline.
- **Costs:** zero transaction costs (paper's baseline).
- **No lookahead in estimation:** walk-forward fits use only data up to the
  refit date; the Hamilton forward filter is causal.

## 4. Signal computation

### 4a. HMM estimation

3-state Gaussian HMM on the joint daily log returns (3 features), EM
(`regime_models.fit_gaussian_hmm`), warm-started from the previous fit
(first fit: 3 cold restarts x 100 iters; warm refits: 1 restart x 60 iters).
State labels are re-derived at each refit by sorting states on fitted SPY
conditional mean (highest = bull/low-vol, lowest = crisis) [D2]; the asset
mapping is then derived from the fitted state-conditional means (reproduces
paper Table 4 when the fit matches).

### 4b. Regime inference

Hamilton (forward) filter for causal daily regime inference; the filter
resets to the stationary distribution on each refit [D3]. The state with
the highest filtered probability is the current regime.

### 4c. Allocation maps

State economics (paper Table 3): state 0 low-vol (SPY mean +0.0013/day,
50.8% of time) -> SPY; state 1 transitional (GLD best, 43.0%) -> GLD;
state 2 crisis (SPY -0.0047/day, TLT +0.0017 flight to safety, 6.2%)
-> TLT. Allocation map (paper Table 4): Top-1 = 100% in the asset with the
highest state-conditional mean; 60/40 = 60% top / 40% second-best. RL pi*
(paper Table 5): states 0,1 -> 100% SPY; state 2 -> 100% GLD.

## 5. `_ext_gcf` modes (low-drawdown extension, Nov 25, 2026)

Same rules and the same causal walk-forward refits; the gold leg is a
CHAIN-LINKED series — GC=F (COMEX gold futures) returns before GLD's first
valid date (seam 2004-11-18), GLD returns after it; post-seam levels equal
GLD exactly. The mode holds a futures contract, not bullion, before the
seam — roll/contract difference disclosed; the `_gcf` tier label marks it.
GC=F first valid 2000-08-30 (verified in-panel). Built by
`_splice_gold_prices()` in `run()` (returns-space chain-link, smartstack
`_splice_returns` precedent); `run()` builds GOLD from S, `px =
S[self.investable].dropna()`; no PANEL_UNIVERSE, `tickers` dict -> the
runner's column scoping keeps GLD/GC=F columns.

**CAUTION (measured):** the walk-forward refits are expanding-window with
positional EM seeds, so the longer history changes the fitted states — the
overlap window does NOT reproduce the original to the digit the way a
fixed-rule mode does; the overlap gap is a property of the refit design,
not of the splice. Figures below are standalone (runner-equivalent panel,
canonical `compute_stats`), pending the FILE_FILTER trial.

## 6. Validation

Paper Table 6 full sample (2004-2025, daily, 1-day lag): Top-1: 8.1% ann /
15.4% vol / 0.52 Sharpe / -28.3% MDD; 60/40: 7.1% / 12.1% / 0.58 /
-29.3%; B&H SPY: 8.7% / 19.1% / 0.46 / -59.6%; EW monthly: 7.7% / 9.7% /
0.80 / -24.0%. Paper Table 7 test window (30% OOS, ~2018-2025): RL pi*:
14.3% / 17.3% / 0.83 / -23.5%; Top-1: 12.6% / 16.0% / 0.79 / -21.8%;
60/40: 10.5% / 12.8% / 0.82 / -29.3%.

Measured (2026-10-11, from data/verma_val_*.parquet): hmm_top1 WALKFORWARD
(causal, annual expanding refits, 2007-10-19 -> 2026-10-09): 6.79% /
13.70% / 0.50 / -41.86% (25 refits). Well below paper Table 7 Top-1
(12.6%/0.79/-21.8%): our EM finds a different state decomposition (two
weak states + bull vs paper's 51/43/6 calm/transitional/crisis), and the
walkforward window includes the GFC training period where regime labels
are unstable. Honest verdict: EM local-optimum sensitivity dominates; the
paper's exact states were not recovered.

### 6a. `_ext_gcf` figures (standalone, runner-equivalent panel, canonical `compute_stats` — runner-trial verified (coordinator-run FILE_FILTER trial, Nov 25, 2026: 45 ran, 0 omitted))

| Mode | New start | CAGR | Sharpe | MaxDD (daily / monthly) | Overlap vs original |
|---|---|---|---|---|---|
| `hmm_rl_ext_gcf` | 2005-06-15 | 14.40% | 0.835 | -25.08% / -22.61% | dCAGR +1.41pp, dMaxDD 0.00pp, 289 diff days — FAIL vs 0.3pp bar (refit design, see §5) |
| `hmm_6040_ext_gcf` | 2005-06-15 | 9.22% | 0.742 | -23.22% / -20.83% | dCAGR +1.20pp, dMaxDD -4.05pp, 1314 diff days — FAIL (refit design) |

Window end 2026-11-23. Overlap window 2007-10-05 -> 2026-11-23. The
first differing day is at the overlap start (2007-10-08 / 2007-10-22);
the rl diffs concentrate in 2007-2009 (253 of 289), the GFC training
period where regime labels are unstable; the 6040 diffs spread across
the whole window (the 60/40 blend is more sensitive to state-mix
differences). CORRECTION to the audit's predicted starts 2003-08-27
(both modes): measured 2005-06-15 — TLT (first valid 2002-07-30) +
the 750-day minimum training window binds, not gold.

Audit a39 originals: `hmm_rl` 13.16% / -25.08% (daily) / -22.61%
(monthly), start 2007-10-05; `hmm_6040` 7.04% / -19.17% / -18.21%,
start 2007-10-05. Audit predicted ext starts 2003-08-27 (both modes).

## 7. Maintenance

Do NOT modify `regime_models.py`'s HMM objective; it is shared with
`strategy_shu_jump.py`. If you modify this strategy's logic, thresholds,
universe, rebalance rules, or data sources, you MUST update the
documentation sections above to match (same contract as the 7-section
docstring maintenance note in the file).
