# Algorithm Strat: SPY Band Timer + Out-of-Market (Sadek) — BestFolio, Nov 2026 batch (sadekoom)

Source: Bill Sadek's SPY 200-day band timer with an out-of-market rotation, as catalogued by BestFolio ("SPY Band Timer + Out-of-Market (Sadek)"), strategy page bestfolio.app/strategies/sadek-band-oom; listed in BestFolio, "8 New Strategies for November, Plus 5 From October" (2026-10-26).
Literature: `docs/literature/web/bestfolio-sadek-oom/` (source.md + retrieved page text; NO full-page PDF — no browser/PDF tooling available to this worker, see source.md).
Build: `strategy_sadekoom.py` (promoted from `research/sandbox/sandbox_strategy_sadekoom.py` on 2026-10-31; sandbox copy retained as a record, unchanged). Paper-map row proposed at promotion (coordinator stages it; this spec does not edit the map).
Status: PROMOTED 2026-10-31 (pending coordinator staging/commit — file built, tested, and gated locally, not yet committed). LABELED RECONSTRUCTION, verdict VALIDATED-STRUCTURAL — CAGR matches the published anchor within 0.20pp on the exact published window (11.40% vs 11.6%); Sharpe (−0.07) and MaxDD (+3.26pp shallower) miss in the direction consistent with the labeled inferences (gold/commodities tickers + pre-ETF proxies inferred, methodology sentence truncated). The OOM leg adds +0.69pp CAGR over timer-only. The GLD/DBC inference and the truncated clause must stay disclosed, not silently resolved.
Library context: Oct 31, 2026 post-split full-library run (data_as_of 2026-10-30, `data/final_summary_report.csv`, RUN COMPLETENESS 1683 ran / 0 omitted / 25 quarantined) — this strategy was sandbox-only when that run executed, so it does not appear in that CSV; the validation figures below remain the Oct 27, 2026 standalone validation.

## Data

- `data/taa_prices.csv` (daily Yahoo AdjClose = total-return closes, 1980-01-02 → 2026-10-26) + `data/sadekoom_inputs.csv` via `ensure_cache` (VFSTX/IGSB daily AdjClose; builder `data/pull_sadekoom_inputs.py`, registered in `data/ensure_cache.py`).
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored; the strategy self-loads the two files, splices the legs, and runs daily. No runner-side pre-trim applies.
- Splices (scale at switch, no return jump): SPY = VFINX pre-1993-01-29; AGG = VBMFX pre-2003-09-26; TLT = VUSTX pre-2002-07-26; SHY = VFISX pre-2002-07-26; VPL = EWJ pre-2005-03-10; VGK = EFA pre-2005-03-10; IGSB = VFSTX pre-2007-01-11 (all seven named on the page). Gold = GC=F pre-2004-11-18, GLD after (LABELED INFERENCE). Commodities = ^SPGSCI pre-2006-02-03, DBC after (LABELED INFERENCE). Gold is absent from the OOM ranking before 2000-08-30 (FRED daily LBMA fix unreachable from this environment).
- Cash leg (timer-only mode + OOM remainder): BIL from 2007-05-30; VFISX 1991-10-28 → 2007-05-30; ^IRX 13-week bill yield / 252 per day before 1991-10-28.
- Trading calendar = days the SPY splice trades. Backtest window 1985-10-09 → 2026-10-26 (N = 10,341 trading days; the page reports 10,423 daily NAV observations on the same dates — an 82-observation counting difference, unexplained, immaterial).
- Deviations (from the docstring): (D1) GLD/DBC inferred, not page-confirmed. (D2) Pre-ETF proxies GC=F / ^SPGSCI inferred; gold absent pre-2000-08-30. (D3) OOM score = equal-weight average of 1/3/6/9m returns (combination unstated on the page). (D4) Methodology sentence truncates at "a pick be..." — no extra eligibility filter assumed beyond 9 months of history. (D5) EWJ x0.9 / EFA x1.05 are level factors with no return effect. (D6) Cash splices as above. (D7) Flat 10bp one-way cost; BestFolio's stress scaling to 3x not modeled. (D8) Funds with <9m history excluded from that month's ranking; remainder sits in cash.

## Signals (DAILY timer + MONTHLY OOM re-pick)

- Timer (every trading day): MA3 = 3-day average of SPY closes; MA200 = 200-day average. Ratio = MA3/MA200 − 1. If ratio > +3% → IN (100% SPY). If ratio < −5% → OUT. Otherwise hold the current position (hysteresis, asymmetric bands). Signal at close t sets the position held during day t+1 (next-trading-day execution, house convention). Initial state from the first day's ratio (IN if >+3%, OUT if <−5%, else OUT).
- OOM leg (while OUT only): at each month-end, score each of the 8 funds as the average of its 1/3/6/9-month total returns (month-end closes); rank descending, hold the top 3 equal-weighted (1/3 each), effective the next trading day; re-chosen each month-end. Funds with <9m history are ineligible; if fewer than 3 qualify, the remainder sits in cash (T-bills).
- Costs: 10bp one-way on traded notional (BestFolio convention; stress scaling not modeled).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule |
|---|---|
| `sadekoom` | Timer + OOM (best 3 of 8, monthly re-pick) — headline mode |
| `sadektimer` | Timer-only (T-bills while out) — isolates the OOM leg's contribution |

### Per-mode parameter tables (every `MODE_REGISTRY` entry; shared parameters identical unless listed)

Shared parameters (both modes): timer evaluated DAILY on SPY closes; MA_FAST = 3 days; MA_SLOW = 200 days; IN band +3% (MA3/MA200 − 1 > +0.03 → 100% SPY); OUT band −5% (< −0.05 → leave SPY); otherwise hold current position (hysteresis); signal at close t sets the position held during day t+1 (next-trading-day execution); initial state from the first day's ratio (IN if > +3%, else OUT); cost 10bp one-way on traded notional (stress scaling to 3x NOT modeled); backtest window 1985-10-09 → 2026-10-26; cash leg BIL from 2007-05-30, VFISX 1991-10-28 → 2007-05-30, ^IRX/252 per day before 1991-10-28.

| `sadekoom` parameter | Value |
|---|---|
| `oom` | `True` |
| Out-of-market leg | Best 3 of 8, equal-weighted (1/3 each), re-chosen each month-end, effective next trading day |
| OOM universe (8 roles) | gold (GLD), commodities (DBC), agg (AGG), long_treas (TLT), short_treas (SHY), short_corp (IGSB), europe (VGK), pacific (VPL) |
| OOM score | Mean of 1/3/6/9-month total returns on month-end closes (last trading day of month); funds with < 9 months of history ineligible; if < 3 qualify, remainder in cash |
| Tickers (role → ticker) | spy SPY, gold GLD, commodities DBC, agg AGG, long_treas TLT, short_treas SHY, short_corp IGSB, europe VGK, pacific VPL, cash BIL |
| Splices / proxies | As in Data above (SPY=VFINX pre-1993-01-29; GLD=GC=F pre-2004-11-18 and absent pre-2000-08-30; DBC=^SPGSCI pre-2006-02-03; others as listed) |
| Label | "Timer + OOM (best 3 of 8, monthly re-pick)" |

| `sadektimer` parameter | Value |
|---|---|
| `oom` | `False` |
| Out-of-market leg | None — 100% T-bills (cash leg above) while the timer is out |
| Tickers (role → ticker) | spy SPY, cash BIL |
| Splices / proxies | SPY=VFINX pre-1993-01-29; cash leg as above |
| Label | "Timer-only (T-bills while out)" |
| All other parameters | Identical to `sadekoom` (timer bands, execution, costs, window) |

## Portfolio construction

- In SPY: 100% SPY. Out (OOM mode): 1/3 each in the top-3 OOM funds (+ cash remainder if <3 eligible). Out (timer-only): 100% T-bills. In SPY 80.9% of days; 27 timer flips over the full window.

## Validation (2026-10-27, daily, next-trading-day execution, 10bp cost, 1985-10-09 → 2026-10-26; Sharpe(T-bills) = excess over the cash leg, matching BestFolio's definition)

| Mode | Ours CAGR / Sharpe(T-bills) / Sharpe(0) / MaxDD | Days / Final | Trailing 12m |
|---|---|---|---|
| sadekoom | 11.40% / 0.587 / 0.839 / −34.44% | 10,341 / 84.18x | +15.05% |
| sadektimer | 10.71% / 0.566 / 0.833 / −33.87% | 10,341 / 65.11x | +15.05% |
| SPY buy-and-hold (same window, no costs) | 11.35% / 0.479 / 0.676 / −55.19% | 10,341 / 82.43x | +15.05% |

Published: 11.6% CAGR / 0.66 Sharpe (above T-bills) / −37.7% MaxDD from Oct 1985; trailing 12m +14.23% (2025-10-24 → 2026-10-26). S&P 500 over the same window per BestFolio: 11.8% CAGR / −55.2% MaxDD.

Ours vs published (sadekoom): CAGR −0.20pp ✓, Sharpe −0.07, MaxDD +3.26pp (shallower), trailing 12m +0.82pp. Buy-and-hold MaxDD matches published exactly (−55.19% vs −55.2%), validating the SPY/VFINX price series. OOM leg adds +0.69pp CAGR over timer-only (11.40% vs 10.71%). Trailing 12m is identical (+15.05%) across all three because the timer was in SPY the whole trailing year.

Sensitivity (scratch, not in the file): same-day execution gives 12.04% / 0.643 / −30.01% — CAGR/Sharpe closer to published but MaxDD farther, so execution timing does NOT explain the published −37.7%. The residual MaxDD gap is a spec difference in the OOM leg during the 1987–88 grind (D2/D3/D4), not an execution bug.

Worst drawdown (sadekoom, observed): −34.44%, peak 1987-08-25 → trough 1988-08-22 → recovered 1990-07-16. The 1987 crash: timer was IN SPY, the −5% exit fired only on the Oct 19 close (after a ~−20% day), so the portfolio rode the crash down −33% in two days; OOM legs then drifted while SPY recovered. Second: −26.88% (2022 bear, peak 2022-01-03 → trough 2022-09-26 → recovered 2024-01-25) — the one episode where OOM hurt vs T-bills (timer-only −20.93%). Third: −22.81% (COVID, peak 2020-02-19 → trough 2020-03-18 → recovered 2020-11-16). Contrast — GFC only −17.38% (timer out, OOM rotation worked; window return +21.82%).

Distinct from strategy_200dmadefense.py / strategy_faber12mhigh.py / strategy_aca_daily.py (single-asset 200-day defenses or monthly 12-month rules). No other library/sandbox file runs a DAILY 3-day-vs-200-day hysteresis band timer feeding a monthly best-3-of-8 out-of-market rotation (verified by grep 2026-10-27). The plain "SPY 200-day band timer" (also on BestFolio, T-bills while out) is our timer-only mode.
