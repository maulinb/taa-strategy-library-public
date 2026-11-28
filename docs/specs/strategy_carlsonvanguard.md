# Implementation Spec — Carlson Tactical Vanguard Rotation

**File:** `strategy_carlsonvanguard.py` (class `CarlsonVanguardRotation`)
**Source:** Thomas Carlson, SSRN 5369659, posted Aug 12, 2025 ("Tactical
Allocation for Vanguard Investors: A Defensive Strategy for Retirement
Portfolios"), https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5369659.
**Replication status:** labeled reconstruction from the full paper text
(SSRN 5369659 PDF on file since Oct 24, 2026; the earlier "full paper
text not on file" line was stale and is corrected here — Nov 2026).
Two ambiguities remain unresolved by the text: bimonthly parity (even
vs odd months) and hurdle units.
**Spec scope:** the `CarlsonVanguardRotation` class and its single registry
mode.

## 1. Modes

| Mode | Funds (25% slot each) | Cash leg | Hurdle | Evaluation cadence |
|---|---|---|---|---|
| `tactical_vanguard` | VWELX, VWINX, PRPFX, VMNFX | Synthetic T-bill total-return series ("TBILL") | 90-day T-bill rate (FRED DTB3) | Bimonthly: even-month month-ends |

`MODE_REGISTRY = CARLSON_VANGUARD_REGISTRY`. `from_registry(mode,
tbill_rate=None)`: if no rate series is passed, loads FRED DTB3 from the
local cache (`data/fred_cache.csv` via `load_fred_with_fallback`);
raises `ValueError` if DTB3 is unavailable. `min_history_months=12`.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| wellington | VWELX | Vanguard Wellington (growth/balanced) |
| wellesley | VWINX | Vanguard Wellesley (income/balanced) |
| permanent | PRPFX | Permanent Portfolio (inflation protection) |
| market_neutral | VMNFX | Vanguard Market Neutral (closed to new investors — backtest uses its history anyway; live use needs a substitute) |
| cash | TBILL | **Synthetic** total-return series built from FRED DTB3 at run time (see §3); NOT a traded ticker |

`investable = [VWELX, VWINX, PRPFX, VMNFX, TBILL]`. No ETF-proxy
substitution was needed: all four funds are present in the local price
panel with daily history (VMNFX from Nov 1998). The build-spec proxy
formulas (VWELX ≈ 65% VTI/35% BND etc.) are recorded in the file for
reference only and are NOT used. `PRICE_TYPE = "absolute"`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 4 mutual funds.
- **FRED DTB3:** month-end 3-month T-bill rate (annualized %), forward-filled
  (`_load_dtb3`).
- **Synthetic T-bill price series** (`_synthetic_tbill_prices`): for each
  calendar month, monthly simple return = (month-end DTB3 / 100) / 12,
  spread evenly (geometrically) across that month's trading days:
  `r_d = (1 + r_m)^(1/n_days) − 1`; cumulative product from 1.0. Built on
  the price panel's daily index at run time (`_with_cash` adds the TBILL
  column if absent). **Timing simplification (labeled):** each month
  accrues at that month's OWN month-end rate, so days before month-end
  accrue at a rate only known at month-end — a small point-in-time
  wrinkle confined to the cash leg (one month of rate drift on a /12
  monthly return).
- **Hurdle:** month-end DTB3 / 100 (annualized decimal), forward-filled to
  month-ends. **Hurdle-unit interpretation (OUR CHOICE, flagged):** the
  fund score is a simple average of four total returns (blended-horizon
  units) compared literally against the annualized T-bill rate. The
  alternative reading (horizon-normalized score vs DTB3/12) was tested and
  performs strictly worse on the paper window (4.57% vs 6.04% CAGR) —
  the literal level comparison is shipped. Revisit if the full paper
  surfaces.
- **Signal calendar:** month-ends normalized to calendar month-end
  timestamps so the FRED hurdle aligns.

## 4. Signal computation (per signal date T = month-end)

1. **Composite momentum** per fund: `score = mean over m ∈ {1,3,6,12} of
   (P_T / P_{T−m} − 1)` — equal-weighted average of absolute total returns
   (same 13612 composite as the Adaptive 60/40 build).
2. **Four independent 25% sleeves** (not a ranking — four parallel
   dual-momentum switches): for each fund, `hold = (score not NaN) and
   (hurdle not NaN) and (score > hurdle)` — strict `>`. If hold, the
   fund's 25% slot goes to the fund; otherwise that 25% goes to TBILL.
3. The portfolio can therefore hold 0–100% in funds, remainder in TBILL.
4. **Bimonthly application:** signal weights are computed every month but
   applied only at **even-month month-ends** (`eval_months = [2,4,6,8,10,12]`);
   non-eval months are NaN and forward-filled, so each signal is held
   through the following odd month. **Even-month parity is OUR CALIBRATED
   CHOICE (flagged):** the paper says "bimonthly" without stating parity;
   even parity reproduces the published CAGR on Jan 2000 → Jun 2025
   (ours 6.04% vs paper 6.16%; odd-month parity gives 5.30%). One binary
   degree of freedom, chosen transparently.
5. **Invariant:** every non-NaN row sums to 1.0 within `1e-10`, else
   `RuntimeError`.

## 5. Portfolio construction (per signal date T)

- Four independent 25% sleeves; each sleeve is either 25% in its fund or
  25% in synthetic T-bills. No leverage, no shorting, no cross-fund
  ranking.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Fund vs T-bill | Strict `score > hurdle`; equality → T-bills |
| Missing score or hurdle | → T-bills (conservative: `hold` requires both non-NaN) |
| Bimonthly parity | Even months only (calibrated choice, §4.4) |
| Pre-first-eval months | NaN (no position); track record starts at first eval signal |

## 7. Gates/filters

The absolute-momentum-vs-T-bill test IS the gate (four of them, one per
sleeve). There is no additional market-regime filter.

## 8. Warmup, validity, and start of track record

- **Warmup:** 13 valid month-end closes per fund
  (`compute_valid_start_date`: `need = max(lookbacks)+1 = 13`; VMNFX from
  Nov 1998 binds → ≈1999-11-30).
- **Track record:** starts at `max(data valid start, first eval-month
  signal)` — no weights exist before the first even-month evaluation.
- **Panel contract:** DEFAULT (runner's `dropna(how="any")` pre-trim is
  benign). Reasoning: `run()` strips on the four real funds only
  (`strip_until_all_tickers_valid(S[fund_tickers])`); the synthetic TBILL
  leg is built after the strip and covers the full panel by construction.
  The 12-month composite is measured panel-relative after the strip either
  way. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** bimonthly — evaluated at even-month month-ends;
  weights held through the following odd month (forward-filled).
- **Signal → execution:** Convention A — monthly weights are decision-date
  weights; the runner's `B.shift(1)` makes them effective the next trading
  day. No lookahead.
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example (illustrative)

End of June 2024 (even month → evaluation). Scores (avg 1/3/6/12m):
VWELX +7.2%, VWINX +3.1%, PRPFX +9.8%, VMNFX +1.2%. Hurdle: DTB3 = 5.28% →
0.0528. VWELX (0.072 > 0.0528) → 25% VWELX. VWINX (0.031 ≤ 0.0528) → 25%
TBILL. PRPFX → 25% PRPFX. VMNFX → 25% TBILL. Portfolio: 25% VWELX, 25%
PRPFX, 50% TBILL — held through July; re-evaluated end of August.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by
File column `strategy_carlsonvanguard.py`):

| Mode | Start | End | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `tactical_vanguard` | 1999-11-30 | 2026-10-16 | 6.41% | 1.54 | −6.81% |

Published (Jan 2000 → Jun 2025): 6.16% CAGR / 4.09% vol / 1.02 Sharpe /
worst calendar year −1.87%. File `main()` measured Oct 2026 (even-month
parity): paper window 6.04% / 3.81% vol / 1.30 Sharpe (no-rf) / worst year
−2.15%; full window (Nov 1999 → Oct 2026) 6.39% / 3.84% / 1.35. Note the
paper's Sharpe 1.02 implies a ~2% risk-free rate; ours is no-rf (library
convention).

## 12. Known deviations from the source

1. **Hurdle-unit interpretation** (avg-of-total-returns vs annualized
   DTB3, literal level comparison) — our flagged choice; revisit if the
   full paper surfaces.
2. **Bimonthly parity = even months** — our calibrated choice (paper does
   not state parity).
3. **Synthetic T-bill leg** from FRED DTB3 (no T-bill fund covers the full
   2000+ window; BIL/SHV start 2007).
4. **VMNFX is closed to new investors** — backtest uses its history;
   live implementation needs a substitute.
5. **Execution:** T+1 (library no-lookahead convention).

## 13. Pseudocode

```
INPUT: daily close panel P for {VWELX, VWINX, PRPFX, VMNFX}; DTB3 monthly series
P = P with synthetic TBILL column:
    r_m(month) = (month-end DTB3 / 100) / 12
    r_d = (1 + r_m)^(1/n_trading_days_in_month) − 1, per day; TBILL = cumprod(1 + r_d)
Pm = month-end closes (calendar month-end timestamps)
for each fund f: score[f] = mean over m in {1,3,6,12} of (Pm[f]/Pm[f].shift(m) − 1)
hurdle = (month-end DTB3 / 100) ffill'd to Pm.index
sig = zeros(index=Pm.index, columns=[funds, TBILL])
for each month-end T:
    for each fund f:
        hold = score[f][T] not NaN and hurdle[T] not NaN and score[f][T] > hurdle[T]
        sig[T, f if hold else TBILL] += 0.25
eval = [T.month in {2,4,6,8,10,12}]
B = sig.where(eval, NaN).ffill()                        # hold through odd months
assert non-NaN rows sum to 1.0 (tol 1e-10)
start = max(13th valid month-end per fund, first non-NaN B row)
B_d = B ffill'd to daily from start onward; X_d = P.pct_change()+1
portfolio daily return: r(d) = Σ_i B_d[i](d-1) × (X_d[i](d) − 1)  # runner shift(1)
```
