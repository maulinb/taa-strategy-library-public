# Implementation Spec — Classic Mean-Reversion OLPS (PAMR / CWMR / OLMAR)

**File:** `strategy_olps_meanreversion.py` (class `OLPSMeanReversion`)
**Source:** three papers, reconstructed from open-access text —
- Bin Li, Steven C. H. Hoi, Peilin Zhao, Vivekanand Gopalkrishnan, "PAMR: Passive Aggressive Mean Reversion Strategy for Portfolio Selection," *Machine Learning* 87, pp. 221–258, 2012 (PAMR, PAMR-1, PAMR-2: paper Propositions 1–3).
- Bin Li, Steven C. H. Hoi, Peilin Zhao, Vivekanand Gopalkrishnan, "Confidence Weighted Mean Reversion Strategy for On-Line Portfolio Selection," AISTATS 2011 (CWMR-Var).
- Bin Li, Steven C. H. Hoi, "On-Line Portfolio Selection with Moving Average Reversion," ICML 2012, arXiv:1206.4626 (OLMAR).

**Replication status:** reconstruction (labeled, not verified against paper numbers).
**Spec scope:** all six modes in `MODE_REGISTRY` (`MEANREV_MODE_REGISTRY` alias).

## 1. Modes

| Mode | Algorithm | eps | C | phi | w (MA window) |
|---|---|---|---|---|---|
| `pamr` | PAMR (base, Prop. 1) | 0.5 | None | — | — |
| `pamr1` | PAMR-1 (Prop. 2, tau capped) | 0.5 | 500.0 | — | — |
| `pamr2` | PAMR-2 (Prop. 3, ridge) | 0.5 | 500.0 | — | — |
| `cwmr` | CWMR-Var (deterministic) | 0.5 | — | 2.0 | — |
| `olmar` | OLMAR | 10.0 | — | — | 5 |
| `olmar_w10` | OLMAR | 10.0 | — | — | 10 |

All modes share the same daily next-open engine (§8) and universe (§2); they differ only in the learning state machine (`_PAMRState` / `_CWMRState` / `_OLMARState`).

## 2. Universe (exact tickers and roles)

Ticker role (per-algorithm, declared in `MODE_REGISTRY`): `"universe": "sp500"`.
At run time this resolves to **PIT S&P 500 members as of the panel's first date**
(`members_on("sp500", first_date)`, fallback to members at 1996-01-01),
intersected with tickers having **complete** (all-non-NaN) Open **and** Close
history in `data/<index>_ohlcv.parquet`. Requires ≥2 tickers or raises
`ValueError`. The universe is **static** (fixed at panel start); it does not
rebalance as index membership changes.

## 3. Data inputs and point-in-time timing

- **Prices:** daily Open and Close from the self-loaded `data/<index>_ohlcv.parquet`
  (index = `sp500` by default; `nasdaq100`/`dow30` also accepted by the constructor).
- **Signal uses close-to-close relatives:** `x_t = close_t / close_{t-1}`.
- **No lookahead:** the state machine only ever observes `x` for days that have
  already closed; `b_{t+1}` is decided from data through close `t` only.
- **Construction timing:** during the warmup (§8), the state still observes
  (steps on) each day's relatives — it learns, but the held portfolio stays uniform.

## 4. Signal computation (per day t)

Let `x` be the vector of close-to-close relatives for the universe, `b` the
current portfolio (always on the simplex via `simplex_proj` from `utils`).

**PAMR (`_PAMRState`):**
`xbar = mean(x)`, `d = x - xbar`, `loss = max(0, b·x - eps)`.
- `pamr`: `tau = loss / (d·d)` (0 if denominator < 1e-16 or loss = 0 — passive).
- `pamr1`: `tau = min(C, loss / (d·d))`.
- `pamr2`: `tau = loss / (d·d + 1/(2C))`.
- Update: `b ← simplex_proj(b - tau·d)` (shifts weight toward losers).

**CWMR-Var (`_CWMRState`):**
Maintains a Gaussian `(mu, Sigma)` with **diagonal** Sigma stored as `s2`
(diag entries; O(n) per day, mathematically identical to the paper's
diagonal-covariance form). `s2` initialized to `1/n²` per entry.
`xbar = (s2·x)·1 / sum(s2)` (confidence-weighted market return, not the plain
mean). `lam` is the largest root of the quadratic
`a·lam² + b·lam + c = 0` with
`a = 2φV² − 2φ·xbar·V·W`, `b = 2φ·eps·V − 2φ·V·M + V − xbar·W`,
`c = eps − M − φV`, where `M = mu·x`, `V = (s2·x)·x`, `W = (s2·x)·1`
(olpsR reference form; falls back to linear `−c/b` or 0 if degenerate).
If `lam > 0`: `mu ← mu − lam·(s2·(x − xbar·1))`;
`s2 ← 1 / (1/s2 + 2·lam·φ·x²)` elementwise; then `s2 ← s2 / (n·tr(s2))`
(paper/olpsR normalization); `mu ← simplex_proj(mu)`; `b ← mu`.

**OLMAR (`_OLMARState`):**
Keeps the trailing `w` daily closes. Prediction:
`x~ = mean(last w closes) / close_t` (elementwise), `xbar = mean(x~)`,
`loss = max(0, eps − b·x~)`, `lam = loss / ||x~ − xbar||²` (0 if degenerate),
`b ← simplex_proj(b + lam·(x~ − xbar·1))`.
Before `w` closes are collected, the state holds the current `b` unchanged.

## 5. Portfolio construction

- All three states always return a simplex vector (non-negative, sums to 1) —
  **long-only, fully invested, no leverage, no shorting**.
- Weights are emitted as the *target for the next trading day* and then
  executed per §8.

## 6. Tie-breaking and comparison-edge summary

Not applicable beyond exact ties (ties in PAMR loss/denominator hit the
`denom < 1e-16` / `loss <= 0` passive branch; OLMAR with all-identical
predictions has `denom < 1e-16` → no update). No ranking is performed, so
universe order has no effect on weights.

## 7. Costs

Transaction cost `gamma = 0.0002` (2 bps) applied as
`r_net = (1 + r_gross)·(1 − gamma·turnover) − 1`,
`turnover = Σ|b_next − b_open| / 2` (one-way fraction).

## 8. Warmup, validity, panel contract, rebalance

- **Warmup:** first `WARMUP = 20` trading days the portfolio is held at uniform
  `1/n` while the state observes. Signal computation does not wait for the
  trim date (see panel contract).
- **Rebalance:** daily. Execution is **next-open (Maulin's rule)**, shared with
  `strategy_olps_modern.py`: at close `t`, the state yields `b_{t+1}`; the old
  portfolio rides the overnight move `open_{t+1}/close_t`; the trade to
  `b_{t+1}` executes at **open_{t+1}** (paying gamma on turnover); the new
  weights ride the intraday move `close_{t+1}/open_{t+1}`. Portfolio gross
  return on day `d` = overnight × intraday factors.
- **Panel contract (Oct 18, 2026):** the strategy sets
  `PIT_MANAGED_UNIVERSE = True` and **self-loads its own panel**
  (`data/<index>_ohlcv.parquet` Open + Close). It does **not** override
  `Algo.prepare_panel`; the runner's default trim-to-common-valid-period
  contract is effectively moot because the runner supplies only a minimal
  frame — the real panel is loaded by the strategy itself.
- `B_d` is the daily target-weight frame; `daily_turnover`, `equity_net`,
  `tickers_used` are attached to the result; `res.execution = "open"`.

## 9. Reference results (for validation, not for fitting)

Runner after the Nov 14 #100 fill-aware-X fix (Nov 11 data vintage;
verified to reproduce the honest next-open equity_net to machine
precision, and identical to the Oct 12 standalone validation CSV
`data/olps_meanreversion_validation_20261012.csv` on CAGR/MaxDD):

- `pamr`: **15.85% CAGR / −65.16% MaxDD** (2015-01-02 → 2026-10-09).
  Before the fix the runner reported 14.32% / −78.42%.
- `pamr1`: **15.85% CAGR / −65.16% MaxDD** (identical to `pamr`).
- `pamr2`: **16.12% CAGR / −65.09% MaxDD**. Before: 14.54% / −78.26%.
- `cwmr`: **16.84% CAGR / −73.52% MaxDD**. Before: 16.35% / −84.93%.
- `olmar_w10`: **7.77% CAGR / −91.62% MaxDD**. Before: 18.28% / −87.44%
  (the old close-to-close X flattered it by 10.5pp).

No own CAGR/Sharpe/MaxDD figures are recorded in the module docstring for any
of the six modes — **not recorded in docstring — re-run before quoting**.
The docstring's DRAWDOWN ANATOMY (observed, 2015–2026, sp500, 2bps, open
execution) gives only drawdown depths:
- `pamr`: COVID crash peak 2020-01-14 → trough 2020-03-18, −65.16%, recovered 2020-08-14; worst single-day context in OLMAR.
- `cwmr`: peak 2018-03-09 → trough 2020-03-12, −73.52%, recovered 2021-01-08.
- `olmar`: peak 2018-03-09 → trough 2023-10-02, −90.58%, **never recovered**; worst single day −45.5% (2020-03-09).
- Per-mode validation CSV: `data/olps_meanreversion_validation_20261012.csv`.

## 10. Known deviations from the papers

1. **Execution:** papers assume close-to-close execution; this file uses
   next-OPEN execution.
2. **Warmup:** 20 trading days uniform hold; the papers specify none.
3. **CWMR:** the lambda quadratic follows the olpsR reference (linearized,
   non-log constraint), not the paper's log-modified Proposition 1 form —
   same mu/Sigma update structure.
4. **Universe:** PIT S&P 500 at test start ∩ complete-history tickers, NOT
   the papers' NYSE(O)/NYSE(N)/TSE benchmark datasets. The papers' published
   figures (e.g. PAMR ~5e15x on NYSE(O)) are explicitly NOT comparable.
5. **OLMAR's eps = 10** (not 0.5) is deliberate — predicted relatives deviate
   much further from 1 than realized ones.

## 11. Pseudocode

```
INPUT: daily Open/Close panel from data/<index>_ohlcv.parquet (self-loaded)
U = PIT sp500 members at panel start ∩ tickers with complete open+close history
X[d] = close_{d+1}/close_d for each asset              # close-to-close relatives
state = PAMR(n,eps,C) | CWMR(n,eps,phi) | OLMAR(n,eps=10,w)   # by mode
hold uniform 1/n for first WARMUP=20 days while state observes X
for each day t from WARMUP to T-2:
    b_next = state.b                                    # decided from data through close t
    overnight = open_{t+1}/close_t; trade at open to b_next, cost gamma*turnover
    intraday  = close_{t+1}/open_{t+1}; hold b_next
    state.step(X[t])   # OLMAR also receives P[:, t+1] closes for its MA
r_gross(d) = overnight(d) * intraday(d) - 1
r_net(d)   = (1+r_gross(d))*(1 - gamma*turnover(d)) - 1
equity = cumprod(1 + r_net)
```

## 12. Notes / ambiguity flags

- **Follow the code in case of conflict** with the docstring. (The docstring's
  CWMR quadratic description matches the code; keep the olpsR form, do not
  "fix" it to the paper's log form.)
- `_OLMARState.step` returns the *current* `b` (not a copy) before `w` closes
  are collected; after warmup the engine uses `state.b.copy()` — behavior is
  as spec'd in §8.
- The module `__main__` block contains synthetic-data unit tests (PAMR
  passive/aggressive branches, OLMAR, CWMR finiteness).

## Quarantined modes (Oct 31, 2026)

olmar moved to `research/sandbox/sandbox_strategy_olps_meanreversion.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
