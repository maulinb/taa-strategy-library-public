# Implementation Spec — Research Affiliates Contrarian Factor Timing (2016)

**File:** `strategy_racontrarian.py` (class `RAContrarian`)
**Source:** Arnott, Beck & Kalesnik (2016), "Timing 'Smart Beta'
Strategies? Of Course! Buy Low, Sell High!", Research Affiliates, Sep 2016.
**Replication status:** verified replication of the paper's construction
(ETF-tradable adaptation); paper result NOT reproduced on the short ETF
window (documented negative — see §8).
**Spec scope:** all three registry modes (formation horizons 1/3/5 years).

## 1. Modes

| Mode | Formation lookback | n_hold | Rebalance |
|---|---|---|---|
| `racontrarian_5y` | 5 years | 3 worst | Annual, year-end |
| `racontrarian_3y` | 3 years | 3 worst | Annual, year-end |
| `racontrarian_1y` | 1 year | 3 worst | Annual, year-end |

The 5yr mode is the primary (paper's middle tested horizon). The paper's
10yr horizon is NOT implemented (would leave ~3 years of tradable history:
first signal Dec 2023). All modes hold the 3 WORST trailing performers
equal-weighted (1/3 each).

## 2. Universe (exact tickers and roles)

Six liquid US factor ETFs (per-algorithm role → ticker mapping in
`RACONTRARIAN_ETFS`, copied into each mode's `"tickers"`):

| Role | Ticker |
|---|---|
| value | VLUE (MSCI USA Value Factor) |
| momentum | MTUM (MSCI USA Momentum) |
| small-cap | IJR (S&P SmallCap 600) |
| low-vol | USMV (MSCI USA Minimum Volatility) |
| quality | QUAL (MSCI USA Quality Factor; doubles as the profitability proxy — its index selects on ROE, low leverage, earnings variability) |
| div growth | VIG (Dividend Appreciation) |

No profitability-only or investment-only ETF is used (VFQY/COWZ unavailable
in the price panel); QUAL doubles as the profitability proxy and there is no
investment factor — documented, not silently substituted.
SPY appears in `DATA_SOURCES["yahoo"]` for the benchmark only.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from `data/taa_prices.csv` (self-loaded when
  `S=None` via the `TAA_PRICES` env override; `DATA_SOURCES` also registers
  the 7 yahoo names for the runner). Trading days only
  (`index.weekday < 5`).
- **Signal dates:** the last tradable day of each December
  (`groupby(year).tail(1)`, keeping December months only) — real
  trading-day labels. Trailing partial calendar years (data ending
  mid-year) are excluded: a signal requires a full year-end formation
  endpoint.
- **Formation return:** `C(T) / C(T − L years) − 1` on December year-end
  closes — L full years, matching the paper's annual-rebalance construction.
- **No partial ranks:** a year-end signal fires ONLY if ALL SIX ETFs have a
  valid formation return; otherwise the year is skipped (no NaN warmup
  weights, no zero-filling).

## 4. Signal computation (per year-end T)

1. Formation returns for the six ETFs over the trailing L years.
2. If any of the six is missing → skip year T entirely.
3. Otherwise: rank ascending, hold the 3 WORST (lowest formation return),
   equal weight 1/3 each. (`r.sort_values(ascending=True).head(3)`.)
4. The annual weight frame is trimmed to start at the first signal
   (`self._first_signal`); no zero rows before the first signal.

**Tie-breaking:** not specified in code or docstring; exact ties fall back to
pandas default sort order. (Flag — unlikely to bind on continuous returns.)

## 5. Portfolio construction and execution

- Annual target weights are ffill'd to daily: `B_d[t]` = weights DECIDED at
  close t (Convention A); the runner applies `B.shift(1)`, so the position
  is effective the NEXT trading day. The file's own net equity applies the
  same `B_exec = B_d.shift(1)`.
- **Costs — RESOLVED 2026-11-14 (fill-aware X, #177):** the file computes
  `res.equity_net` with a **2bps half-turnover cost** (`GAMMA = 0.0002`,
  turnover = |ΔB_exec|/2), and the returned `X_d` now encodes the EXACT
  costed daily return uniformly (`X_d[d] = 1 + R[d]/sum(B)`; B rows sum
  to 1.0, long-only), so the runner's `B.shift(1) * (X−1)` reproduces the
  net `equity_net` to machine precision. Previously `X_d`/`B_d` were
  gross and the runner's equity missed the costs.
- The active window is trimmed to the first trade day
  (`active = B_d.sum(axis=1) > 1e-12`).
- `run(S=None)`: if the runner passes a panel it is used (`S[self.etfs]`);
  otherwise `taa_prices.csv` is self-loaded. `required_tickers()` returns
  `[]`.

## 6. Warmup, inception limits, and start of track record

- **Inception binding:** QUAL starts 2013-07-18 (VLUE/MTUM 2013-04-18). No
  weights are emitted until all six ETFs have a full lookback of year-end
  history.
- First signals: **5yr → Dec 2018** (held 2019+); **3yr → Dec 2016**;
  **1yr → Dec 2014**.
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel`.
  The contract is effectively moot: signal validity is enforced internally
  (all-six-valid rule + first-signal trim), so any runner trim is harmless.

## 7. Rebalance schedule

- **Rebalance frequency:** annual, at the last tradable day of December;
  positions held the full year. No intra-year trading.

## 8. Reference results (for validation, not for fitting)

Measured 2026-10-12 (annual rebalance, next-trading-day execution, 2bps
half-turnover), vs annually-rebalanced equal-weight of the same six ETFs
(same execution/costs):

| Mode | Window | CAGR | Sharpe | MaxDD | Value-add vs EW-6 |
|---|---|---|---|---|---|
| `racontrarian_5y` | 2018-12-31 → 2026-10-12 | 16.97% | 0.89 | −37.27% | −0.02pp p.a. |
| `racontrarian_3y` | 2016-12-30 → 2026-10-12 | 14.06% | 0.82 | −37.71% | −0.83pp p.a. |
| `racontrarian_1y` | 2014-12-31 → 2026-10-12 | 14.08% | 0.84 | −38.03% | +0.67pp p.a. |

SPY buy-and-hold over the same windows: 17.44% / 15.40% / 13.83%.

**Honest verdict (docstring):** on the short ETF window the paper's
+2.2pp p.a. contrarian value-add does NOT reproduce — the 5yr primary mode
ties equal-weight (−0.02pp), the 3yr detracts (−0.83pp), only the 1yr adds
(+0.67pp). Regime-bound datapoint (single secular growth/momentum regime),
not a falsification of the 40-year paper result. Directional contrast with
`strategy_factormom.py` (buys winners): the contrarian loser-buying
construction earned ~2.8pp/yr more than winner-chasing on the same
six-factor universe — the paper's core claim holds directionally.

## 9. Known deviations from the source

1. Academic long-short factor portfolios (1977–2016) → 6 liquid long-only
   factor ETFs (no shorting, no academic construction).
2. Universe is 6 factors, not the paper's 8 smart-beta styles (no
   profitability-only or investment-only ETF; QUAL doubles as
   profitability proxy).
3. 1/3/5yr horizons on December year-end closes (10yr infeasible on ETF
   history).
4. Sample starts 2014–2019 (ETF inception bound), not 1977.
5. Equal weight within the bottom-3 vs the paper's rank-based weighting
   (our spec — simple, matches the paper's long-only smart-beta variant).

## 10. Ambiguity flags

1. **Costs (resolved 2026-11-14):** 2bps half-turnover is charged in
   `equity_net` AND encoded into the returned `X_d` (fill-aware X,
   #177), so the runner reproduces the net figure exactly.
2. **Tie-break:** unspecified (pandas default sort); follow the code.
3. `required_tickers()` returns `[]` even though 6 ETFs are mandatory —
   the requirement is enforced inside `_annual_weights`, not via the
   runner's ticker gate.

## 11. Pseudocode

```
INPUT: daily closes P (trading days only) for VLUE,MTUM,IJR,USMV,QUAL,VIG
Y = last tradable day of each December in P (full years only)
for each T in Y:
    form[i] = C_i(T)/C_i(T - Lyr) - 1   for 6 ETFs
    if any of the 6 is NaN:  skip T (no signal)
    losers = 3 lowest form[i];  w[losers] = 1/3 each
B = annual weights, trimmed to first signal
B_d = B ffill'd to daily (decision-date weights, Convention A)
B_exec = B_d.shift(1);  rets = (B_exec * (X_d - 1)).sum(1)
turnover = |ΔB_exec|.sum(1)/2 ;  turnover[0] = 0
equity_net = cumprod((1+rets) * (1 - 0.0002*turnover))   # net figure
```
