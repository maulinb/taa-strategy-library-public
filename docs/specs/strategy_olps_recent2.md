# Implementation Spec — Recent OLPS II: LOAD (2019), EGAB (2024), D-EG (original)

**File:** `strategy_olps_recent2.py` (class `OLPSRecent2`)
**Source:**
- LOAD: Guan & An (2019), "Local Adaptive Learning System for Online Portfolio Selection" — cited in Lin et al. (2024) with parameters w=5, alpha=0.5, eps=0.1. Status: RECONSTRUCTION FROM PAPER DESCRIPTION.
- EGAB: "Generalized Exponentiated Gradient Algorithms and Their Application to On-Line Portfolio Selection," arXiv:2406.00655 (2024) — AB-deformed exponential update family, hyperparameters (alpha, beta, eta). Status: RECONSTRUCTION FROM PAPER DESCRIPTION (abstract + highlights).
- D-EG: **original research** (labeled in the docstring as such) — applies the DONS paper's damping + uniform-mixing idea to EG.

**Replication status:** reconstruction; D-EG is original. No paper numbers replicated.
**Spec scope:** all seven modes in `MODE_PARAMS`.

## 1. Modes

| Mode | Algorithm | eta | alpha | beta | lam | horizon | k (clusters) | w |
|---|---|---|---|---|---|---|---|---|
| `load` | LOAD local-adaptive | — | — | — | — | — | 5 | 5 |
| `load_k8` | LOAD local-adaptive | — | — | — | — | — | 8 | 5 |
| `egab_std` | EGAB standard-EG check | 0.05 | 1.0 | 1.0 | — | — | — | — |
| `egab` | EGAB deformed | 0.05 | 0.5 | 1.0 | — | — | — | — |
| `egab_agg` | EGAB aggressive | 0.10 | 0.0 | 1.0 | — | — | — | — |
| `deg` | Damped EG | 0.05 | — | — | 0.5 | 252 | — | — |
| `deg_agg` | Damped EG aggressive | 0.10 | — | — | 0.7 | 252 | — | — |

`egab_std` (alpha→1, beta=1) collapses to standard EG — sanity check against
`strategy_olps_extended.py`'s `eg` mode. LOAD uses PA eps=10.0 (not the paper's
cited eps=0.1 — see §12 flag).

## 2. Universe (exact tickers and roles)

⚠️ Same registry-shape anomaly as `strategy_olps_recent.py`: `MODE_REGISTRY`
maps each mode name **directly to the `OLPSRecent2` class** (no config dicts,
no ticker roles). `from_registry(mode)` calls `OLPSRecent2(mode=mode,
**kwargs)` with constructor default `index="sp500"`. At run time: PIT S&P 500
members as of the panel's first date ∩ complete Open/Close history tickers in
`data/sp500_ohlcv.parquet`. Requires ≥2 tickers.

## 3. Data inputs and point-in-time timing

- **Prices:** daily Open and Close from the self-loaded `data/<index>_ohlcv.parquet`.
- ⚠️ `_load_ohlcv` also reads `df["Volume"]`, but **`_run_open` never uses it**
  (only Open/Close are consumed) — the volume read is dead weight; flag in §12.
- EGAB/D-EG states consume close-to-close relatives plus the incoming portfolio
  (`b_tgt`); LOAD consumes relatives + closes. No lookahead: updates use data
  through close `t` only.

## 4. Signal computation (per day t)

**LOAD (`_LOADState`):** history of closes capped at 252 days. Features =
per-stock mean of the trailing-`w` window of relatives. When ≥ `w+30` history
days exist, fits k-means++ (k clusters, 10 iterations) on z-scored features;
**refits every `refit=21` trading days** (monthly; practical deviation, not in
the paper). Current window → nearest centroid → that cluster's OLMAR-style PA
portfolio: `x_pred = clip(mean(last w closes)/close_t, 0.2, 5.0)`,
`_pa_update` with `eps=10.0` (identical PA code to `strategy_olps_recent.py`).
Hard cluster assignment; `rng = default_rng(0)`.

**EGAB (`_EGABState`):** `g = −x/max(b·x, 1e-12)`;
`w_pow = max(b,1e-12)^beta`; `mult = psi(−eta·g; alpha)` with the AB-deformed
exponential `psi(z) = [1 + (1−alpha)·z]_+^{1/(1−alpha)}` (alpha≠1),
`psi(z) = exp(clip(z,−50,50))` (alpha→1); `b ← normalize(w_pow·mult)`.

**D-EG (`_DEGState`, original):** EG exponent damped by `lam`:
`b_new ∝ b·exp(clip(−eta·lam·g, −50, 50))`; then uniform mixing with
`mix = 1/horizon` (horizon=252): `b = (1 − mix)·b_new + mix/n`.
`lam=1, T→∞` recovers standard EG.

## 5. Portfolio construction

All states return simplex vectors — **long-only, fully invested**. D-EG's
mixing keeps all weights ≥ `mix/n > 0`.

## 6. Tie-breaking and comparison-edge summary

- LOAD cluster assignment: `argmin` of centroid distances; exact ties → lowest
  cluster index. k-means empty-cluster guard keeps old centroids.
- EGAB/D-EG: no ordering; pure multiplicative updates.

## 7. Costs

`gamma = 0.0002` (2 bps): `r_net = (1 + r_gross)·(1 − gamma·turnover) − 1`,
`turnover = Σ|b_next − b_open| / 2`.

## 8. Warmup, validity, panel contract, rebalance

- **Warmup:** first `WARMUP = 60` trading days held uniform; states do not
  observe during warmup. LOAD additionally needs `w+30 = 35` history days
  before it can cluster (overlaps the warmup).
- **Rebalance:** daily, **next-open**: `b_{t+1}` at close `t`; overnight on old
  weights; trade at `open_{t+1}`; intraday on new weights.
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True`; **self-loads**
  `data/<index>_ohlcv.parquet`. No `prepare_panel` override; the runner's
  default contract is effectively moot.
- Result: `mode`, `execution = "open"`, `daily_turnover`, `equity_net`,
  `tickers_used`.

## 9. Reference results (for validation, not for fitting)

Own numbers recorded in the docstring (observed, 2015–2026, sp500, 2bps,
open execution):
- **egab family** (`egab_std`, `egab`, `egab_agg`, `deg`, `deg_agg`):
  **~10.6% CAGR / 0.64 Sharpe / −40.6% MaxDD** (all five nearly identical —
  the deformations don't change much on this universe)
- `load`: **1.52% / 0.358 / −88.63%**
- `load_k8`: **−2.25% / 0.284 / −93.35%**
Results CSV: `research/olps_recent2_20261012.csv`.

Runner after the Nov 14 #100 fill-aware-X fix (Nov 11 data vintage;
verified to reproduce the honest next-open equity_net to machine
precision; identical to the Oct 12 standalone validation above):

- `deg`: **10.51% CAGR / −40.77% MaxDD** (before: 10.40% / −40.84%).
- `deg_agg`: **10.52% CAGR / −40.69% MaxDD** (before: 10.41% / −40.77%).
- `egab`: **10.56% CAGR / −40.60% MaxDD** (before: 10.44% / −40.67%).
- `egab_agg`: **10.60% CAGR / −40.41% MaxDD** (before: 10.48% / −40.49%).
- `egab_std`: **10.56% CAGR / −40.59% MaxDD** (before: 10.45% / −40.67%).
- `load`: **1.52% CAGR / −88.63% MaxDD** (before: 5.40% / −86.16% —
  the old close-to-close X overstated it by 3.9pp).

## 10. Known deviations from the papers

1. **Execution:** next-open vs papers' close-to-close.
2. **Universe:** PIT S&P 500 ∩ complete-history tickers, not papers' datasets.
3. **LOAD:** monthly (21-day) k-means refit is a practical addition; the paper
   trains per-cluster models — here each cluster keeps an OLMAR-style PA portfolio.
4. **D-EG** is original research, not a paper reconstruction.
5. **Warmup:** 60 days uniform; papers specify none.

## 11. Pseudocode

```
INPUT: self-loaded Open/Close panel (data/<index>_ohlcv.parquet); volume loaded but unused
U = PIT sp500 members at panel start ∩ complete-history tickers
state = LOAD(w,k,eps) | EGAB(eta,alpha,beta) | DEG(eta,lam,horizon)
hold uniform for first 60 days
for each day t from 60 to T-2:
    if algo in (egab, deg): b_next = state.step(X[t-1], b_tgt)
    else:                   b_next = state.step(X[t-1], P[t], b_tgt)   # LOAD
    overnight = open_{t+1}/close_t; trade at open, gamma cost
    intraday  = close_{t+1}/open_{t+1}; hold b_next
    b_tgt = b_next
r_net(d) = (overnight*intraday - 1) with (1 - gamma*turnover) drag
```

## 12. Notes / ambiguity flags

- ⚠️ **Code vs docstring (follow the code):** the docstring's SOURCE says LOAD
  was "cited in Lin et al. (2024) with parameters w=5, alpha=0.5, eps=0.1,"
  but the code implements `_LOADState(w=5, k=5, eps=10.0)` — **eps is 10.0,
  not 0.1**. The `eps=10.0` matches this file's PA convention (like OLMAR);
  the docstring's 0.1 is the paper-cited value. Follow the code.
- ⚠️ **Registry shape:** same anomaly as `strategy_olps_recent.py` — mode
  names map to the class, not config dicts; no ticker roles declared.
- ⚠️ **Dead volume read:** `_load_ohlcv` reads `df["Volume"]` but `_run_open`
  ignores it. Harmless but misleading; the DATA_SOURCES block claims no
  volume need, which is consistent.
- `_pa_update` here is a local copy of the same function in
  `strategy_olps_recent.py` (not shared).
- Module `__main__` block: per-mode construction tests + an EGAB-standard
  direction check (tilts to the winner on `[1.02, 1.0, 0.98]`).

## Quarantined modes (Oct 31, 2026)

load_k8 moved to `research/sandbox/sandbox_strategy_olps_recent2.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
