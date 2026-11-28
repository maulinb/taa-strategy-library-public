# Implementation Spec — Sepp & Lucic (2026) Trend-Following Systems

**File:** `strategy_sepplucic.py` (class `SeppLucic`)
**Source:** Sepp, A. & Lucic, V. (2026), "The Science and Practice of
Trend-Following Systems", arXiv:2607.19497 [q-fin.ST] (2026 update; original
SSRN 3167787, 2018). https://arxiv.org/abs/2607.19497
Reference implementation: https://github.com/qvmingnan/trendfollowingsystems
(GPL-3.0). The formulas were understood from the paper + reference code;
this file is an independent implementation — no code was copied.
**Replication status:** RULE REPLICATION (ETF-adapted) of the paper's three
complete trend-following systems with the paper's exact parameters.
**Spec scope:** all 3 registry modes. (Promoted from
`research/sandbox/sandbox_strategy_sepplucic.py` 2026-10-15.)

## 1. Modes

| Mode | System | Parameters |
|---|---|---|
| `sepplucic_european` | EUROPEAN: continuous weights from a variance-preserving EWMA filter of volatility-normalized returns | long_span=250, short_span=20, vol_span=33, vol_target=0.30, signal_cap=3.0, weight_cap=5.0 |
| `sepplucic_american` | AMERICAN: binary positions from dual price-EWMA crossover with ATR entry buffer and ATR trailing stops (turtle-style) | long_span=250, short_span=20, vol_span=33 (TR), risk_mult=0.01, weight_cap=10.0, stop_mult=5.0, signal_mult=5.0 |
| `sepplucic_tsmom` | TSMOM: normalized sum of signs of volatility-normalized period returns | block=10 days, nblocks=10, vol_span=33, vol_target=0.00435 |

All three: 250-day warmup (WARMUP=250; `min_history_days`=255), portfolio-level
vol targeting to 15% (lagged 63-day EWMA variance of portfolio returns), 0 bps
transaction costs. The paper applies portfolio vol targeting to the European
system; here it is applied to all three for comparability (documented
deviation (c)).

## 2. Universe (exact tickers and roles)

26 liquid multi-asset ETFs (`UNIVERSE`, paper used 84 futures — deviation (a)):

| Sleeve | Tickers |
|---|---|
| Equities | `SPY, QQQ, IWM, DIA, EFA, EEM, VEA, VWO` |
| Bonds | `TLT, IEF, SHY, LQD, HYG, TIP, AGG, BND, EMB` |
| Commodities | `GLD, SLV, USO, DBC, GSG` |
| REIT | `VNQ` |
| FX | `UUP, FXE, FXY` |

No role sub-dictionaries: every mode trades the full 26 (long AND short —
weights are signed). Cash is implicit (1 − Σ|w| is uninvested; no cash leg).

## 3. Data inputs and point-in-time timing

- **Prices:** self-loaded from `data/taa_prices.csv` (`_load_prices()`:
  Date-indexed closes for the 26 tickers, deduped, weekday-filtered,
  0 → NaN). The `run(price_df)` argument is IGNORED — the strategy always
  loads its own panel.
- **Annualization:** `ANNUALIZATION = 260.0`.
- **Signals:** log returns `r_t = ln(P_t / P_{t−1})` for signal construction;
  simple returns for P&L (deviation (b)).
- **Vol estimates are lagged by one day** (no lookahead): `_ewm_vol_daily`
  shifts the EWMA variance by 1.
- EWMA convention: `adjust=False`, initialized at the first valid
  observation (`min_periods=1` for signal EWMAs; `min_periods=span//2` for
  vol EWMAs), matching the reference's init convention (deviation (d)).

## 4. Signal computation (per trading day t, per instrument)

### European (`_european_weights`)

1. `r` = log returns. `vold_lag` = lagged EWMA daily vol (span 33) — used
   for normalization. `vold` = UNLAGGED EWMA daily vol (span 33) — used for
   sizing.
2. `z_t = r_t / σ_{t−1}` (volatility-normalized returns).
3. Variance-preserving long-short filter (RAW geometric sums, NOT
   mean-normalized EWMs):
   - decay `νL = 1 − 2/(250+1)`, `νS = 1 − 2/(20+1)`;
   - `aL_t = z_t + νL·aL_{t−1}`, `aS_t = z_t + νS·aS_{t−1}`,
     zero-initialized; NaN z carries the decayed state (contributes 0);
   - `Q = sqrt(1/(1−νL²) + 1/(1−νS²) − 2/(1−νL·νS))`
     (unit variance under iid white noise);
   - `S_t = (aL_t − aS_t) / Q`.
4. `S` masked to 0 where z is NaN; clipped to ±3.0 (`signal_cap`).
5. `w_t = (0.30 / (σ_t × sqrt(260))) × S_t`, clipped to ±5.0 (`weight_cap`),
   NaN → 0.

### American (`_american_weights` / `_american_col`)

Turtle-style, per instrument (loop over t = 1..n−1, stateful):
- `long_e` = price EWMA(250), `short_e` = price EWMA(20) (`adjust=False`,
  first-obs init); `TR` = 33-day mean of |Δprice| (`min_periods=16`).
- Skip day (hold position) if price/EWMAs non-finite or lagged TR ≤ 0/NaN.
- Entry buffer: long if `short_e > long_e + 5×TR_{t−1}`;
  short if `short_e < long_e − 5×TR_{t−1}` (`signal_mult=5`).
- Position size at inception: `±min(0.01 × P_t / TR_{t−1}, 10.0)`
  (`risk_mult=0.01`, `weight_cap=10.0`); size is FIXED at inception.
- Trailing stops (`stop_mult=5`): long exits if `P_t < stop` AND not
  re-triggering up; stop ratchets up: `stop = max(P_t − 5×TR_{t−1}, stop)`.
  Short symmetric (`stop = min(P_t + 5×TR_{t−1}, stop)`).
- Position persists (w[t] = pos) across days including through NaN days.

### TSMOM (`_tsmom_weights`)

1. `r` = log returns; `vold` = lagged EWMA daily vol (span 33);
   `x = r / vold`; `sgn = sign(x)`.
2. Causal trailing blocks: block boundaries at day indices
   `t ≡ block−1 (mod block)`; `blk_sig = sqrt(10) × (trailing-10d mean of
   signs)` — each block uses only days t−9..t (no lookahead; a centered or
   forward block would leak).
3. `sig = sqrt(10) × (trailing-10-block rolling mean of blk_sig)`
   (`min_periods=10`), ffilled to daily.
4. `w = (0.00435 / vold) × sig`, NaN → 0.

### Portfolio-level vol targeting (all three)

- `gross = Σ_t (W.shift(1) × simple_returns)` (daily, per-instrument
  weights shifted one day — no lookahead).
- `lev = 0.15 / sqrt(260 × EWMA_63d_var_lagged(gross))`, NaN/0-var → 0.
- `W = W × lev` (per-day scaling, axis=0).

## 5. Portfolio construction

`run()`:
1. Loads prices; `cols` = UNIVERSE tickers present; ffill.
2. **No zero-filling through warmup:** `start` = first date ALL tickers are
   non-NaN (`prices.notna().all(axis=1).idxmax()`).
3. Computes system weights W on the full panel.
4. Applies the 15% portfolio leverage (lagged).
5. `W = W.loc[start:].fillna(0.0)`; then drops the first WARMUP=250 rows:
   `warm_start = W.index[250]`; `W = W.loc[warm_start:]` — never emits
   pre-warmup weights.
6. `Xg` = daily gross returns on W's index; `port = (W.shift(1) × (Xg−1)).sum`;
   `equity = (1 + port.fillna(0)).cumprod()`.
7. Returns `SeppLucicResults(B=W, X=Xg, equity=equity)`.

Note: the strategy is long/short with signed weights; there is no
long-only constraint and no explicit cash column (uninvested weight is
implicit). **0 bps costs** (deviation (b)).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule (code) |
|---|---|
| European signal | Continuous — no ties; NaN z → signal 0 (no position before data) |
| American crossover | Strict `>`/`<` with the ±5×TR buffer; equality → no entry |
| American stop | Strict `< stop` (long) / `> stop` (short) to exit |
| TSMOM | Continuous — no ties |
| Zero variance | `lev` fillna → 0 (deleverage to flat, never divide-by-zero) |

## 7. Warmup, validity, and start of track record

- WARMUP = 250 trading days; `min_history_days = 255`.
- Effective start: first date all 26 ETFs have data (no zero-filling),
  PLUS 250 trading days. Universe-dependent: with the 26-ETF panel the
  docstring window starts 2008.
- `W = W.loc[warm_start:]` — pre-warmup weights are never emitted.

## 8. Rebalance schedule and execution timing

- **Daily signal computation** (all three systems are daily); weights
  evolve day to day (European/TSMOM continuously, American on
  entries/exits/stop ratchets).
- **Execution:** weights at t apply from t+1 (`W.shift(1)` against daily
  simple returns) — no lookahead.

## 9. Panel contract

- The strategy does NOT override `Algo.prepare_panel` and does NOT consume
  the runner's panel at all: `run(price_df)` ignores its argument and
  self-loads `data/taa_prices.csv`. The runner's panel contract is
  **moot**. DATA_SOURCES lists the CSV (`csv: ["taa_prices.csv"]`) plus the
  26 Yahoo tickers (for the runner's download registry).

## 10. Reference results (for validation, not for fitting)

Ours (26 liquid ETFs, 2008 → 2026, 0 costs, 15% portfolio vol target):

| Mode | CAGR | Sharpe | MaxDD | Realized vol |
|---|---|---|---|---|
| `sepplucic_european` | 9.13% | 0.65 | −28.29% | 15.2% |
| `sepplucic_american` | 12.82% | 0.87 | −23.23% | — |
| `sepplucic_tsmom` | 10.87% | 0.75 | −27.43% | — |

Paper (84 futures, 1960–2026, net of volume-based costs): European
LS(250,20) Sharpe 1.10 @ 15.2% realized vol; three systems ~80% correlated
with SG Trend; net Sharpes 0.47/0.50/0.55 vs 0.47 SG Trend. Ours: inter-system
return correlations 0.80–0.94, matching the paper's "strongly correlated"
claim — the key structural validation. Lower Sharpes than the paper are
expected (26 ETFs far more correlated than 84 futures; shorter window).

## 11. Known deviations and ambiguity flags

1. **Universe:** 26 liquid ETFs vs the paper's 84 futures (1960–2026) —
   the paper's headline numbers are NOT expected to replicate.
2. **Costs/fees:** 0 bps (paper: volume-based costs) and no 2/20 fees.
3. **Vol targeting scope:** 15% portfolio vol targeting applied to ALL
   three systems for comparability (paper: European only).
4. **Log vs simple returns:** log for signal construction, simple for P&L.
5. **EWMA init:** first-observation init (reference convention); vol
   estimates lagged one day.
6. The paper's closed-form Sharpe analytics and positive-skewness property
   are NOT re-implemented (this file implements the three trading systems).
7. `MODE_REGISTRY = SEPP_MODE_REGISTRY` alias exists for runner discovery.

## 12. Pseudocode

```
INPUT: daily closes for 26 ETFs (data/taa_prices.csv)
start = first date all 26 have data
# EUROPEAN (per instrument):
r = ln(P/P.shift(1)); sig_lag = lagged EWMA33 daily vol; z = r/sig_lag
nuL = 1-2/251; nuS = 1-2/21
aL, aS = zero-init geometric sums of z (NaN z -> carry decayed state)
Q = sqrt(1/(1-nuL^2) + 1/(1-nuS^2) - 2/(1-nuL*nuS))
S = clip((aL - aS)/Q, ±3); w = clip(0.30/(sig_unlagged*sqrt(260)) * S, ±5)
# AMERICAN (per instrument, stateful):
TR = 33d mean |dP|; long if EWMA20 > EWMA250 + 5*TR_lag (short symmetric)
size = ±min(0.01*P/TR_lag, 10) fixed at inception
exit long if P < stop (stop ratchets: max(P - 5*TR_lag, stop)); short symmetric
# TSMOM (per instrument):
x = r/sig_lag; sgn = sign(x)
blk = sqrt(10) * trailing-10d mean of sgn, sampled every 10th day (causal)
sig = sqrt(10) * trailing-10-block mean of blk, ffilled
w = (0.00435/sig_lag) * sig
# ALL: lev = 0.15/sqrt(260 * lagged EWMA63 var of (W.shift(1)*rets)); W *= lev
W = W.loc[start+250d:]; port = (W.shift(1) * simple_rets).sum(axis=1)
equity = cumprod(1 + port)
```
