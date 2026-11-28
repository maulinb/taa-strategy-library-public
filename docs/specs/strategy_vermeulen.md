# Algorithm Strat: Vermeulen ACS 150-Day Hierarchy Ladder — Chris Vermeulen / TheTechnicalTraders.com, 2026 (vermeulen)

Source: Chris Vermeulen's Adaptive Compounding Strategy (ACS), as published by TheTechnicalTraders.com. Performance table: BAN Model Factsheet, Aug 2026, at https://thetechnicaltraders.com/BAN/ (ACS +945.44% cumulative / MaxDD −5.96%, 2008 → Aug 2026; annualised NOT published — ~13.4%/yr derived from the cumulative). Hierarchy order: 2022 Sprott Money interview. 150-day stage test: "Follow the Price and Not the Predictions" (thetechnicaltraders.com). Deep research: `research_notes/vermeulen-technical-traders-deep-researc-20261121-0131/report.md` (21 Nov 2026).
Literature: `docs/literature/web/thetechnicaltraders-acs/` (source.md + page copy; NO full-page PDF — no PDF tool in this environment) and `docs/literature/web/thetechnicaltraders-ban/` (factsheet table).
Build: `strategy_vermeulen.py` (promoted from `research/sandbox/sandbox_strategy_vermeulen.py` on 2026-11-21; sandbox copy retained as the research record, unchanged — it also holds the unpromoted 20-day ladder modes, the 5/20 trend system, the best-effort variant, and the BAN companion file).
Status: PROMOTED 2026-11-21 (PR: see promotion branch `promote/vermeulen-acs-150d-20261121`; Maulin's merge). PARTIAL, LABELED RECONSTRUCTION — NOT an exact replication. Faithful replication is not possible from public material: the decision function (scoring weights, confirmation thresholds, stop/trailing-stop formulae, allocation splits, SPY-vs-QQQ rule) is proprietary and paywalled ($2,999/yr; members receive signals, not the formula). The published figures are the vendor's own hypothetical/simulated model results, unaudited, excluding dividends, fees, slippage and taxes, with no independent replication or audit found; the only independent member evidence is Trustpilot n=3, 3.0/5.
Second mode `acs_spy_150d_asymexit20` added 2026-11-22 on Maulin's order ("If the 20 day is only 1.5pp we should implement that as well") — same ladder, 150-day entry / 20-day exit (OUR construction from the horizon sweep, not a Vermeulen rule). PR: branch `promote/vermeulen-asymexit20-20261122`, for his merge. It is a DIFFERENT RISK PROFILE (MaxDD −19.39% at 11.60% CAGR), not a better strategy: it costs −1.52pp CAGR on the published window for +3.04pp MaxDD. The equity-only 20d-exit middle ground was tested and rejected (12.23% / 0.92 / −21.26% — recovers CAGR but gives back most of the MaxDD benefit).
Third mode `acs_spy_blend5050_100_150` added 2026-11-24 on Maulin's order ("Can you hybridize Vermeulen's 100 and 150?" then the promotion order) — 50/50 blend of the plain 100-day and 150-day ladders (daily decision weights = 0.5·B100 + 0.5·B150). OUR combination from the 2026-11-24 hybrid study (`research/sandbox/sandbox_strategy_vermeulen_100d.py`, class `VermeulenACSHybrid`, form `blend5050`); Vermeulen publishes the ladders, not the blend. PR: branch `promote/vermeulen-h1-20261124`, for his merge (merge after the attempt-38 full run). NO-SHARPE PASS grading: published window 12.02% / 0.90 / −19.60% — MaxDD shallower than BOTH parents (100d −21.30%, 150d −22.43%) with CAGR between them (100d 10.82%, 150d 13.06%), Sharpe 0.90 below the 150d's 0.92. It is a DRAWDOWN-SHAPED RISK PROFILE (MaxDD −19.60% at 12.02% CAGR), not a better strategy: it buys 2.83pp MaxDD vs the plain 150d for 1.04pp CAGR. Root file reproduces the sandbox H1 BIT-IDENTICALLY (equity and B max diff 0.0, verified 2026-11-24). Deliberately NOT promoted: H2 agreement (10.35% / 0.78 / −21.58%), H3 fast-in/slow-out (12.56% / 0.90 / −25.56%), H4 slow-in/fast-out (11.70% / 0.85 / −20.21% — dominated by H1 on both legs), H5 blend + asymexit20 (8.22% / 0.72 / −18.39%), and all eight exit combos X1–X8 on either base (none dominates the asymexit20 terms on the 150d base; the two passes, X5/X6, are on the dominated 100d base). The plain 100d ladder itself stays unpromoted as a standalone mode (dominated by the 150d pair).
KNOWN DISCREPANCY (paper-results rule — stated, not excused): published window 2008-01-31 → 2026-08-31, ours 13.06% CAGR / 0.92 Sharpe / −22.43% MaxDD (+875.30% cumulative) vs published +945.44% cumulative (~13.4%/yr derived) / −5.96% MaxDD. Return matches within ~0.4pp; the MaxDD gap is the missing proprietary scoring/confirmation (D4). It is NOT the stops/targets: the sandbox best-effort variant (published 15% target + 10% trailing stop) performs WORSE (3.67% / −32.97% on the same window).
Library context: the Nov 20, 2026 full-library run (attempt 34, data as of Nov 19) predates this promotion, and attempt 35 (in flight, pinned at cb010aa3) also predates it, so the strategy does not appear in either run's CSV; the validation figures below are the Nov 21, 2026 standalone validation on the repo panel through Nov 19, reproduced bit-identically by the promoted root file. The mode's first dashboard row needs the next full run after merge.

## Data

- `data/taa_prices.csv` (daily Yahoo AdjClose = total-return closes), tickers SPY/TLT/UUP/UDN/BIL, truncated to the 2026-11-19 settled close (`LAST_CLOSE` in the file; the 2026-11-20 rows were partial intraday bars at validation — the published window ends Aug 2026, so the truncation does not affect the published-window comparison).
- Panel contract: SELF_LOADING — the runner's panel is ignored; `run(S)` accepts and ignores `S`. The strategy self-loads the panel, drops all-NaN weekend/holiday rows and forward-fills (D8 — a rolling mean over the raw panel is NaN everywhere otherwise), then drops to the common valid period (BIL inception 2007-05-30 binds). Compute-then-trim ordering: signals are computed on the FULL panel from 2007, and only the WEIGHTS series is trimmed afterwards (to the first selection month, 2008-01-31). Nothing trims the panel before signal computation.
- Universe (5 ETFs, hierarchy order): SPY (stocks) → TLT (long Treasuries) → UUP (US Dollar Index) → UDN (inverse dollar) → BIL (T-bills, terminal rung). BIL adjusted close grows with the T-bill yield — the cash leg earns yield, not zero (standing cash-leg principle).
- Backtest window: first selection month-end 2008-01-31 (first month-end with a full 150-day window); last held day 2026-11-19. N = 4,732 held days.
- Deviations (from the docstring): (D1) FREQUENCY: source trades daily (5–12 signals/yr); we select at month-end — a daily signal can exit mid-month where we cannot. This mode makes only 2.1 rung changes/yr (slower than the source band). (D2) SINGLE RUNG: ACS holds up to 3 positions (paywalled splits); we hold 100% in one rung. (D3) NO STOPS/TARGETS: ACS manages positions with targets/stops (paywalled); this mode holds until the month-end trend test fails — disproved as the main MaxDD cause by the best-effort run. (D4) NO SCORING: the proprietary stage/momentum/volume/sentiment ranking is not public; our only test is the published MA rule — the residual gap. (D5) EQUITY RUNG: SPY fixed (QQQ choice unstated; QQQ 20-day sensitivity stays in the sandbox). (D6) WINDOW: published window 2008 → Aug 2026; ours 2008-01-31 → 2026-08-31 (Jan 2008, SPY −6%, outside). (D7) COSTS: gross, 0 bps; source excludes fees/slippage too but also excludes dividends — ours INCLUDES dividends via adjusted closes (~1.5–2pp/yr tailwind on equity legs). (D8) PANEL QUIRK: all-NaN weekend/holiday rows dropped + ffill before any rolling mean.

## Signals (MONTHLY, month-end)

- At each month-end close, for each rung compute the 150-day SMA and its direction: in-trend iff `Close[t] > SMA150[t]` AND `SMA150[t] > SMA150[t-1]` (price above a RISING moving average — both conditions, as Vermeulen states).
- Walk the hierarchy top-down; hold the FIRST in-trend rung at 100%. If no rung is in trend, hold BIL (terminal rung).
- Execution: weights decided at month-end close t are held during (t, t+1] (the runner applies `B.shift(1)`, Convention A; the returned `B` is the DECIDED weights, unshifted — returning pre-shifted weights would double-lag).
- Costs: none modeled (gross, 0 bps).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule |
|---|---|
| `acs_spy_150d` | Monthly 150-day hierarchy ladder: SPY → TLT → UUP → UDN → BIL, first rung above its rising 150-day SMA, 100% in that rung |
| `acs_spy_150d_asymexit20` | Same ladder and 150-day entry test, but the HELD rung is exited when its price falls below its RISING 20-day SMA (fast exit, slow entry); a rung is never entered on the 20-day test |
| `acs_spy_blend5050_100_150` | 50/50 blend of the plain 100-day and 150-day ladders: at each month-end, half the book in the 100-day ladder's rung and half in the 150-day ladder's rung (decision weights 0.5·B100 + 0.5·B150); first blend selection 2008-01-31 |

### Per-mode parameter tables (every `MODE_REGISTRY` entry; shared parameters identical unless listed)

| `acs_spy_150d` parameter | Value |
|---|---|
| `tickers` (role → ticker) | equity SPY, bond TLT, dollar UUP, inverse_dollar UDN, cash BIL |
| `ma_days` | 150 |
| Trend test | Close > SMA150 and SMA150 rising (both conditions) |
| Selection | Monthly, last trading day of each calendar month; first selection 2008-01-31 (needs a full 150-day window) |
| Holding | 100% in the selected rung; BIL when nothing trends |
| Execution | Next-close (runner `B.shift(1)`, Convention A) |
| Costs | Gross, 0 bps |
| Label | "Vermeulen ACS hierarchy, SPY equity rung, 150-day MA trend test, monthly (labeled reconstruction)" |

| `acs_spy_150d_asymexit20` parameter | Value |
|---|---|
| `tickers` (role → ticker) | equity SPY, bond TLT, dollar UUP, inverse_dollar UDN, cash BIL |
| `ma_days` (entry test) | 150 |
| `exit_ma_days` (held-rung exit test) | 20 |
| Entry test | Close > SMA150 and SMA150 rising (both conditions) — same as `acs_spy_150d` |
| Exit test (held rung only) | Price below its RISING 20-day SMA ends the holding at the next month-end selection; the walk then drops to the next rung passing its 150-day entry test |
| Selection | Monthly, last trading day of each calendar month; first selection 2008-01-31 |
| Holding | 100% in the selected rung; BIL when nothing trends |
| Execution | Next-close (runner `B.shift(1)`, Convention A) |
| Costs | Gross, 0 bps |
| Label | "Vermeulen ACS hierarchy, SPY equity rung, 150-day entry / 20-day exit, monthly (labeled reconstruction, lower-drawdown risk profile)" |

| `acs_spy_blend5050_100_150` parameter | Value |
|---|---|
| `tickers` (role → ticker) | equity SPY, bond TLT, dollar UUP, inverse_dollar UDN, cash BIL |
| `ma_days` (slow ladder) | 150 |
| `blend_ma_days` (fast ladder) | 100 |
| Ladder test (each ladder) | Close > SMA(ma_days) and SMA(ma_days) rising (both conditions) — same as `acs_spy_150d` |
| Blend rule | Monthly decision weights = 0.5·B100 + 0.5·B150 (each parent the plain monthly hierarchy walk); blend starts at the first month-end both ladders hold a rung (2008-01-31) |
| Selection | Monthly, last trading day of each calendar month; first selection 2008-01-31 |
| Holding | 50% in the 100-day ladder's rung + 50% in the 150-day ladder's rung (100% in one rung when both ladders agree); BIL when both ladders agree on nothing trending |
| Execution | Next-close (runner `B.shift(1)`, Convention A) |
| Costs | Gross, 0 bps |
| Label | "Vermeulen ACS hierarchy, SPY equity rung, 50/50 blend of the 100-day and 150-day ladders, monthly (OUR combination — labeled reconstruction, drawdown-shaped risk profile)" |

## Portfolio construction

- Each month hold 100% in the selected rung. Weights always sum to 1. Rung occupancy (2008-01-31 → 2026-11-19): SPY 74.4%, TLT 14.1%, UUP 7.5%, BIL 2.2%, UDN 1.8%; 40 rung changes, 2.1/yr.
- Asymmetric mode occupancy (same window): SPY 52.9%, TLT 19.4%, UUP 14.1%, UDN 7.5%, BIL 6.2%; 145 rung changes, 7.7/yr — the whipsaw tax behind its −1.52pp published-window CAGR cost. Middle ground tested and rejected: equity-only 20-day exit — SPY 52.9%, TLT 23.3%, UUP 14.5%, UDN 6.2%, BIL 3.1%; 124 changes, 6.6/yr; published 12.23% / 0.92 / −21.26% (see Validation).
- Blend mode occupancy (same window, dominant rung — the blend holds two rungs at once, so occupancy is on the dominant rung): SPY 76.7%, TLT 14.5%, UUP 6.6%, UDN 2.2% (BIL never dominant — the blend holds cash only when both ladders agree on it); 39 dominant-rung changes, 2.1/yr. Blend weights take only the values {0, 0.5, 1.0}.
- Runner representation: `run_all_strategies.py` rebuilds returns as `(B.shift(1) * (X − 1)).sum`, so the result MUST carry B/X as decided weights + gross price relatives. `run()` returns an `AlgoResult` with `B` = monthly decision weights reindexed/ffilled to the daily index (NOT pre-shifted) and `X` = gross relatives (`pct_change + 1`, NaN → 1.0). `AlgoResult` computes equity with the same `B.shift(1)` convention, so standalone equity and runner-rebuilt returns agree exactly (max diff 0.00e+00 on the common index, verified Nov 21, 2026; CI test `tests/test_vermeulen.py` asserts it). The first B row is the first selection date (2008-01-31); the runner drops that row via `dropna()` after its own shift, which loses one flat day (return 0) and nothing else.
- Latest decisions: 2026-09-30: SPY; 2026-10-30: SPY; 2026-11-19: UUP — PARTIAL-MONTH selection (the panel ends Nov 19, so November's "month-end" is Nov 19; same partial-month caveat as HAA-Simple — the Nov 13–19 selloff flipped SPY below its rising 150-day MA). The last completed month-end signal (Oct 30) is SPY; the UUP holding earns no returns in this backtest (it applies from Nov 20, beyond the data). Current composition in the runner trial: UUP 100%.
- Latest decisions, asymmetric mode: 2026-08-31: UUP; 2026-09-30: SPY; 2026-10-30: UUP; 2026-11-19: UUP. Last completed month-end signal (Oct 30) is UUP — the fast exit had already left SPY. Current composition in the runner trial: UUP 100% (same partial-month caveat as above).

## Validation (2026-11-21 standalone validation, monthly signals, gross 0 bps, 2008-01-31 → 2026-11-19, repo panel through Nov 19; Sharpe vs zero, daily, n/252 years)

| Mode | Ours CAGR / Sharpe / MaxDD | $1 → | Published window (2008-01-31 → 2026-08-31) |
|---|---|---|---|
| acs_spy_150d | 12.50% / 0.89 / −22.43% | $9.12 | +875.30% cum / 13.06% CAGR / 0.92 Sharpe / −22.43% MaxDD |
| acs_spy_150d_asymexit20 | 11.60% / 0.91 / −19.39% | $7.85 | +657.92% cum / 11.54% CAGR / 0.90 Sharpe / −19.39% MaxDD |
| acs_spy_blend5050_100_150 | 11.70% / 0.88 / −19.60% | $7.98 | +721.18% cum / 12.02% CAGR / 0.90 Sharpe / −19.60% MaxDD |

Trade-off (blend vs plain 150d, published window): CAGR −1.04pp (12.02% vs 13.06%), Sharpe −0.02 (0.90 vs 0.92), MaxDD +2.83pp (−19.60% vs −22.43%); full window: CAGR −0.80pp (11.70% vs 12.50%), Sharpe −0.01 (0.88 vs 0.89), MaxDD +2.83pp. MaxDD is shallower than BOTH parents (100d −21.30%, 150d −22.43%) with CAGR between them (100d 10.82%, 150d 13.06%) — the no-Sharpe PASS grading. Dominant-rung occupancy: SPY 76.7%, TLT 14.5%, UUP 6.6%, UDN 2.2%; 39 dominant-rung changes, 2.1/yr. Episode check: GFC window −1.45% (100d −11.02%, 150d +5.82%); calendar 2022 −6.78% (100d −1.85%, 150d −11.75%). Root file reproduces the sandbox H1 BIT-IDENTICALLY (equity and B max diff 0.0, verified 2026-11-24).

Trade-off (asymmetric vs plain, published window): CAGR −1.52pp (11.54% vs 13.06%), Sharpe −0.02 (0.90 vs 0.92), MaxDD +3.04pp (−19.39% vs −22.43%); full window: CAGR −0.90pp (11.60% vs 12.50%), Sharpe +0.02 (0.91 vs 0.89), MaxDD +3.04pp. 145 rung changes (7.7/yr) vs 40 (2.1/yr); SPY occupancy 52.9% vs 74.4%. A different risk profile, not a better strategy.
Middle ground tested and rejected (2026-11-22): 20-day exit on the EQUITY rung only, symmetric 150-day test for the defensive rungs — published 12.23% / 0.92 / −21.26%, full 12.29% / 0.93 / −21.26%, 124 changes (6.6/yr). It recovers CAGR (+0.69pp vs the full exit) but gives back most of the MaxDD benefit (−21.26% vs −19.39%): the Dec-2008 TLT leg is held through its selloff on the slow test (worst episode −21.26%, Dec 2008 → Jun 2009; 2022 episode −18.12%; Mar 2020 −15.73%). Not strictly better on all three metrics, so not implemented.
Proxy-panel caveat (pre-2008, `research/sandbox/sandbox_strategy_vermeulen_proxy_horizons.py`): the exit costs −1.9pp CAGR pre-2008 (7.05% vs 8.94%) and barely dents the 1987 crash (−32.45% vs −33.24%) — it helps fast-crash regimes and costs in grinding/bull regimes.

Published (TheTechnicalTraders.com, BAN Model Factsheet Aug 2026, 2008 → Aug 2026): ACS +945.44% cumulative (~13.4%/yr derived, not published) / −5.96% MaxDD; SPY +426.00% / −56.47%. Vendor figures are hypothetical/simulated, unaudited, exclude dividends/fees/slippage/taxes, and carry a hindsight disclaimer; no trade list or monthly series is published.
Ours vs published: CAGR −0.4pp (13.06% vs ~13.4% derived) ✓; cumulative +875% vs +945% ✓ (closest of the three sandbox ladder modes); MaxDD −22.43% vs −5.96% ✗ — KNOWN DISCREPANCY, cause D4 (missing proprietary scoring/confirmation), NOT stops/targets (best-effort evidence in the docstring).
Yearly returns: 2009 +1.4%, 2010 +20.9%, 2011 +30.8%, 2012 +4.4%, 2013 +32.3%, 2014 +13.5%, 2015 −4.9%, 2016 +14.8%, 2017 +21.7%, 2018 +2.4%, 2019 +20.8%, 2020 +21.1%, 2021 +28.7%, 2022 −11.2%, 2023 +6.0%, 2024 +24.9%, 2025 +7.7%, 2026 −5.7% (to Nov 19).
Yearly returns, asymmetric mode: 2009 −3.7%, 2010 +20.1%, 2011 +9.5%, 2012 +3.0%, 2013 +29.7%, 2014 +10.4%, 2015 +1.6%, 2016 +9.9%, 2017 +10.4%, 2018 +2.4%, 2019 +27.6%, 2020 +43.3%, 2021 +11.8%, 2022 −10.1%, 2023 +8.2%, 2024 +9.0%, 2025 +10.1%, 2026 +2.7% (to Nov 19).
Runner trial Nov 21, 2026 (`--strategy strategy_vermeulen --skip-preflight --no-plots`, TAA_OFFLINE=1, pandas 3.1.1 venv, exit 0): 1 mode planned, 0 omitted; Vermeulen [acs_spy_150d] 12.48% CAGR / 0.86 Sharpe (runner: CAGR/vol) / −22.43% MaxDD, 2008-01-31 → 2026-11-19, $1 → $9.12, MaxMonthlyDD −17.17%, current composition UUP 100% (partial-month Nov 19 selection — see above). Deltas vs standalone (12.50%/0.89) are the runner's stat conventions (calendar years for CAGR; CAGR/vol for Sharpe), not logic — MaxDD, window, and terminal wealth are identical. SPY Buy & Hold on the same run: 10.42%/0.57/−55.19%.
Runner trial Nov 22, 2026 (same command, after adding `acs_spy_150d_asymexit20`; exit 0): 2 modes planned, 0 omitted; Vermeulen [acs_spy_150d] 12.48% / 0.86 / −22.43% — BIT-IDENTICAL to the stored attempt-36 row, so the existing mode is untouched; Vermeulen [acs_spy_150d_asymexit20] 11.58% / 0.89 / −19.39%, 2008-01-31 → 2026-11-19, Vol 13.03%, MaxMonthlyDD −18.95%, WorstMonth −13.07%, YTD +2.86%, 1YR +6.00%, current composition UUP 100%. Runner-vs-standalone deltas are the same stat conventions as above. SPY Buy & Hold on the same run: 10.42%/0.57/−55.19%.
Runner trial Nov 24, 2026 (`FILE_FILTER="strategy_vermeulen.py" --skip-preflight --no-plots`, TAA_OFFLINE=1, pandas 3.1.1 venv, exit 0): 11 strategies ran, 0 omitted; Vermeulen [acs_spy_150d] 12.48% / 0.86 / −22.43% and Vermeulen [acs_spy_150d_asymexit20] 11.58% / 0.89 / −19.39% — BOTH BIT-IDENTICAL to the Nov 22 trial, so the existing modes are untouched; Vermeulen [acs_spy_blend5050_100_150] 11.68% / 0.85 / −19.60%, 2008-01-31 → 2026-11-19, current composition UUP 100% (partial-month Nov 19 selection — both ladders agree on UUP); last completed month-end signal (Oct 30) was split 50% SPY / 50% UUP (150d SPY, 100d UUP). Runner-vs-standalone deltas are the same stat conventions as above. First dashboard rows for the new mode need the next full run after merge (attempt 38).

Worst drawdowns, asymmetric mode (daily equity curve, observed): (1) Sep 2021 → May 2022, −19.39%, peak 2021-09-02 (SPY) → trough 2022-05-27 (UUP), recovered 2024-03-12: the 2022 grind is now the worst episode — the fast exit cannot help a slow decline. (2) Dec 2008 → Jun 2009, −18.40%, peak 2008-12-30 (TLT) → trough 2009-06-22 (SPY), recovered 2010-04-23: the fast exit left the TLT leg earlier, cutting ~4pp off the plain mode's episode. (3) Aug–Oct 2011, −17.23%, peak 2011-08-19 (TLT) → trough 2011-10-27 (TLT), recovered 2013-03-05. Mar 2020 is not in the top 3 for this mode (SPY exited late Feb 2020).

Worst drawdowns (acs_spy_150d, daily equity curve, observed): (1) Dec 2008 → Jul 2009, −22.43%, peak 2008-12-31 → trough 2009-07-10, recovered 2009-12-24: rotated into TLT at the top of the flight-to-safety rally (TLT −17.9% Dec 31 → Jul 10); BIL April; SPY from May with a June–July pullback. (2) Feb–Mar 2020, −18.50%, peak 2020-02-20 → trough 2020-03-18, recovered 2020-08-03: held SPY into the Feb 20–28 crash leg (−12.1% in six trading days); rotated to TLT Feb 28, which then suffered its own mid-March dislocation (−6.2% Mar 2 → Mar 18). (3) Jan–May 2022, −16.53%, peak 2022-01-04 → trough 2022-05-27, recovered 2023-07-31: SPY legs during the equity selloff with UUP in between; stocks and bonds fell together.
CORRECTION (2026-11-21, rung-verified): the sandbox file's account of episode (1) attributes the drawdown to re-entering SPY in Dec 2008; the rung data shows the mode held TLT Dec 2008 → Mar 2009, BIL in April, SPY only from May. The root file carries the corrected mechanism; the sandbox wording is flagged for correction, not copied.

Distinct from `research/sandbox/sandbox_strategy_vermeulen_ban.py` (BAN-style sector rotation, stays in sandbox) and from the unpromoted sandbox modes (20-day ladders, 5/20 trend system, best-effort ACS). No other library/sandbox file runs this 150-day hierarchy ladder (dedup verified by filename + paper-map grep, 2026-11-21).
