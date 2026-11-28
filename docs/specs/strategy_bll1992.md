# Implementation Spec — Brock, Lakonishok & LeBaron (1992) Technical Trading Rules

**File:** `strategy_bll1992.py` (class `BLL1992`)
**Source:** Brock, W., Lakonishok, J. & LeBaron, B. (1992). "Simple
Technical Trading Rules and the Stochastic Properties of Stock Returns."
Journal of Finance 47(5), 1731–1764. https://doi.org/10.1111/j.1540-6261.1992.tb04686.x
**Replication status:** RULE REPLICATION on a different sample — the
paper's rules implemented exactly as specified; tested on SPY 1993–2026
(paper: DJIA 1897–1986). Numeric match not expected; the comparison is
directional (do buy days beat sell days with significance?).
**Spec scope:** all 15 registry modes.

## 1. Modes

| Mode | Rule | (S, L) / N | Band | Label |
|---|---|---|---|---|
| `vma_1_50` | VMA | (1, 50) | 0% | long SPY on buy regime, cash on sell regime |
| `vma_1_50_b1` | VMA | (1, 50) | 1% | |
| `vma_1_150` | VMA | (1, 150) | 0% | |
| `vma_1_150_b1` | VMA | (1, 150) | 1% | |
| `vma_5_150` | VMA | (5, 150) | 0% | |
| `vma_5_150_b1` | VMA | (5, 150) | 1% | |
| `vma_1_200` | VMA | (1, 200) | 0% | |
| `vma_1_200_b1` | VMA | (1, 200) | 1% | |
| `vma_2_200` | VMA | (2, 200) | 0% | |
| `vma_2_200_b1` | VMA | (2, 200) | 1% | |
| `fma_1_50` | FMA | (1, 50), hold 10 | 0% | same signal as VMA, 10-trading-day hold |
| `fma_1_200` | FMA | (1, 200), hold 10 | 0% | same signal as VMA, 10-trading-day hold |
| `trb_50` | TRB | N=50 | 0% | long SPY above 50-day high, cash below 50-day low |
| `trb_150` | TRB | N=150 | 0% | |
| `trb_200` | TRB | N=200 | 0% | |

Mode key for band variants: `vma_{s}_{l}` (0%) / `vma_{s}_{l}_b1` (1%).
Registry `tickers = {"risky": "SPY", "cash": "RF"}` (RF = Ken French daily
risk-free rate series name).

## 2. Universe (exact tickers and roles)

- **Risky:** `SPY` daily closes.
- **Cash:** `RF` — the Ken French daily risk-free rate (1-month T-bill),
  the paper's own excess-return benchmark. Chosen over BIL because BIL
  starts 2007; RF covers the full 1993+ window with no seam.
- Self-loading: `_load_prices()` = `spy_with_rf(taa_prices.csv,
  french_rf_daily.parquet, "RF")`; `run()` ignores the runner panel.

## 3. Data inputs & point-in-time timing

- SPY daily closes; RF daily rate. All signals computed on closes through
  day t; the position is held from t+1 (Convention A).

## 4. Signal computation (per day t)

**VMA(S, L, band)** — variable-length moving-average rule:
- `MA_S(t)` = S-day rolling mean, `MA_L(t)` = L-day rolling mean.
- Buy signal day t: `MA_S(t) > MA_L(t)×(1+band)`; sell: `MA_S(t) <
  MA_L(t)×(1−band)`. 1% band applied symmetrically, per paper.
- Position persists until the opposite signal (paper's "variable length"):
  `state = signal.replace(0, NaN).ffill().fillna(0)`; position = 1 when
  state == 1, else 0. NaN until both MAs are valid (pre-warmup days are
  NaN, not 0 — the first valid day truncates the series).

**FMA(S, L, band, hold=10)** — fixed-length rule: same crossover signal,
but only **fresh** crossovers count (not continuations):
`fresh_buy = buy & ~buy.shift(1)`, `fresh_sell = sell & ~sell.shift(1)`.
A fresh buy sets position 1.0 for exactly 10 trading days
(`active_until = i + 9`); a fresh sell sets 0.0 for 10 days; a new fresh
signal while active **restarts/extends** the 10-day clock. Expired with no
fresh signal → 0.

**TRB(N, band)** — trading-range break: range = past-N-day max/min over
days t−N..t−1 (**excludes t**: `close.shift(1).rolling(N)`, no lookahead).
Buy: `close(t) > hi×(1+band)`; sell: `close(t) < lo×(1−band)`. Position
persists like VMA (variable length). NaN until N valid range days.

All three are long/flat (the paper classifies days long/short; we trade
long SPY / cash so results are implementable).

## 5. Portfolio construction

- `B[risky] = w(t)` (0 or 1), `B[cash] = 1 − w(t)`. Cash accrues the
  French daily RF.
- `X_d[risky]` = SPY close-to-close relatives; `X_d[cash] = 1 + RF_daily`.
- `res.buy_day_mean` / `res.sell_day_mean` attached for the paper's
  Table I/II diagnostic (mean daily return on position==1 vs position==0
  days).

## 6. Tie-breaking/edge cases

| Decision | Rule |
|---|---|
| MA_S exactly equals MA_L×(1±band) | Strict inequalities → no signal (state persists) |
| Close exactly on the N-day high/low | Strict → no signal (state persists) |
| First-ever signal is a sell | `ffill().fillna(0)` → flat until first buy |
| Fresh buy and fresh sell same day | Impossible (buy/sell conditions mutually exclusive) |
| NaN warmup days | Position NaN → series truncated at first valid day |

## 7. Gates/filters

None — the rules themselves are the timing mechanism (long/flat).

## 8. Warmup/validity/start of track record + PANEL CONTRACT declaration

- Warmup = the rule's lookback (L or N days of closes; TRB needs N+1 with
  the shift). Reference starts: (1,50)/FMA(1,50)/TRB(50): **1993-04-12/13**;
  (1,150)/(5,150)/TRB(150): **1993-09-01/02**; (1,200)/(2,200)/FMA(1,200)/
  TRB(200): **1993-11-11/12**.
- **Panel contract:** SELF-LOADING — `run(S)` ignores S; `_load_prices()`
  builds the SPY+RF panel from cache files. The runner's pre-trim has no
  effect.

## 9. Rebalance schedule & execution timing

- Daily signals. Convention A (fixed 2026-10-13): `w[t]` = position
  decided at close t (closes through t); the old in-code `pos.shift(1)`
  was removed and the runner's `B.shift(1)` applies the one-day execution
  lag (previously double-shifted, two-day stale). Standalone `main()`
  applies its own one-day lag explicitly.

## 10. Worked example

Mode `vma_1_50` (band 0). Closes: …, day t−1: MA_1 = 448.2, MA_50 = 447.9 →
448.2 > 447.9 → buy signal; state becomes 1. Day t: MA_1 = 446.0,
MA_50 = 447.5 → 446.0 < 447.5 → sell signal; state becomes 0.
Position series: 1.0 from t−1's close-decision (effective t), 0.0 from t's
close-decision (effective t+1). B: SPY 100% while 1, RF 100% while 0.

## 11. Reference results

Oct 17, 2026 full-library run (`data/final_summary_report.csv`), daily:

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `vma_1_50` | 1993-04-12 → 2026-10-16 | 5.68% | 0.52 | −34.83% |
| `vma_1_50_b1` | 1993-04-12 → 2026-10-16 | 6.39% | 0.57 | −38.45% |
| `vma_1_150` | 1993-09-01 → 2026-10-16 | 8.23% | 0.69 | −28.68% |
| `vma_1_150_b1` | 1993-09-01 → 2026-10-16 | 7.82% | 0.65 | −29.36% |
| `vma_5_150` | 1993-09-01 → 2026-10-16 | 8.78% | 0.73 | −29.14% |
| `vma_5_150_b1` | 1993-09-01 → 2026-10-16 | 9.34% | 0.77 | −25.59% |
| `vma_1_200` | 1993-11-11 → 2026-10-16 | 9.19% | 0.76 | −21.78% |
| `vma_1_200_b1` | 1993-11-11 → 2026-10-16 | 9.54% | 0.79 | −21.29% |
| `vma_2_200` | 1993-11-11 → 2026-10-16 | 9.52% | 0.78 | −22.82% |
| `vma_2_200_b1` | 1993-11-11 → 2026-10-16 | 9.59% | 0.79 | −20.75% |
| `fma_1_50` | 1993-04-12 → 2026-10-16 | 3.41% | 0.54 | −32.07% |
| `fma_1_200` | 1993-11-11 → 2026-10-16 | 2.47% | 0.59 | −22.20% |
| `trb_50` | 1993-04-13 → 2026-10-16 | 7.53% | 0.66 | −29.73% |
| `trb_150` | 1993-09-02 → 2026-10-16 | 8.53% | 0.69 | −22.10% |
| `trb_200` | 1993-11-12 → 2026-10-16 | 9.87% | 0.75 | −29.12% |

Paper (DJIA 1897–1986): mean buy-day return ~+12%/yr, sell-day ~−7%/yr,
buy-sell differences highly significant. The file's `_diagnostics()` prints
the same buy/sell-day statistics on SPY for the directional comparison;
expect attenuation (the literature finds the rules went flat/negative
post-1986). The BLL rules cut SPY's −55.19% MaxDD roughly in half across
the grid at the cost of 1–5pp CAGR vs buy-and-hold.

## 12. Known deviations

1. SPY 1993+ instead of DJIA 1897–1986 (different sample — directional
   comparison only).
2. The paper classifies days long/short; we trade long/flat (cash accrues
   the French daily risk-free rate) so results are implementable.
3. 1% band applied symmetrically, per paper.
4. TRB 1% band variants omitted (same construction, no new information).
5. 2026-10-13 audit fix: removed the in-code `pos.shift(1)`; `B_d[t]` now
   carries the position decided at close t (Convention A).

## 13. Pseudocode

```
INPUT: SPY daily closes, RF daily rate
close = SPY closes (dropna)
VMA: ma_s = rolling(s).mean(); ma_l = rolling(l).mean()
     buy  = ma_s >  ma_l*(1+band); sell = ma_s < ma_l*(1-band)
     state = ffill(signal) with 0-fill; pos = (state==1); NaN pre-warmup
FMA: fresh_buy  = buy  & ~buy.shift(1); fresh_sell = sell & ~sell.shift(1)
     on fresh_buy:  pos=1 for days i..i+9; on fresh_sell: pos=0 for i..i+9
     new fresh signal restarts the 10-day clock; else 0
TRB: hi = close.shift(1).rolling(N).max(); lo = close.shift(1).rolling(N).min()
     buy = close > hi*(1+band); sell = close < lo*(1-band); persist like VMA
pos = pos.loc[first_valid:]
B[risky] = pos (Convention A; runner shifts); B[cash] = 1 - pos
X[risky] = close relatives; X[cash] = 1 + RF
```
