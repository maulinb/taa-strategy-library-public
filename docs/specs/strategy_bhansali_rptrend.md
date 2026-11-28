# Implementation Spec — Bhansali Risk Parity + Carry-Filtered Trend

**File:** `strategy_bhansali_rptrend.py` (class `BhansaliRiskParityTrend`)
**Source:** Vineer Bhansali, Linda Chang, Jeremie Holdom, Matthew Johnson,
Colin Suvak, "Risk Parity with Trend-Following", Journal of Alternative
Investments (2025); open preprint (Jan 30, 2024):
https://www.longtailalpha.com/wp-content/uploads/2025/09/LongTail-Alpha-Risk-Parity-With-Trend-Following.pdf
**Replication status:** VERIFIED replication of the paper's construction,
with labeled ETF-proxy substitutions.
**Spec scope:** both registry modes. NOT the same spec as
`strategy_riskparitytf.py` (Clare et al.): that file uses 1/σ sizing, a
10M MA gate per sleeve, and weights capped at 1.0 (never levered). This
file: covariance-based EQUAL RISK CONTRIBUTION, 15% vol target with
leverage, and a carry-filtered trend sleeve.

## 1. Modes

| Mode | Sleeves |
|---|---|
| `rptrend_full` | stocks + bonds + carry-filtered trend (3 sleeves) |
| `rptrend_notrend` | stocks + bonds only (paper's baseline) |

Shared parameters: `VOL_TARGET = 0.15` (annual), `COV_LOOKBACK_DAYS = 252`,
`TREND_MA_DAYS = 200`, `CARRY_LOOKBACK_DAYS = 252`. Sleeve vol floor 0.5%
(annualized) for ERC inclusion.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| stocks sleeve | SPY (paper: S&P 500 E-mini futures) |
| bonds sleeve | IEF (paper: Bloomberg US Agg; IEF is 7–10y Treasury, slightly longer duration) |
| trend sleeve universe | SPY, EFA, EEM, IEF, TLT, DBC, GLD (paper: 78 liquid futures) |
| carry reference | SHY (1–3y Treasury; cash proxy for the carry calculation) |
| cash leg | TBILL — synthetic 3-month T-bill total-return series from FRED DTB3 (paper: cash at LIBOR−50bps, Appendix Margin Assumptions). BIL the fund starts 2007-05-30, after the 2007-01-31 start, so the synthetic preserves the full window. |

Final investable columns: SPY, EFA, EEM, IEF, TLT, DBC, GLD (sorted).
Cash remainder (1 − sum(B)) earns the T-bill rate via the TBILL leg
(Nov 20, 2026 cash-leg fix; was flat 0%). The remainder is usually
negative (leverage ~3.8x invested gross): a negative TBILL weight
finances the leverage at the T-bill rate.

## 3. Data inputs & point-in-time timing

- Daily adjusted closes of SPY, EFA, EEM, IEF, TLT, DBC, GLD, SHY.
- Monthly signal dates = last trading day of each calendar month (groupby
  Period("M").tail(1)).
- All inputs trailing: 200d MA, 252d total returns, 252d vols, 52w (252d)
  daily-return covariance. Strictly PIT.

## 4. Signal computation (per month-end t)

**Step 1 — carry-filtered trend sleeve** (`_trend_sleeve_returns`):
- `trend_i = sign(close_i(t) − 200d MA_i(t))`
- `carry_i = (252d total return of i) − (252d total return of SHY)`
  (ETF-observable "paid to participate" proxy; paper uses futures-implied
  carry)
- `pos_i = +1` if trend>0 AND carry>0; `−1` if trend<0 AND carry<0;
  **0 otherwise** (disagreement or zero carry → flat). Strict inequalities.
- `w_i = pos_i × (1/vol252_i) / Σ_j |pos_j × (1/vol252_j)|`
  (inverse-252d-vol weighting; all-flat → sleeve earns 0 that month).
- The sleeve is vol-scaled to the 15% target: trailing-52w vol of the
  unscaled sleeve daily returns (PIT); `SV(t) = min(0.15/vol, 3.0)`;
  SV = 0 if vol ≤ 0.5% or non-finite. Paper sleeve vols were 15.4%/15.6%.

**Step 2 — monthly ERC weights** (`_compute_monthly_weights`):
- Sleeve daily return series: stocks = SPY daily returns, bonds = IEF
  daily returns, trend = the vol-scaled sleeve series from Step 1.
- At month-end t, trailing-252d covariance of daily sleeve returns.
  Sleeves with ≤ 0.5% trailing annualized vol are **excluded** for that
  month (e.g. the trend sleeve during its warmup year) instead of breaking
  the solve.
- ERC solve (long-only): SLSQP minimizing Σ (rc_i − mean(rc))² subject to
  Σw = 1, w ≥ 0, where rc_i = w_i (Σw)_i / √(w′Σw). Initial guess =
  inverse-vol. **Falls back to inverse-vol weights if the optimizer fails.**
  (A plain fixed-point iteration is NOT used — it can flip sleeve weights
  negative when a risk contribution goes negative, e.g. 2022.)
- Leverage to the 15% target: `lever = 0.15 / (√(w′Σ_daily w) × √252)`
  (the covariance is daily — it is annualized before scaling).
- Assignment: `B[t, SPY] = w_stocks × lever`; `B[t, IEF] = w_bonds ×
  lever`; `B[t, trend assets] += w_trend × lever × internal_weights(t)`.
  **NOTE the `+=`**: SPY and IEF are in both the stocks/bonds sleeves and
  the trend universe, so the trend sleeve's internal positions ADD to the
  sleeve weights. No leverage cap — mean gross exposure ~381%.

## 5. Portfolio construction

- Levered long-only-at-sleeve-level risk parity (the trend sleeve shorts
  internally). Weights sum ≠ 1 — gross exposure floats with the vol
  target (paper mean weights 64/251/54).
- Monthly rebalance. Financing: the cash remainder (1 − sum(B)) is the
  TBILL leg — idle cash earns the 3-month T-bill rate (synthetic DTB3
  series), and leverage is financed at the T-bill rate via the negative
  TBILL weight (Nov 20, 2026 cash-leg fix; paper: cash at LIBOR−50bps).
  Instrument-level financing (paper: bonds LIBOR+50bps, trend
  LIBOR+100bps) and 5bps/trade costs are still NOT modeled (D3).

## 6. Tie-breaking/edge cases

| Decision | Rule |
|---|---|
| trend or carry exactly 0 | Strict `>`/`<` → flat (0) |
| All trend positions flat | Internal weights stay 0; sleeve earns 0 |
| Sleeve trailing vol ≤ 0.5% | Excluded from that month's ERC solve |
| ERC optimizer fails | Fall back to inverse-vol weights |
| < 252 days of sleeve history | No position that month (warmup) |

## 7. Gates/filters

The carry filter (trend AND carry must agree) is the trend sleeve's gate.
No portfolio-level defensive gate.

## 8. Warmup/validity/start of track record + PANEL CONTRACT declaration

- `min_history_months=14`. `compute_valid_start_date`: 252 + 5 = 257 valid
  daily observations per asset; the track record starts at the max.
- Reference track record starts **2007-01-31** (DBC, inception Feb 2006,
  binds: +257 trading days).
- `run(S)`: strips to the first all-valid date, then `run_daily_direct`.
- **Panel contract:** DEFAULT (runner trims to common valid period). The
  class re-strips internally and needs 257 days of post-strip history, so
  the runner pre-trim destroys nothing the strategy would use — the warmup
  runs on post-inception data either way.

## 9. Rebalance schedule & execution timing

- Monthly. `run_daily_direct`: monthly weights reindexed with forward-fill
  onto the daily index from the valid start date — Convention A
  (`B_d[t]` = weights decided at close t; NO pre-shift; the runner's
  `B.shift(1)` applies the one-day execution lag). The trend sleeve's
  internal daily series uses one `.shift(1)` inside `_trend_sleeve_returns`
  only to align that sub-computation's own Convention A.

## 10. Worked example

At month-end t (rptrend_full), the trend sleeve: SPY trend +1/carry +1,
EFA +1/+1, EEM −1/−1, IEF +1/−1 (disagreement → 0), TLT −1/+1 (→ 0),
DBC +1/+1, GLD −1/−1. Non-zero: SPY +1, EFA +1, EEM −1, DBC +1, GLD −1.
With 252d vols 16%/18%/22%/25%/20%: scores = 1/0.16, 1/0.18, −1/0.22,
1/0.25, −1/0.20; normalize by Σ|·| → e.g. SPY ≈ +0.24, EFA ≈ +0.21,
EEM ≈ −0.17, DBC ≈ +0.23, GLD ≈ −0.19 (sums of |w| = 1). Suppose the
sleeve's trailing-52w vol is 12% → SV = min(0.15/0.12, 3) = 1.25.
ERC across sleeves (illustrative): w = (0.45 stocks, 0.35 bonds,
0.20 trend); ERC port vol 6% ann → lever = 0.15/0.06 = 2.5.
Final: B[t,SPY] = 0.45×2.5 + 0.20×2.5×1.25×0.24 ≈ 1.125 + 0.15 = 1.275
(the `+=` overlap); B[t,IEF] = 0.35×2.5 (+ trend-IEF leg, 0 here);
B[t,EFA] = 0.20×2.5×1.25×0.21 ≈ 0.13, etc.

## 11. Reference results

Oct 17, 2026 full-library run (`data/final_summary_report.csv`), daily,
2007-01-31 → 2026-10-16:

| Mode | CAGR | Sharpe | MaxDD (CSV) |
|---|---|---|---|
| `rptrend_full` | 19.58% | 1.12 | −30.85% ⚠️ |
| `rptrend_notrend` | 16.84% | 0.97 | −40.08% ⚠️ |

⚠️ **MaxDD figures in the CSV are inconsistent with the code's own
behavior.** A single-strategy smoke run executed during spec authoring
(Oct 18, 2026 — exact `main()` path: `load_prices_with_fallback` forced
local, `algo.run(prices)`, equity from `(B.shift(1)×(X−1)).sum()`,
`compute_stats`) reproduced the docstring's drawdowns to the basis point:

| Mode | Window | CAGR | Sharpe | MaxDD (code-verified) |
|---|---|---|---|---|
| `rptrend_full` | 2007-01-31 → 2026-10-18 | 20.27% | 1.17 | **−47.50%** |
| `rptrend_notrend` | 2007-01-31 → 2026-10-18 | 17.76% | 1.03 | **−44.90%** |

(The 2-day-longer window and slightly higher CAGR/Sharpe vs the CSV are
from data through 2026-10-18.) The file's docstring (2026-10-13) reports
rptrend_full 19.75% / 1.12 / −47.50% / 17.6% vol / 381% avg gross exposure —
fully consistent with this smoke run. The CSV's −30.85% / −40.08% do not
match any code path the author could reproduce; no logic change to this
file occurred between Oct 13 and Oct 17 (git log: only the FX-RF3
byte-identical metrics merge). **Treat the code-verified −47.50% /
−44.90% as canonical; the CSV MaxDD column for these two modes is suspect**
(possibly a runner-side equity-construction or checkpoint artifact) and
needs a runner-path investigation before the next full-library report is
published.

Paper reference: stocks+bonds+carry-trend 10.41% / 0.71 (1999–2023, 15% vol
target).

## 11a. Cash-leg fix trial (Nov 20, 2026)

Runner FILE_FILTER trial, panel through 2026-11-20, window
2007-01-31 → 2026-11-20 (start moves to 2007-01-30 post-fix: the first
row is now 100% TBILL instead of all-zero, so the track starts one day
earlier). The cash remainder now earns the synthetic-TBILL rate; the
leverage is financed at the T-bill rate (mean TBILL weight −2.20 full /
−2.47 notre; min −6.34 / −5.63).

| Mode | Before (0% cash) | After (TBILL cash leg) | Δ CAGR |
|---|---|---|---|
| `rptrend_full` (runner) | 19.30% / 1.10 / −30.85% | 15.91% / 0.91 / −34.33% | −3.39pp |
| `rptrend_notrend` (runner) | 16.60% / 0.96 / −40.08% | 13.44% / 0.78 / −40.66% | −3.16pp |
| `rptrend_full` (standalone `main()`) | 20.03% / 1.16 / −47.50% | 15.99% / 0.92 / −49.09% | −4.04pp |
| `rptrend_notrend` (standalone `main()`) | 17.49% / 1.01 / −44.90% | 13.55% / 0.79 / −47.09% | −3.94pp |

The ~3.4–4.0pp CAGR cost is the T-bill rate charged on ~2.2–2.8x
average net borrowing. The paper's own figures include financing, so
this moves our figures toward the paper's. The MaxDD worsens slightly
because the financing drag compounds through the drawdown (worst
episode now Sep 2021 → Oct 2023, −49.09%, not yet recovered, vs
−47.50% to Mar 2023, recovered Oct 2025 pre-fix). Golden regression
(`tests/fixtures/expected/bhansali_rptrend.json`): the fixture panel
yields no invested positions, so the golden now records pure TBILL
accrual (CAGR 0.50%, final equity 1.0193, n_periods 963 unchanged;
invested B columns still all-zero on that panel) instead of flat 1.0
— regenerated with disclosure, per AGENT_PROCEDURES §4.3.

## 12. Known deviations

- D1: Futures → ETF proxies (table in §2).
- D2: Carry = trailing-252d total return minus trailing-252d SHY return
  (paper: futures-implied carry).
- D3: Instrument-level financing NOT modeled (paper: bonds LIBOR+50bps,
  trend LIBOR+100bps; 5bps/trade). The CASH leg is modeled since Nov 20,
  2026: the remainder earns the DTB3 T-bill rate (paper: LIBOR−50bps;
  labeled gap = LIBOR-minus-T-bill spread less 50bps, small), and
  leverage is financed at that rate via the negative TBILL weight.
- D4: Vol target on trailing-52w covariance; paper realized ~16.2% on a
  15% target.
- D5: Sleeves with < 0.5% trailing vol excluded from the ERC solve;
  inverse-vol fallback if SLSQP degenerates.

## 13. Pseudocode

```
INPUT: daily closes for SPY,EFA,EEM,IEF,TLT,DBC,GLD,SHY
S = strip_until_all_tickers_valid(S)
# --- trend sleeve (monthly signals) ---
for each month-end t:
    trend_i = sign(px_i(t) - MA200_i(t))
    carry_i = (px_i(t)/px_i(t-252) - 1) - (SHY(t)/SHY(t-252) - 1)
    pos_i = +1 if trend>0 and carry>0; -1 if trend<0 and carry<0; else 0
    W_trend[t] = pos/vol252 / sum(|pos/vol252|)      # 0 if all flat
    SV[t] = min(0.15 / trailing52w_vol(unscaled_sleeve), 3.0)  # 0 if vol<=0.5%
    Ws[t] = SV[t] * W_trend[t]
# --- ERC (monthly) ---
for each month-end t (need 252d sleeve history):
    live = sleeves with trailing ann vol > 0.5%
    cov = 252d daily-return covariance of live sleeves
    w = SLSQP: min sum((rc-mean(rc))^2) s.t. sum=1, w>=0   # fallback: 1/vol
    lever = 0.15 / (sqrt(w'cov w) * sqrt(252))
    B[t,SPY] = w_stocks*lever; B[t,IEF] = w_bonds*lever
    B[t,trend_universe] += w_trend*lever*Ws[t]     # += : SPY/IEF overlap
B_d = monthly weights ffill onto daily from valid start (Convention A)
X_d = daily relatives; X_d[TBILL] = synthetic DTB3 total-return relatives
B_d[TBILL] = 1 - B_d[invested].sum(axis=1)   # + = idle cash earns T-bill; - = leverage financed at T-bill
RETURN AlgoResult(X_d, B_d)
```
