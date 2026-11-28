# Algorithm Strat — Adaptive leveraged volatility control (adaptlevvol)

**Source:** Devanathan, Rueter, Boyd, Candes, Hastie, Kochenderfer,
Apoorv, Soronow, and Zamkovsky, arXiv:2603.01298v2 (30 March 2026).
The PDF in this repo is dated 1 April 2026 on the title page. An earlier
note said 2026-08-24. That date is not on this PDF.
PDF: `docs/literature/devanathan_2026_adaptlevvol.pdf`.
**Code:** `strategy_adaptlevvol.py`
**Status:** promoted 2026-11-10 as a **PARTIAL** reproduction of Table 1.
Volatility on 2000-06-08 to 2024-12-31 is 14.79% under the paper's
excess-return convention (Sharpe excess of lagged DFF/252; CAGR, vol,
and max drawdown on the net total return). Closed-loop CAGR 7.97% and
excess Sharpe 0.47 versus Table 1's 8.2% and 0.42. The algorithm was
not changed on promotion.

## 1. The bet

Scale one equity ETF so its volatility stays near a target. A feedback
term watches the strategy's own realized volatility and nudges the
scale when that volatility drifts off target. The open-loop rule, which
uses only the asset's volatility, is the control.

## 2. Universe

IVV only, from the mode registry (`tickers["risky"]`). Cash is not an
ETF. The cash weight is `1 - w` and may be negative. Borrowed cash pays
the same lagged DFF/252 that uninvested cash earns (paper §3.1: the
Federal Funds Effective Rate, including when borrowing). DFF is FRED,
not a price column. If the supplied panel has no DFF column, the rate
is read from `data/litscan_20261108_fred.csv` inside the cash branch.

## 3. Panel contract

`prices_daily` is the IVV close when the caller passes it. `None` loads
the risky name on `self.tickers` through
`ensure_cache("litscan_20261108_prices.csv")` and DFF through
`ensure_cache("litscan_20261108_fred.csv")`.

Rebalance is every session, at the close. The weight on row t of B is
the scale chosen at that close from information through t (equation (1)
is known when `w_t` is set). The runner applies one `B.shift(1)`, so
the scale earns session t+1. There is no inner shift. That matches the
paper's index return `r_k * w_{k-1} + r_rf * c_{k-1}`.

B's columns are the risky ticker and the synthetic cash column `CASH`.
`CASH` is `1 - weight`. X for the risky ticker is the price relative.
X for `CASH` is a synthetic level whose relative equals the lagged
daily DFF rate (`algo_result_from_weights` recognizes the name `CASH`).
Leading rows stay NaN until a finite scale exists. No zero-fill.

## 4. Signal

Equation (1): EWMA variance of squared asset returns, half-life 126,
`beta = exp(-log(2)/126)`, finite-sample factor `(1-beta)/(1-beta^k)`.
Equation (2) is the same EWMA on the gross index return (risky plus
cash, before the trading cost). The target daily volatility is
`0.15 / sqrt(252)`. The scale is equation (5),
`min(exp(kappa) * target / sigma_asset, 1.5)`, floored at 0, and the
cash weight is `1 - scale`.

`kappa_0 = 0`. Open loop (equation (4)) keeps `kappa = 0`. Closed loop
uses equation (6):
`kappa = (1-0.6) * clip(-55 * log(sigma_index / target), -1, 1) + 0.6 * kappa_prev`.
The first 10 weights stay open-loop, then control engages (§3.1: "the
first 10 trading days before engaging control"). A day with no finite
asset volatility does not update the weight.

## 5. Cost

Five basis points times the absolute change from the drifted weight to
the new weight, on days a gross return exists. The runner formula
`B.shift(1)*(X-1)` does not subtract that cost. The paper comparison
uses the net series stored on the result. Do not quote the gross runner
number as Table 1.

## 6. Modes

| Mode | Kind | Cost | Role |
|---|---|---:|---|
| `ivv_control` | closed loop | 5bp | Headline. Table 1 vol-control row. |
| `ivv_openloop` | open loop | 5bp | The paper's open-loop row. |
| `ivv_control_nocost` | closed loop | 0 | Diagnostic. Not a published row. |

Constants are frozen: half-life 126, target 15% annualized, leverage
cap 1.5, gain 55, theta 0.6, first 10 weights open-loop.

## 7. Results

Paper window 2000-06-08 to 2024-12-31. Sharpe is excess of lagged
DFF/252. Max DD is signed.

| Book | CAGR | Vol | Excess Sharpe | Max DD |
|---|---:|---:|---:|---:|
| Closed loop, net, 5bp | 7.97% | 14.79% | 0.468 | -39.47% |
| Table 1 vol-control | 8.2% | 14.9% | 0.42 | 37.1% |
| Open loop, net | 6.84% | 14.93% | 0.394 | -38.79% |
| Table 1 open loop | 6.8% | 14.9% | 0.33 | 38.6% |

Full-sample gross runner print (no 5bp, `compute_stats`): CAGR 8.69%,
Sharpe 0.59, MaxDD -38.13%. That is not the paper comparison.

Verdict: partial. Volatility and the open-loop return match. The
closed-loop excess Sharpe is higher than Table 1 (0.47 versus 0.42)
and the max drawdown is about two points deeper.

## 8. Deviations

D1 Yahoo adjusted IVV versus the paper's series. D2 DFF/252 lagged one
session. Actual/360 did not reproduce the table's IVV excess Sharpe.
D3 The 5bp cost is in the research net series and not in the runner's
B times return. D4 No other asset. The paper's multi-asset extensions
are not this file.

## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against `docs/literature/devanathan_2026_adaptlevvol.pdf`
(title page 1 April 2026, arXiv v2 30 March 2026) and
`strategy_adaptlevvol.py` (the sandbox path at review time).

Verdict: **PASS.** A quant can implement Table 1 from this spec. The
match to the table stays partial.

Promotion (2026-11-10): approved as PARTIAL. The controller was not changed.

Findings:

1. The previous date "2026-08-24" is not on the PDF. Corrected.
   Nice-to-have for the history, required for the citation.
2. Equations (1), (2), (5), and (6), the 10-session open-loop start,
   the borrow rate, and the one-shift lag were only sketched. They are
   now written out. That was blocks-reimplementation; it is closed.
3. The weight frame used to build columns from the literals `IVV` and
   `CASH`. Those names now come from `self.tickers["risky"]` and
   `CASH_COLUMN`. `DATA_SOURCES["yahoo"]` is the registry's risky
   ticker. On the synthetic panel used for the check, every mode's
   net return and B matched the previous curve with max abs diff 0.0,
   inside 1e-9.
4. The 5bp cost is outside `B.shift(1)*(X-1)`. Quoting the gross runner
   print as Table 1 is still wrong. The spec already says so.
5. Not promoted. The 44-ETF cohort is correctly excluded.
## Implementation map

| Piece | Where |
|---|---|
| Registry | `ADAPTLEVVOL_MODE_REGISTRY` |
| Loop | `compute_returns` |
| Entry | `AdaptLevVol.run_daily_direct` |
| Caches | `litscan_20261108_prices.csv`, `litscan_20261108_fred.csv` |
| Net series | `result.net_returns` |
| Gross series | `runner_simple_returns(result)` |

Do not quote the gross series as Table 1. The 5bp cost is applied in
`compute_returns` and is absent from `B.shift(1)*(X-1)`. The risky
column is `self.tickers["risky"]`. The cash column is `CASH_COLUMN`
(`"CASH"`), the synthetic name `algo_result_from_weights` recognizes.
`DATA_SOURCES["yahoo"]` is built from the registry and does not list
the cash column.
