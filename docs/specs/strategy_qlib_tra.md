# Implementation Spec — Temporal Routing Adaptor (Lin, Zhou, Liu & Bian, KDD 2021)

**File:** `strategy_qlib_tra.py` (classes `QLibTRA`, `TRAStacked`)
**Source:** Lin, Zhou, Liu & Bian, "Learning Multiple Stock Trading Patterns
with Temporal Routing Adaptor and Optimal Transport", KDD 2021
(arXiv:2106.12950). Reference implementation: Qlib
`examples/benchmarks/TRA` (MIT).
**Replication status:** faithful re-implementation of the architecture and
training loop on our own stack (no Qlib dependency); deviations labeled in
§12. **Verdict on our data (Oct 2026):** the routing mechanism is real
(Phase 1: K=3 beats K=1 ~2x on synthetic regimes; Phase 2: `tra_k4` beats
`tra_k1` by +0.75pp CAGR), but the edge is too small to matter — neither
beats naive 12-1 momentum (13.41%) on 2017–2026 US large caps. Documented
experiment, not a promotion candidate.
**Spec scope:** all 3 modes in `MODE_REGISTRY` (`TRA_MODES` + `TRA_STACKED`).
`QLibTRA` subclasses `MLRank` (`strategy_mlrank.py` — never modified) and
overrides only scoring/refit; the engine (PIT universe, monthly rebalance,
next-open execution, costs) is inherited.

## 1. Modes

| Mode | Class | `num_states` (K) | Selection |
|---|---|---|---|
| `tra_k1` | `QLibTRA` | 1 | TRA ablated: single predictor = plain LSTM control; engine holds top-20 by score |
| `tra_k4` | `QLibTRA` | 4 | TRA with 4 temporal-pattern specialists; engine holds top-20 by score |
| `mom50_tra20` | `TRAStacked` | 4 | 12-1 momentum selects top-50 pool (PIT, same definition as `mlrank_momonly`); TRA(K=4) ranks within the pool; hold top-20 (added 2026-10-10 at Maulin's direction; `tra_k1`/`tra_k4` untouched) |

Registry tickers for every mode: `{"universe": "S&P 500 (PIT)", "benchmark":
"SPY"}` — **these are labels, NOT Yahoo tickers** (DATA_SOURCES comment is
explicit). The only real Yahoo name is `SPY` (non-empty panel for the
runner); the strategy self-loads its OHLCV universe.

## 2. Universe (exact tickers and roles)

**Dynamic:** point-in-time S&P 500 members (`members_on("sp500", date)`)
from the MLRank engine. Prices/features self-loaded by the engine from
`data/sp500_ohlcv.parquet` (daily OHLCV) and `data/fundamentals_pit_q.csv`
(quarterly PIT fundamentals) — 28 FMP features (`feature_set = "all"`,
same as `mlrank_xgb`).

## 3. Data inputs and point-in-time timing

- **Features:** 28 monthly features (15 price/volume/trend + 13
  fundamentals), cross-sectionally z-scored **per month** (PIT),
  clipped to ±3, NaN → 0.0. Core eligibility features: `ret_12m_skip`
  (12-1 momentum: C(t−21)/C(t−252)), `ret_1m`, `vol_3m`.
- **Sequences:** per (ticker, month m): feature matrix over the
  `SEQ_LEN = 12` months ending at m → input shape (12, 28).
- **Label:** 21-trading-day forward return (`fwd_ret[m]`), **standardized
  per training window** ((y − μ)/σ; the paper uses raw returns — ranking
  is unaffected).
- **Eligibility:** PIT members at month-end m with the core features
  present; ≥ 50 eligible stocks required to score a month (else the month
  is skipped); sequences need the full 12-month window.
- All feature/label construction is PIT: training labels use future data
  only for month-ends strictly in the past.

## 4. Model architecture (faithful port of Qlib's TRA)

- **Encoder** (`TRAEncoder`, Qlib's ALSTM): LSTM(28 → 64, 1 layer,
  batch_first) + concat attention (W: 64→64 tanh, u: 64→1 softmax) →
  output = concat(last hidden, attention) = **128-dim** hidden state.
  (Qlib: 256/2 layers — shrunk for CPU walk-forward feasibility.)
- **Router** (`TRARouter`, Qlib's TRA class): K independent linear
  predictors (128 → K); router = LSTM(input K, hidden 16, 1 layer) over
  the per-state **historical prediction-error** sequence
  (`src_info = "LR_TPE"`: latent representation + temporal prediction
  error) → fc(16 + 128 → K) → **Gumbel-softmax, τ = 1.0**.
  - Train: soft mixture `Σ_k preds_k · prob_k`.
  - Inference: **hard argmax** — one specialist per stock.
  - K=1 (`tra_k1`): router is bypassed entirely (single predictor).
- **Optimal transport:** per-epoch sample→predictor assignment via
  **Sinkhorn** (ε = 0.01, 3 iters, inf/nan-safe) on negative per-state
  squared errors (min-subtracted per sample).
- **Loss:** `MSE(pred, label) − λ·ρ^gstep · <log prob, OT_assignment>`,
  with **λ = 2.0, ρ = 0.99** (as in Qlib's config). Gradients clipped to
  1.0. Adam, lr = 1e-3.
- **Per-sample loss memory** (`TRADataset`): (months × tickers × K)
  float32 array of per-state squared errors + boolean `has` mask,
  refreshed every epoch via `assign()` (exactly Qlib's `MTSDatasetH`).
  Initialized with one full forward pass before training (Qlib's
  `test_epoch(train_set)`).

## 5. Training protocol (expanding walk-forward annual refits)

- **Refit cadence:** annual expanding window (`REFIT_EVERY = 12` months).
- **Training set:** labeled months strictly before month j with ≥ 10
  labeled stocks; need ≥ `MIN_TRAIN_MONTHS = 24` labeled months **plus**
  `VAL_MONTHS = 12` held-out months (last 12 train months) for early
  stopping; also ≥ 2000 train / ≥ 200 validation samples or no fit.
- **Model selection:** best checkpoint on **validation pooled-Spearman
  RankIC** (validation uses **zero loss-history** — honest; memory is
  train-only), patience 8, max 60 epochs, batch 2048, ≤ 100 steps/epoch.
  (Qlib: 500 epochs / patience 20 — shrunk for CPU feasibility.)
- **Inference-time routing history:** per ticker, the mean per-state loss
  over its training months (PIT: training months only), tiled across the
  12-month window; unseen tickers → zeros.
- `torch.manual_seed(42)` / `np.random.seed(42)` per refit; device =
  CUDA if available else CPU.

## 6. Portfolio construction (inherited MLRank engine, `_run_monthly`)

- At month-end close t (data ≤ t): score eligible stocks (TRA predicted
  forward return, un-standardized: `pred·σ + μ`); hold the **top-20**
  (`top_k = 20`, `TOP_K`) equal-weighted (`1/k`, k = min(20, eligible)).
- `mom50_tra20`: restrict scores to the top-50 12-1 momentum pool first,
  then hold the top-20 of those.
- If a month cannot be scored (no fit, < 50 eligible) → **skipped; the
  previous portfolio is held** (engine `continue`s with prior weights).
- **Next-open execution** (Maulin's rule): trade at the next trading day's
  open — old portfolio earns overnight (O_d/C_t), then trades to new
  weights **paying γ = 0.0002 (2bps) one-way on half-turnover**
  (`|w_new − w_drift|/2`), new portfolio earns intraday (C_d/O_d).
  Buy-and-hold until the next rebalance. Equity is **net of costs**
  (`res.equity_net`); `res.daily_turnover` records turnover.
- Monthly **RankIC** (Spearman of scores vs realized forward returns)
  recorded per scored month (`res.rankic`).

## 7. Warmup, validity, and start of track record

- Effective warmup: ≥ 24 labeled training months + 12 validation months
  before the first TRA fit, plus 12-month feature sequences and 260-day
  price history for eligibility (`HIST_DAYS`) — the first tradable
  month-end is found by `_first_tradable` (common start logic).
- `main()` phase 2 passes `start="2017-03-01"`; validation window
  2017-03 → 2026-10.
- **Panel contract:** the engine self-loads its OHLCV/fundamentals panels
  (`run(S)` ignores `S` beyond the call signature; `required_tickers()`
  returns `["SPY"]` just to give the runner a non-empty panel). No
  `prepare_panel` override; **no `PIT_MANAGED_UNIVERSE` flag is set on
  `QLibTRA` itself** (the MLRank engine manages PIT membership internally
  via `members_on`). The panel contract is effectively moot — the strategy
  does not consume the runner's price panel.

## 8. Rebalance schedule and execution timing

- **Monthly** rebalance at month-end closes; **next-trading-day-open**
  execution (§6); 2bps one-way cost on turnover; buy-and-hold between
  rebalances.
- **Refits:** annual expanding (every 12 months), not rolling.

## 9. Reference results (for validation, not for fitting)

From the docstring (Phase 2 walk-forward, **2017-03 → 2026-10**,
next-open, 2bps; `data/tra_validation_20261011.csv`):

| Mode | CAGR | Sharpe | MaxDD | TO/yr | RankIC |
|---|---|---|---|---|---|
| `tra_k1` | 8.30% | 0.44 | −43.5% | 3.6x | 0.0005 |
| `tra_k4` | 9.05% | 0.47 | −48.3% | 5.7x | 0.0059 |

MLRank baselines, same window: momonly 13.41%/0.62, adaptivetrend
12.13%/0.65, ridge 9.76%/0.47, xgb 8.59%/0.43. `tra_k4` beats `tra_k1`
(+0.75pp CAGR) but **neither beats naive 12-1 momentum**; routing adds
turnover (5.7x vs 3.6x) and a worse drawdown (−48.3% vs −43.5%).

Phase 1 synthetic (mechanism check): K=3 IC = 0.090 vs K=1 IC = 0.047 →
routing mechanism verified (log: `/tmp/tra_phase1.log`).

**`mom50_tra20`: no validation numbers recorded in the docstring —
re-run before quoting** (`python3 strategy_qlib_tra.py --phase2 --modes
mom50_tra20`).

## 10. Known deviations from Qlib's setup (all labeled in the docstring)

(a) **Monthly sequences** (12 months × 28 FMP features) instead of daily
60×16 Alpha360 — our features are monthly and PIT-correct.
(b) Smaller encoder (hidden 64, 1 layer vs 256/2) and fewer epochs (≤60,
patience 8 vs 500/20) for CPU walk-forward feasibility.
(c) **Expanding walk-forward annual refits** instead of their single
2007–2016/2016–2018/2018–2020 split — a harder, more honest test.
(d) No frozen-then-finetune two-stage init (their 3-state init → 10-state);
we train K states directly.
(e) Label = 21-trading-day forward return **standardized per training
window** (they use raw returns; ranking unaffected).
(f) Paper's main config uses num_states=10 (3 in init); ours: K ∈ {1, 4}.

## 11. Pseudocode

```
for each refit month j (every 12 months, expanding):
    train_months = labeled months < j (>= 24 needed); val = last 12
    build (12 x 28) z-scored sequences + standardized fwd-21d labels   # PIT
    init loss memory with one forward pass
    for epoch <= 60 (patience 8 on validation pooled-Spearman RankIC):
        for up to 100 mini-batches (2048):
            H = per-sample (12 x K) loss history from memory
            hidden = Encoder(X); final_pred, all_preds, prob = Router(hidden, H)
            loss = MSE(final_pred, y) - (2.0 * 0.99^gstep) * <log prob, Sinkhorn(-sqerr)>
            assign per-sample per-state sqerr into memory; Adam step
    keep best-on-validation-RankIC checkpoint
for each month-end m (monthly rebalance):
    score eligible PIT members with fitted model (inference: hard argmax specialist)
    mom50_tra20: restrict to top-50 12-1 momentum pool
    hold top-20 EW (1/20); skip month (hold previous) if unscorable
    next trading day open: pay 2bps one-way on half-turnover; hold until next rebalance
```

**Ambiguity flags / code notes:**
- `TRARouter.forward` reads the module-global `_TICKERS["tpe"]`
  (`{"tpe": "TPE"}` — a string-comparison helper, **not a real ticker**)
  to decide whether the router input includes the temporal-prediction-error
  branch (`"TPE" in "LR_TPE"` → True). `_TICKERS` is defined at the **bottom**
  of the file, after the class — it resolves at call time (module fully
  loaded), so it works, but the source ordering is fragile; do not move
  the class above the definition without moving `_TICKERS` too.
- Registry `"tickers": {"universe": "S&P 500 (PIT)", "benchmark": "SPY"}`
  are labels, not tradeable tickers (stated in DATA_SOURCES comment).
- `TRAStacked.__init__` calls `super().__init__(mode="tra_k4", ...)` then
  overwrites `self.mode = "mom50_tra20"` — `from_registry` is the supported
  constructor.
- Requires torch (and scipy); the 5 ML strategies skip without
  torch/xgboost per repo convention.
- `main()` phase 2 computes standalone equity with an explicit
  `B.shift(1)` (no runner shift) — its printed stats are standalone-path
  numbers; the validation CSV is the reference.
