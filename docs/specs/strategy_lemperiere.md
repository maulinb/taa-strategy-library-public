# Implementation Spec — Lempérière et al. (2014) Two-Centuries Trend Following

**File:** `strategy_lemperiere.py` (class `LemperiereTrend`)
**Source:** Lempérière, Deremble, Seager, Potters & Bouchaud (2014),
"Two Centuries of Trend Following," Journal of Investment Strategies 3(3),
pp. 41–61 (Capital Fund Management); open arXiv version
https://arxiv.org/abs/1404.3274 (v1).
**Replication status:** labeled reconstruction — the paper trades futures
(incl. shorts) across 27 contracts; this implementation trades 7 ETFs
long/short or long-only.
**Spec scope:** the three modes in `MODE_REGISTRY`.

## 1. Modes

| Mode | n (EMA decay, months) | Direction | Description |
|---|---|---|---|
| `lemp5_ls` | 5 | Long/short | Paper spec (Eq. 1–2); sum|w| = 1 |
| `lemp5_longonly` | 5 | Long-only | Paper signal; long-only adaptation (paper is long/short) |
| `lemp10_ls` | 10 | Long/short | Paper Table 1 robustness check (n=10 Sharpe 0.76) |

## 2. Universe (exact tickers and roles)

**Ticker roles (identical in all three registry entries):**
- `spy`: `SPY` — US equity (paper: indices)
- `efa`: `EFA` — developed ex-US equity (paper: indices)
- `tlt`: `TLT` — long Treasury (paper: bonds)
- `ief`: `IEF` — intermediate Treasury (paper: bonds)
- `gld`: `GLD` — gold (paper: commodities)
- `dbc`: `DBC` — commodities (paper: commodities)
- `uup`: `UUP` — US dollar (paper: FX)
- `cash`: `BIL` — cash leg (long-only mode's residual; long/short modes hold 0% cash)

The 7 risk assets span the paper's 4 asset classes. `PRICE_TYPE =
"absolute"`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes; the strategy forms its own month-end
  series (`_last_tradable_day_index`: group by calendar month, take the
  last row — actual trading-day month-ends).
- **Common-history gate:** `px_m.dropna()` — month-end signals require the
  full 7-ETF history (DBC inception 2006, UUP 2007 bind).
- **Paper Eq. (1) timing:** the EMA and the volatility estimator are both
  **shifted by one month** — the signal at month-end t excludes p(t)
  ("excluding p(t)" per the paper).
- **Cash leg:** BIL is ffill'd after the track-record start (`compute_valid_start_date` = first date all 7 risk ETFs are valid) since BIL may start later than the ETF universe.

## 4. Signal computation (per month-end T)

With `n` = 5 or 10, `alpha = 1/n`:

1. `EMA(T) = ewm(alpha=1/n, adjust=False).mean().shift(1)` of month-end closes.
2. `sigma_px(T) = ewm(alpha=1/n, adjust=False).mean().shift(1)` of **absolute
   monthly price changes** (`px_m.diff().abs()`).
3. Paper Eq. (1): `s(T) = (C(T) − EMA(T)) / sigma_px(T)` (0-volatility →
   NaN, not infinity).
4. Relative vol for sizing: `vol(T) = sigma_px(T) / C(T)`.

## 5. Position sizing (paper Eq. 2, returns-based translation)

- **Long/short (`lemp5_ls`, `lemp10_ls`):**
  `w_i(T) = sign(s_i(T)) / vol_i(T) / Σ_j (1/vol_j(T))`.
  Sum of absolute weights = 1; each sleeve has equal standalone volatility
  (risk-parity across the 7 ETFs). Cash weight = 0.
- **Long-only (`lemp5_longonly`):** `w_i(T) = (1/vol_i(T) · 1{s_i>0}) /
  Σ_j (1/vol_j(T) · 1{s_j>0})` over positive-signal assets; the residual
  `1 − Σ w_i` sits in BIL. Strict `sign(s) > 0` required for a long.
- **Saturation:** the paper finds P&L saturates for large |signal|; Eq. (2)
  itself uses `sign()`, which the implementation keeps — no extra leverage
  on strong signals.
- Month-ends before the first month-end with all-non-NaN signals are
  zeroed (`B_m.loc[:first] = 0.0`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Zero signal | `sign(0) = 0` → zero weight in long/short; excluded from longs in long-only (strict `> 0`) |
| Zero volatility | → NaN signal (never infinite leverage) |
| Long-only all-negative signals | All risk weights 0 → 100% BIL |

## 7. Warmup, validity, and start of track record

- The EMA/volatility estimators need history: with `adjust=False` EWM they
  are defined from the first observation but are unstable until ~n months
  have passed; the code additionally zeroes everything before the first
  month-end where all 7 signals are non-NaN.
- `compute_valid_start_date` = first date all 7 risk ETFs have valid data
  (BIL ffill'd from there).
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel` — the runner's default contract applies (trim to the
  common valid period). The warmup is self-contained: month-end signals and
  the common-history gate are computed on the received panel, and the EMA
  needs only ~n months of history, which the trimmed panel always provides
  from its start. Signals at any emitted month-end depend only on trailing
  history inside the trimmed panel — pre-trimming does not alter them
  (verified by construction). The track-record start moves with the trim
  date, but no signal value changes.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (full re-allocation every month-end).
- **Signal → execution (Convention A):** `B_d[t]` = target weights decided
  at close t; the runner/consumer applies the single execution shift
  (`res.B.shift(1)` in `main()`). The strategy does not pre-shift.
- **Between signals:** monthly targets are forward-filled daily and held
  constant. No intra-month trading.

## 9. Costs

No explicit cost model. Results are gross of transaction costs and fees.

## 10. Worked example (n=5, long/short, month-end T)

Signals s: SPY +0.8, EFA +0.3, TLT −0.6, IEF −0.2, GLD +1.1, DBC +0.5,
UUP −0.4. Relative vols: SPY 4%, EFA 5%, TLT 3%, IEF 2%, GLD 4%, DBC 6%,
UUP 2.5% → inverse vols 25, 20, 33.3, 50, 25, 16.7, 40 (sum 210).
Weights: SPY +11.9%, EFA +9.5%, TLT −15.9%, IEF −23.8%, GLD +11.9%,
DBC +7.9%, UUP −19.0% (sum|w| = 100%). Long-only variant: longs in
SPY/EFA/GLD/DBC inverse-vol weighted (25+20+25+16.7 = 86.7 → 28.8% /
23.1% / 28.8% / 19.2%), remainder in BIL.

## 11. Reference results (for validation, not for fitting)

Paper (futures): n=5 Sharpe 0.8 / t-stat 5.9 (5.0 de-biased) since 1960;
0.72 / 10.5 (9.8 de-biased) over two centuries; n=2..20 all Sharpe
0.57–0.83 (Table 1).

Our results: the file's `main()` prints per-mode CAGR/Sharpe/MaxDD/t-stat
from `data/taa_prices.csv` (run `python3 strategy_lemperiere.py`); the
paper map (`data/paper_algorithm_map.csv`) carries our-vs-paper on both
windows; validation detail in `research/academic_pre2024_hunt_20261012.md`.
**Re-run before quoting** — no frozen figures are recorded in the file, and
the Oct 12 research-hunt numbers predate the Oct 18 panel-contract change
(§7 argues the strategy is unaffected, but nothing has been regenerated on
the new path).

## 12. Known deviations from the source

1. **7 ETFs vs 27 futures** (7 commodities / 7 bonds / 7 indices / 6 FX) —
   the universe is the builder's mapping to 4 asset classes.
2. **ETF returns instead of futures price changes** (no carry/roll
   mechanics).
3. **Window 2008–2026 vs 1960–2011** (futures) / 1800–2011 (spot).
4. **Long-only variant** is the builder's adaptation (paper is long/short).
5. Execution is next-day (library no-lookahead convention); the paper's
   framing is monthly without an explicit execution rule.

## 13. Pseudocode

```
INPUT: daily adjusted closes P for the 7 risk ETFs + BIL
M = trading-day month-ends of P; require full 7-ETF history (dropna)
n = 5 or 10; alpha = 1/n
EMA = ewm(alpha).mean().shift(1)              # excludes current month
sig = ewm(|Δmonthly closes|, alpha).mean().shift(1)
s = (C - EMA) / sig                            # paper Eq. (1)
vol = sig / C
inv = 1/vol (NaN-safe)
if long/short: w_i = sign(s_i)·inv_i / Σ inv_j; w_cash = 0
else:          w_i = inv_i·1{s_i>0} / Σ_j inv_j·1{s_j>0}; w_cash = 1 - Σ w_i
zero all rows before the first all-non-NaN signal month-end
track record starts at first all-7-valid date; BIL ffill'd
forward-fill w daily; consumer applies B.shift(1) execution lag
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) - 1)
```
