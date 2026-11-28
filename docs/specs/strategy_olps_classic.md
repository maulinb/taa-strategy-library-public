# Implementation Spec — Classic Online Portfolio Selection: Anticor and ONS

**File:** `strategy_olps_classic.py` (class `OLPSClassic`)
**Source:**
- Anticor: Allan Borodin, Ran El-Yaniv, Vincent Gogan, "Can We Learn to
  Beat the Best Stock?", JAIR 21 (2004), pp. 579–594.
  https://www.cs.cmu.edu/afs/cs/project/jair/pub/volume21/borodin04a.pdf
  Status (anticor_w10 / anticor_w30): RECONSTRUCTION FROM PAPER TEXT.
  The claim/transfer formulas are transcribed from the paper's Section 4
  and Figure 1 pseudocode as extracted 2026-10-12; the JAIR PDF could
  not be fetched for a final cross-check, so this is labeled
  reconstruction, not verified replication.
- ONS: Amit Agarwal, Elad Hazan, Satyen Kale, Robert E. Schapire,
  "Algorithms for Portfolio Management based on the Newton Method",
  ICML 2006. http://rob.schapire.net/papers/newton_portfolios.pdf
  Status (ons / ons_lowreg): RECONSTRUCTION FROM PAPER + SURVEY FORMULA
  (Hazan's textbook ONS recursion, cross-checked against Bin Li &
  Steven Hoi's OLPS survey arXiv:1212.2129 §3.2.4 FTRL closed form
  `b_{t+1} = Proj^{A_t}(δ·A_t^{−1} p_t)`).
**Spec scope:** the four modes in `MODE_PARAMS` / `MODE_REGISTRY`.

## 1. Modes

| Mode | `kind` | Parameters |
|---|---|---|
| `anticor_w10` | anticor | w = 10 |
| `anticor_w30` | anticor | w = 30 |
| `ons` | ons | delta = 1.0, eta = 1.0 |
| `ons_lowreg` | ons | delta = 1e-3, eta = 1.0 |

w = 30 is the paper's headline setting; w = 10 is a faster variant.
ONS defaults delta = 1.0, eta = 1.0 (delta = 1 matches the survey's
"+ I_m"; eta = 1 is the unit Newton step). `ons_lowreg` uses delta =
1e-3 (less regularization → more aggressive).

## 2. Universe (exact tickers and roles)

Per-algorithm roles are the index whose PIT members form the stock pool;
there is no ticker→role dict — the "universe" is the index named by the
`index` constructor argument (default `"sp500"`; allowed:
`sp500 | nasdaq100 | dow30`). The traded pool is:

**PIT S&P 500 members at the test start** (via
`data.investable_universe.members_on(index, start_date)`), intersected
with tickers having **complete open AND close history** in
`data/<index>_ohlcv.parquet`. SPY appears in `DATA_SOURCES` only as a
runner-panel placeholder; the strategy self-loads its own OHLCV panel
(see §8).

**Survivorship implication (labeled Nov 17, 2026, verdict burn-down
batch E1):** the complete-history intersection conditions the pool on
survival to the panel end — a member that delisted, was acquired, or
stopped trading mid-panel is excluded from the start. Reported
returns are therefore UPPER BOUNDS relative to a survivorship-free
universe; the size of the bias is unquantified.

## 3. Data inputs and point-in-time timing

- **OHLCV panel:** `data/<index>_ohlcv.parquet` (Open, Close, Volume
  panels), self-loaded by `_load_ohlcv()`; missing file raises a loud
  `RuntimeError` naming the `data/pull_ohlcv.py` rebuild command.
- **Execution model — next-OPEN (Maulin's rule):** signal at close t →
  hold the old portfolio overnight t→t+1 → trade to new weights at
  open t+1 paying `gamma` (2 bps) on turnover measured from the
  overnight-drifted portfolio → hold new weights intraday t+1.
- P&L is tracked as overnight × intraday gross relatives, split exactly
  (no close-to-close shortcuts for accounting).

## 4. Signal computation

**Anticor_w** (one step, from the paper's Sec. 4 / Fig. 1):

Inputs: `Y_hist` = (m, 2w) matrix of LOG price relatives for columns
days t−2w+1 .. t (column −1 = most recent day t); `b_hat` = current
portfolio drifted to close t (on the simplex).

```
LX1 = older w cols, LX2 = recent w cols
μ1, μ2 = row means; σ1, σ2 = row stds (ddof=1, 1/(w−1) covariance)
Mcov(i,j) = (1/(w−1)) · (LX1(i)−μ1(i))' (LX2(j)−μ2(j))
Mcor(i,j) = Mcov(i,j)/(σ1(i)·σ2(j)); 0 if either σ is 0 (zero-guard)
A(h) = |Mcor(h,h)| if Mcor(h,h) < 0 else 0     # negative-autocorr terms
claim(i→j) exists iff μ2(i) > μ2(j) AND Mcor(i,j) > 0:
    claim = Mcor(i,j) + A(i) + A(j)
transfer(i→j) = b_hat(i) · claim(i→j) / Σ_k claim(i→k)   (per-source-stock normalization)
b_next(i) = b_hat(i) + Σ_j transfer(j→i) − Σ_j transfer(i→j)
```

Numerical hygiene: clip at 0, renormalize (formulas already keep it on
the simplex); degenerate fallback keeps `b_hat`.

**ONS** (textbook Online Newton Step on `f_t(b) = −log(b·x_t)`):

```
A_0 = δ·I;  grad_t = −x_t / (b_t·x_t)
A_t = A_{t−1} + grad_t·grad_t'
b_{t+1} = Proj^{A_t}_simplex(b_t − η · A_t^{−1} grad_t)
```

with the EXACT A_t-norm simplex projection via active-set QP
(KKT on support S: `x_S = y_S − λ·A_S^{−1} 1_S`,
`λ = (Σy_S − 1)/(1'A_S^{−1}1)`; primal step drops ALL negative
coordinates at once, dual step re-adds the most-violated dropped index;
falls back to one-at-a-time drops if the bulk loop stalls).

**Performance engineering (do NOT simplify):** `A_t^{−1}` is maintained
as `B` via Sherman–Morrison rank-1 updates (O(m²)/day instead of
O(m³) Cholesky), refreshed from scratch every 500 days to kill
floating-point drift. The projection tries an O(m²) fast full-support
path via B before the bulk active set. Warmup ONS accumulation calls
`observe()` only (no projection): with `A ≈ δ·I` the Newton step is
huge and the exact A-norm projection is pathologically slow; by warmup
end A is data-dominated so steps are small and projections cheap.

## 5. Per-mode parameter table

| Parameter | `anticor_w10` | `anticor_w30` | `ons` | `ons_lowreg` |
|---|---|---|---|---|
| Algorithm | Anticor | Anticor | ONS | ONS |
| w (window) | 10 | 10→30 | — | — |
| delta | — | — | 1.0 | 1e-3 |
| eta | — | — | 1.0 | 1.0 |
| Warmup (uniform-hold days) | 2w = 20 | 2w = 60 | 20 | 20 |
| Transaction cost | 2 bps | 2 bps | 2 bps | 2 bps |

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. New target weights are computed every
  trading day (Anticor: transfer rule on the drifted portfolio; ONS:
  Newton recursion step) and traded at the next open.
- **Signal → execution:** signal at close t trades at open t+1
  (next-OPEN execution, Maulin's rule; the papers assume close
  execution). `res.execution = "open"`, `res.daily_turnover` and
  `res.equity_net` (net of 2 bps on turnover) are attached.
- The returned `B_d` records `b_next` at row t (the day the decision
  is made); the engine's own P&L is authoritative (`equity_net`).
- **Execution accounting — fill-aware X (#100 Pattern-A, Nov 2026):**
  the returned `X_d` is NOT plain close-to-close relatives. The
  honest daily return `R[d]` (overnight on the old portfolio ×
  intraday on the new, net of 2 bps) is encoded uniformly across
  columns as `X_d[d] = 1 + R[d] / Σ B.shift(1)[d]`, so the runner's
  `(B.shift(1)*(X-1))` reproduces `equity_net` to machine precision
  (verified: max abs daily-return difference ~1e-16, zero cash-
  mismatch days). The internal `X` used by the Anticor/ONS state
  machine is untouched.

## 7. Warmup and start of track record

- Anticor: warmup = 2w uniform-hold days (needs two full windows:
  20 days for w=10, 60 days for w=30). ONS: warmup = 20 uniform-hold
  days while A_t accumulates (paper: starts immediately; warmup only
  affects P&L, not the recursion). First warmup+1 rows of `B_d` are
  uniform 1/n.
- The universe is fixed at the panel start (PIT members then) — names
  are NOT re-selected through the run.

## 8. Panel contract

`PIT_MANAGED_UNIVERSE = True` — the strategy self-loads its own OHLCV
panel from `data/<index>_ohlcv.parquet` and ignores the runner's price
panel entirely (`run()` calls `_load_ohlcv()` when no explicit opens
are passed; the runner supplies only a minimal frame). It does not
override `Algo.prepare_panel`; the contract is moot because the panel
it consumes is its own. Gate-4 ticker discovery treats it as exempt
(it declares only SPY in DATA_SOURCES but trades the index members —
this is expected and documented).

## 9. Reference results (for validation, not for fitting)

Our own measured numbers: **not recorded in the docstring — re-run
before quoting.** Per-mode validation lives in
`data/olps_classic_validation_20261012.csv` (2015→2026, S&P 500, 2 bps,
open execution); mode-level drawdown depths are in the docstring's
DRAWDOWN ANATOMY (e.g. anticor_w10 worst −84.8%, anticor_w30 worst
−73.5%, ons worst −60.3%, ons_lowreg worst −63.4%, all 2015–2026).
Since the #100 fill-aware-X fix (Nov 2026) the runner's figures equal
these honest figures exactly; pre-fix runner rows (Nov 11, 2026) were
e.g. anticor_w30 13.00% CAGR / −87.91% MaxDD vs honest 19.42% /
−73.51%.

Paper headlines (cited, NOT verified — the papers' NYSE(O)/TSE/SP500
1998–2003 datasets are unavailable to us): Anticor ≈ $17M terminal
wealth on 1962–1984 NYSE(O) (w=30) vs ~$250 for the best
constant-rebalanced portfolio; ONS beats EG/UP on APY and Sharpe in
nearly all experiments on the classic datasets.

## 10. Known deviations from the source

1. Next-OPEN execution per Maulin's rule; the papers assume close
   execution.
2. Universe: PIT S&P 500 members at test start ∩ complete OHLC history
   — NOT the papers' benchmark datasets.
3. ONS learning update uses close-to-close relatives with the day's
   target portfolio; P&L accounting keeps the overnight/intraday split.
4. Anticor warmup = 2w uniform-hold days; ONS warmup = 20 uniform-hold
   days (paper: starts immediately).

## 11. Honest ambiguity flags

- The Anticor claim formula (`Mcor + A(i) + A(j)`, μ2 gate, log
  relatives) is transcribed from the paper — do not "simplify" it to
  plain cross-correlation without re-reading SOURCE.
- The ONS projection MUST stay in the A_t norm; replacing it with a
  Euclidean simplex projection silently breaks the algorithm's
  theoretical basis (see docstring PAPER-UNIQUE ITEMS).
- delta/eta/w are paper/default choices; mark "needs review" over wrong.
- `MODE_REGISTRY = {k: OLPSClassic for k in MODE_PARAMS}` — the registry
  maps mode names to the CLASS, not to config dicts (unlike the
  registry pattern in other strategy files). `from_registry(mode)`
  constructs with mode only; `index`/`gamma` come from kwargs.

## 12. Pseudocode

```
INPUT: Open/Close panels for PIT index members (complete history)
X[:,d] = close_{d+1}/close_d; Y = log(X)
b_hat = b_tgt = uniform; warmup: hold uniform, ONS observes curvature only
for t in warmup .. n_days-2:
    # target for day t+1, decided at close t
    if anticor:  Y_hist = Y[:, t-2w : t];  b_next = anticor_weights(Y_hist, b_hat, w)
    else:        b_next = ons_state.step(X[:, t-1], b_tgt)
    # overnight t -> t+1 on old portfolio
    o_rel = open_{t+1}/close_t;  on_ret = b_hat . o_rel
    b_open = drift(b_hat, o_rel)
    turnover = |b_next - b_open|.sum()/2
    # intraday t+1 on new weights
    c_rel = close_{t+1}/open_{t+1};  id_ret = b_next . c_rel
    b_hat = drift(b_next, c_rel);  b_tgt = b_next
    record B_d[t] = b_next; rets_net[t+1] = (1+on_ret*id_ret-1)*(1-gamma*turnover)-1
equity_net = cumprod(1+rets_net)
```
