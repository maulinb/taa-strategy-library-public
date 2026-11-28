# Implementation Spec — Man AHL Multi-Speed Trend ("The Need for Speed")

**File:** `strategy_ahlspeed.py` (class `AHLSpeed`)
**Source:** Man AHL, "The Need for Speed in Trend-Following Strategies" (2023), Adi Mackic et al. — double-EWMA crossover ("MAC") trend models at multiple speeds on ~50 liquid futures + FX markets, 1995–2022.
**Replication status:** LABELED RECONSTRUCTION — the paper publishes the speed comparison and its conclusions, NOT the exact MAC construction, the market list, the vol target, or the risk-budgeting mechanics. Every parameterized choice below is a labeled assumption.
**Spec scope:** all 3 registry modes.

## 1. Modes

| Mode | Speeds | MAC spans (fast/slow, trading days) |
|---|---|---|
| `ahlspeed_fast` | ["fast"] | 5 / 20 (~4-week trend-length sensitivity) |
| `ahlspeed_slow` | ["slow"] | 30 / 120 (~24-week) |
| `ahlspeed_blend` | ["fast", "medium", "slow"] | 5/20, 15/60, 30/120 — equal blend of the three sleeves |

`SPEEDS` ladder (assumed): slow span = the paper's published trend-length sensitivity (4w=20d, 12w=60d, 24w=120d); fast span = slow/4 — the paper does not publish the MAC construction.

## 2. Universe (exact tickers and roles)

16 liquid ETF proxies for the paper's ~50 futures + FX universe, in 4 asset classes:
- **equity:** SPY, QQQ, IWM, EFA, EEM
- **bond:** TLT, IEF, TIP, HYG, LQD
- **commodity:** GLD, DBC, USO
- **fx:** FXE, FXY, UUP

`required_tickers()` returns all 16; a missing ticker in the loaded CSV raises `ValueError`. Short futures exposure is proxied by negative ETF weights (no actual shorting). `DATA_SOURCES` additionally lists `ahlspeed_validation.csv` and `taa_prices.csv` as csv data sources.

## 3. Data inputs & point-in-time timing

- **Prices:** in the runner path, the runner supplies a panel of the 16 declared tickers (untrimmed — PIT_MANAGED_UNIVERSE exempts the strategy from pre-trim); in standalone use (`run(None)`), the strategy loads `data/taa_prices.csv` itself and drops calendar (weekend/holiday) rows that are all-NaN for its tickers so month-end signal dates fall on trading days.
- **EWMA is causal:** `ewm(span=…, adjust=False)` values at day d use only data ≤ d — no lookahead.
- **Vol is causal:** 60-day rolling std of daily returns at close d uses returns ≤ d.
- **Signal calendar:** last row of each calendar month in the daily panel (`groupby(to_period("M")).tail(1)`).

## 4. Signal computation (per signal date T = month-end)

Per speed (fast_span, slow_span):
1. **MAC signal:** sig_i(T) = sign(EWMA_fast(P_i)(T) − EWMA_slow(P_i)(T)) ∈ {+1, −1, 0}.
2. **Vol:** vol_i(T) = 60-day rolling std of daily simple returns × √252, floored at 0.02 (VOL_FLOOR) to avoid sizing explosions.
3. **Risk budgeting:** within each of the 4 asset classes, active markets = {finite sig ≠ 0, finite vol, finite price}. Each active market gets weight w_i(T) = sig_i(T) × (TARGET_VOL / 4) / n_active_class / vol_i(T), with TARGET_VOL = 0.10 (assumed, undisclosed) and n_classes = 4. Inactive markets get 0.

**Blend:** `B = sum(speed frames) / len(speeds)` — equal weight per speed sleeve. Total book gross exposure is unbounded by construction (target-vol scaling, not a 100% constraint); long and short legs coexist.

**Trim:** the monthly frame is cut at the first non-zero-signal row (earlier rows discarded, then forward-filled over the full month index).

## 5. Portfolio construction

Vol-scaled, equal risk across the 4 asset classes: each class carries a 2.5% annual-vol budget (10%/4), split equally across its active markets. Within a class, low-vol markets get larger notional weights than high-vol markets (weight ∝ 1/vol). No leverage cap, no net-exposure constraint — the book is dollar-unconstrained; risk is controlled only through the vol targeting.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| EWMA crossover exactly 0 | sign(0) = 0 → market inactive (flat), not a coin flip |
| Vol at the floor | Clipped at 2% annualized → max weight = budget/0.02 |
| Empty class (no active markets) | Class budget unallocated that month (no redistribution) |
| `run_daily_direct` with all-zero frame | `.gt(1e-12).idxmax()` on an all-False series returns the first index silently — degenerate; should raise (code ambiguity, no guard) |
| Runner vs standalone data path | `prices_daily if prices_daily is not None else self._load_prices()` — in the runner the supplied panel is used, NOT the CSV (§8) |

## 7. Gates/filters

None. There is no trend-strength gate, no vol-target throttle, no drawdown stop. The only "filter" is the MAC sign itself (a market with no crossover is flat).

## 8. Warmup, validity, and start of track record

- **Warmup:** dominated by the 60-day vol window and the slow EWMA span (120d for the slow speed); `min_history_months=12`. First live signal in the reference data: 1993-04-30.
- **Track-record start:** the first month-end with any non-zero weight; the daily panel is sliced from that date (`px.loc[start:]`), so no leading-zero rows.
- **Panel contract:** EXEMPT via `PIT_MANAGED_UNIVERSE = True` — the default `prepare_panel` returns the panel untrimmed, and the strategy is excluded from the common-period filter. In the runner it receives the 16-ticker declared panel as-is; standalone it loads `data/taa_prices.csv`.
- **Code follow-up / ambiguity:** `_load_prices()`'s weekend-row cleanup runs ONLY on the CSV path. If the runner's supplied panel contains all-NaN weekend rows for these tickers, `groupby(…).tail(1)` could pick a NaN month-end row (zero signal that month). Verify the runner's panel is trading-days-only for this file, or move the cleanup into the shared path.

## 9. Rebalance schedule & execution timing

- **Frequency:** monthly. Signals computed at the month-end close; monthly weights forward-filled to daily.
- **Execution:** Convention A — `B_d[t]` = weights decided at close t (the code comment is explicit: no internal shift; the runner's `B.shift(1)` applies the one-day lag). No intra-month trading.

## 10. Worked example

Speed = fast (5/20). Month-end T, equity class: SPY sig=+1, vol=16%; QQQ sig=+1, vol=20%; IWM sig=−1, vol=24%; EFA sig=0, EEM sig=+1, vol=18%.
Active = {SPY, QQQ, IWM, EEM} (EFA inactive, sig=0). Class budget each = (0.10/4)/4 = 0.00625.
w_SPY = +1 × 0.00625/0.16 = +3.91%; w_QQQ = +3.13%; w_IWM = −2.60%; w_EEM = +3.47%.
For `ahlspeed_blend`, this frame is averaged with the medium and slow frames for the same month.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched on `File = strategy_ahlspeed.py`), all 1993-04-30 → 2026-10-16:
- `ahlspeed_fast`: **1.09% CAGR / 0.25 Sharpe / −21.19% MaxDD**
- `ahlspeed_slow`: **3.50% CAGR / 0.81 Sharpe / −10.23% MaxDD**
- `ahlspeed_blend`: **2.54% CAGR / 0.68 Sharpe / −9.58% MaxDD**
Crisis windows (measured, standalone `main()`, 2026-10-13): GFC 2008 — fast +11.27%, slow +7.57%, blend +8.58%; COVID Feb–Mar 2020 — fast +9.50%, slow −0.73%, blend +4.12%; 2022 bear — fast +1.48%, slow +9.20%, blend +6.05%. Validation vs the paper is qualitative (fast = best crisis protection in sharp crashes; slow wins sustained trends), not numeric — no published per-speed return figures exist.

## 12. Known deviations

1. **Universe:** 50 futures + FX → 16 ETF proxies (futures data unavailable).
2. **MAC construction:** speed spans (5/20, 15/60, 30/120) assumed; the paper does not publish them.
3. **10% target vol:** assumed; undisclosed.
4. **Equal risk across 4 classes:** our implementation of the paper's risk-parity-style allocation.
5. **Monthly rebalance:** paper's rebalance frequency undisclosed (faster models likely trade more often).
6. **Long/short:** via signed ETF weights, not actual futures positions.

## 13. Pseudocode

```
INPUT: daily panel of the 16 tickers (untrimmed; PIT_MANAGED_UNIVERSE exempt)
M = last row of each calendar month
for each speed (fast_span, slow_span) in mode.speeds:
    ef = ewm(P, span=fast_span, adjust=False); es = ewm(P, span=slow_span, adjust=False)
    sig = sign(ef − es)                                            # causal
    vol = rolling-60d std of daily returns × √252, floored at 0.02 # causal
    for each month-end T in M:
        for each of the 4 asset classes:
            active = markets with finite sig ≠ 0, finite vol, finite price
            each active market i: w_i = sig_i × (0.10/4)/|active| / vol_i
B = average of the speed frames
drop months before the first non-zero row; forward-fill to daily
runner applies one-day execution lag; r(d) = Σ w(d−1)·(P(d)/P(d−1) − 1)
```
