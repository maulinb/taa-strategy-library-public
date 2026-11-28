# Algorithm Strat: Vermeulen ACS Ladder at the 100-Day Horizon (100d plain + 100d asymexit20, with 150d controls) — OUR variant of Chris Vermeulen / TheTechnicalTraders.com ACS (vermeulen_100d)

Source: the ladder, hierarchy and trend test are Chris Vermeulen's Adaptive Compounding Strategy (ACS), as published by TheTechnicalTraders.com — hierarchy order from the 2022 Sprott Money interview (stocks, bonds, UUP, UDN, T-bills); performance table: BAN Model Factsheet, Aug 2026 (ACS +945.44% cumulative / MaxDD −5.96%, 2008 → Aug 2026, vendor hypothetical/simulated, unaudited). Vermeulen publishes TWO horizons — a 20-day timing test and a 150-day long-term stage test. **The 100-day horizon is NOT his rule; it is our variant**, built 2026-11-24 for Maulin's follow-up ("The 100 day wasn't so bad", 2026-11-22) after the 2026-11-22 horizon sweep set it aside. Literature and full source discussion: `docs/specs/strategy_vermeulen.md` and the root file `strategy_vermeulen.py`.
Build: `research/sandbox/sandbox_strategy_vermeulen_100d.py` (SANDBOX ONLY — not promoted, no PR; root `strategy_vermeulen.py` untouched). The real-ETF ladder logic is the `VermeulenHorizons` ladder from `research/sandbox/sandbox_strategy_vermeulen_horizons.py` (attempt-36 tree) narrowed to four modes; the from-1995 proxy grading runs through the sibling `VermeulenProxyHorizons` class in `research/sandbox/sandbox_strategy_vermeulen_proxy_horizons.py`.
Status: SANDBOX, graded 2026-11-24, verdict PARTIAL — HOLD (recommendation: keep sandbox-only; promotion is Maulin's call). The 100d modes are labeled reconstructions of a vendor hierarchy at an unpublished horizon — there are no vendor figures for a 100-day variant to validate against.
KNOWN DISCREPANCY (inherited from the parent strategy): the vendor's decision function (scoring, stops, allocation splits) is proprietary and paywalled; the published ACS MaxDD (−5.96%) is not reproduced by ANY mechanical horizon (best mechanical: 150d+asymexit20 −19.39%). The 100d does not close that gap either (−21.30% plain, −20.96% with the fast exit).

## Data

- Real-ETF panel: `data/taa_prices.csv` (daily Yahoo AdjClose = total-return closes), tickers SPY/TLT/UUP/UDN/BIL, truncated to the 2026-11-19 settled close (`LAST_CLOSE`). Panel contract: SELF_LOADING — `run(S)` accepts and ignores `S`; the file self-loads the panel, drops all-NaN weekend/holiday rows and forward-fills before any rolling mean, then drops to the common valid period (no zero-filling through warmup). Inceptions: SPY 1993-01-29, TLT 2002-07-30, UUP/UDN 2007-03-01, BIL 2007-05-30 — the ladder cannot start before late 2007 on real ETFs, which is why the pre-2008 grading uses the proxy panel.
- Proxy panel (from-1995 grading only; built by `research/sandbox/vermeulen_proxy_pre2008_trial.py`, extended with ^IXIC by the sibling proxy file): SPX = ^GSPC (price index, NO dividends — CAGRs are lower bounds, ~2pp/yr understatement), LTT = VUSTX (total return), DXY = DX-Y.NYB, IDXY = synthetic inverse dollar `100 * DXY[0]/DXY`, BIL = synthetic T-bill accrual from ^IRX (daily return = yield/100/252). First common date 1986-05-19 (VUSTX); DXY/^IXIC tails forward-filled to 2026-11-19 exactly as in the trial. **Proxy figures are never compared against real-ETF figures as like-for-like; each panel is graded against its own controls, re-measured in the same run.**
- Costs: gross, 0 bps, both panels (the vendor also excludes fees/slippage but excludes dividends; the real-ETF panel INCLUDES dividends via adjusted closes).

## Signals (MONTHLY, month-end — identical for every mode except the MA length and the exit test)

- At each month-end close t, for each rung compute SMA(ma_days) on daily closes: in-trend iff `Close[t] > SMA[t]` AND `SMA[t] > SMA[t-1]` (price above a RISING moving average — both conditions).
- Walk the hierarchy top-down (SPY → TLT → UUP → UDN → BIL on the real panel; SPX → LTT → DXY → IDXY → BIL on the proxy panel); hold the FIRST in-trend rung at 100%. If no rung is in trend, hold the terminal rung (BIL).
- Asymmetric-exit modes (`exit_ma_days = 20`): entries use the mode's `ma_days` test, but the CURRENTLY HELD rung is kept only while it passes the fast test — price above its RISING 20-day SMA. If the held rung fails the 20d test, the walk continues down the hierarchy using each lower rung's entry (`ma_days`) test. All other rungs always use the entry test.
- First selection: first month-end whose index position ≥ `ma_days` (100d modes: 2007-10-31 real panel; 150d modes: 2008-01-31). Warmup: `min_history_days = ma_days + 5`.
- Execution: weights DECIDED at close t are returned unshifted in `B`; `AlgoResult` applies `B.shift(1)` (Convention A, next-close). Returning pre-shifted weights would double-lag.

## Modes (one row per mode; modes are never collapsed)

### Real-ETF panel — class `VermeulenACS100d` (this file's `MODE_REGISTRY`)

| Mode | Rule |
|---|---|
| `v100_spy` | 100-day ladder: first rung above its rising 100-day SMA, monthly, 100% in that rung (OUR variant) |
| `v100_spy_asymexit20` | 100d entries; held rung exits on the rising-20d test (OUR variant; NEW — never previously run) |
| `v150_spy` | CONTROL: the promoted `acs_spy_150d` rule (150d ladder) |
| `v150_spy_asymexit20` | CONTROL: the promoted `acs_spy_150d_asymexit20` rule (150d entry, 20d exit) |

### Proxy panel — grading modes (run through the sibling `VermeulenProxyHorizons` class)

| Mode | Rule |
|---|---|
| `p_spx_100d` | Proxy twin of `v100_spy` (pre-existing in the sibling registry; re-measured) |
| `p_spx_100d_asymexit20` | Proxy twin of `v100_spy_asymexit20` (NEW; supplied as an injected config in this file's `PROXY_NEW_CONFIGS`) |
| `p_spx_150d` | CONTROL: proxy twin of the promoted 150d (pre-existing) |
| `p_spx_150d_asymexit20` | CONTROL: proxy twin of 150d+asymexit20 (pre-existing) |

### Hybrid modes — class `VermeulenACSHybrid` (this file's `HYBRID_MODE_REGISTRY` + `PROXY_HYBRID_MODE_REGISTRY`; added 2026-11-24)

Combinations of the PLAIN 100d and PLAIN 150d ladders (Maulin: "Can you hybridize Vermeulen's 100 and 150?"). Forms pre-registered before grading. Rung index 0 = equity rung (riskiest) … 4 = terminal cash rung (safest), following the hierarchy order; `r100(t)`, `r150(t)` are the parents' rung indices from their daily Convention-A decision-weight frames, aligned on the union index, forward-filled; the hybrid starts at the first date both parents are fully invested (real: 2008-01-31; proxy: the 150d parent's first selection).

| Mode (real / proxy twin) | Form | Rule |
|---|---|---|
| `v100150_blend5050` / `p_spx_100150_blend5050` | H1 | Daily decision weights = 0.5·B₁₀₀ + 0.5·B₁₅₀ |
| `v100150_agreement` / `p_spx_100150_agreement` | H2 | One-hot at max(r100, r150): the agreed rung when the ladders agree, the SAFER of the two when they disagree |
| `v100150_fastin_slowout` / `p_spx_100150_fastin_slowout` | H3 | Stateful: h starts at r150. If r100(t) < h(t−1) adopt r100 (ENTRY); elif r150(t) > h(t−1) adopt r150 (EXIT); else hold. Entry wins when both fire |
| `v100150_slowin_fastout` / `p_spx_100150_slowin_fastout` | H4 | Mirror of H3: if r100(t) > h(t−1) adopt r100 (EXIT); elif r150(t) < h(t−1) adopt r150 (ENTRY); else hold. Exit wins when both fire |
| `v100150_blend5050_asymexit20` / `p_spx_100150_blend5050_asymexit20` | H5 | H1 decision weights at each month-end; if the blend holds the equity rung and it fails the rising-20d test at that month-end, the whole equity weight moves to the terminal cash rung; adjusted decision weights forward-filled as the parents' B |

Stated simplifications vs the parent modes: H5's overlay transfers to CASH, where the parent asym modes' walk continues down the hierarchy; H3/H4 are evaluated on the daily decision frame (parents change only at month-ends, so this is exactly a month-end state machine).

Hybrid per-mode parameters (all other parameters inherited from the parents: monthly month-end selection, next-close Convention A, gross 0 bps):

| Mode | Parents | `form` | Overlay |
|---|---|---|---|
| `v100150_blend5050` | `v100_spy` + `v150_spy` | blend5050 | — |
| `v100150_agreement` | `v100_spy` + `v150_spy` | agreement | — |
| `v100150_fastin_slowout` | `v100_spy` + `v150_spy` | fastin_slowout | — |
| `v100150_slowin_fastout` | `v100_spy` + `v150_spy` | slowin_fastout | — |
| `v100150_blend5050_asymexit20` | `v100_spy` + `v150_spy` | blend5050_asymexit20 | rising-20d test on SPY at month-ends; equity weight → BIL on failure (fired at 60 of 174 equity-held month-ends) |
| `p_spx_100150_blend5050` | `p_spx_100d` + `p_spx_150d` | blend5050 | — |
| `p_spx_100150_agreement` | `p_spx_100d` + `p_spx_150d` | agreement | — |
| `p_spx_100150_fastin_slowout` | `p_spx_100d` + `p_spx_150d` | fastin_slowout | — |
| `p_spx_100150_slowin_fastout` | `p_spx_100d` + `p_spx_150d` | slowin_fastout | — |
| `p_spx_100150_blend5050_asymexit20` | `p_spx_100d` + `p_spx_150d` | blend5050_asymexit20 | rising-20d test on SPX at month-ends; equity weight → BIL on failure (fired at 130 of 350 equity-held month-ends) |

### Exit-combo modes — class `VermeulenACSExitCombo` (this file's `EXIT_MODE_REGISTRY` + `PROXY_EXIT_MODE_REGISTRY`; added 2026-11-24)

Maulin: "Can you try different exit combos?" — following the hybrid finding that exit-on-either-trips shallows drawdown at a return cost. Eight exit combinations, pre-registered before grading, on BOTH bases (150d primary, 100d secondary) and both panels (32 modes). Only the EQUITY rung's exit trigger varies; entries and every other rung follow the plain ladder on the mode's base horizon.

Mechanization (exact): at each month-end t, the BASE WALK picks the first rung passing the base test (Close > SMA(base) and SMA(base) rising); the STEP-DOWN pick is the base walk's pick when the equity rung is treated as failed (first non-equity rung passing the base test, else BIL). Every trigger is evaluated at month-ends on month-end closes, and can only vacate a HELD equity position (held from the previous month-end) — it never blocks an entry (the same convention as the parent asym modes, whose fast exit test applies to the held rung). Once vacated, the position is the step-down pick and later months are the plain walk until the base walk re-enters equity. Equity-rung tests: Tk(t) = Close above a RISING SMA(k). The battery's selection dates require position ≥ 150 sessions on BOTH bases, so every combo shares the 150d parent's first selection (real 2008-01-31; proxy ~Dec 1986).

| Combo | Rule (equity rung only) |
|---|---|
| X1 `exit50d` | Held equity vacated when T50 fails (asymexit50 restricted to the equity rung) |
| X2 `exiteither100` | Held equity vacated when the OTHER horizon's test fails (150d base: T100; 100d base: T150); re-entry per the plain base rule |
| X3 `exitslope` | Held equity vacated only when Close < SMA(base) AND SMA(base) falling (both legs broken); single-leg failures held through |
| X4 `exitconfirm2` | Held equity vacated only on the SECOND consecutive month-end base-test failure; a pass resets the count |
| X5 `exithyst` | Held equity vacated when T100 or T150 fails; (re-)entry only when BOTH pass (fast out, slow back in) |
| X6 `exitstaged` | Stateless on (T100, T150): equity weight 1 if both pass, 0 if T150 fails (base walk governs), 0.5 if T150 passes but T100 fails — the other 0.5 sits on the step-down pick |
| X7 `exitvix` | Held equity vacated when the base test fails (plain walk) OR ^VIX closes > 30 at the month-end (^VIX from the same panel CSV; exists from 1990-01-02 — inert before that, ^VXO not in the panel) |
| X8 `exitdd10` | Held equity vacated when the base test fails OR the equity close is ≥ 10% below its peak MONTH-END close since entry (peak resets on entry; month-end observation only — a daily-observed stop would trip strictly more often) |

Mode names: real `v150_spy_<combo>` / `v100_spy_<combo>`; proxy twins `p_spx_150d_<combo>` / `p_spx_100d_<combo>`, for `<combo>` in {exit50d, exiteither100, exitslope, exitconfirm2, exithyst, exitstaged, exitvix, exitdd10}.

Exit-combo per-mode parameters (all other parameters inherited from the base ladder: monthly month-end selection, next-close Convention A, gross 0 bps):

| Mode (real / proxy twin) | `base_ma` | `combo` | Extra inputs |
|---|---|---|---|
| `v150_spy_exit50d` / `p_spx_150d_exit50d` | 150 | exit50d | SMA50 test on the equity rung |
| `v150_spy_exiteither100` / `p_spx_150d_exiteither100` | 150 | exiteither100 | T100 |
| `v150_spy_exitslope` / `p_spx_150d_exitslope` | 150 | exitslope | SMA150 level + 1-day slope |
| `v150_spy_exitconfirm2` / `p_spx_150d_exitconfirm2` | 150 | exitconfirm2 | failure counter (2) |
| `v150_spy_exithyst` / `p_spx_150d_exithyst` | 150 | exithyst | T100 + T150 |
| `v150_spy_exitstaged` / `p_spx_150d_exitstaged` | 150 | exitstaged | T100 + T150; weights {0, 0.5, 1} |
| `v150_spy_exitvix` / `p_spx_150d_exitvix` | 150 | exitvix | ^VIX close > 30 |
| `v150_spy_exitdd10` / `p_spx_150d_exitdd10` | 150 | exitdd10 | peak month-end close since entry; 10% |
| `v100_spy_exit50d` / `p_spx_100d_exit50d` | 100 | exit50d | SMA50 test on the equity rung |
| `v100_spy_exiteither100` / `p_spx_100d_exiteither100` | 100 | exiteither100 | T150 |
| `v100_spy_exitslope` / `p_spx_100d_exitslope` | 100 | exitslope | SMA100 level + 1-day slope |
| `v100_spy_exitconfirm2` / `p_spx_100d_exitconfirm2` | 100 | exitconfirm2 | failure counter (2) |
| `v100_spy_exithyst` / `p_spx_100d_exithyst` | 100 | exithyst | T100 + T150 |
| `v100_spy_exitstaged` / `p_spx_100d_exitstaged` | 100 | exitstaged | T100 + T150; weights {0, 0.5, 1} |
| `v100_spy_exitvix` / `p_spx_100d_exitvix` | 100 | exitvix | ^VIX close > 30 |
| `v100_spy_exitdd10` / `p_spx_100d_exitdd10` | 100 | exitdd10 | peak month-end close since entry; 10% |

### Per-mode parameter tables (shared parameters identical unless listed)

Shared (all 8 modes): hierarchy as above per panel; trend test = Close > SMA and SMA rising (both conditions); selection = monthly, last trading day of each calendar month; holding = 100% in the selected rung, terminal rung when nothing trends; `confirm_months` = 1; `freq` = monthly; `monthly_months` = None; `equity_confirm_ma` = None; execution = next-close (Convention A); costs = gross 0 bps.

| Mode | `ma_days` | `exit_ma_days` | First selection (panel) |
|---|---|---|---|
| `v100_spy` | 100 | None | 2007-10-31 (real) |
| `v100_spy_asymexit20` | 100 | 20 | 2007-10-31 (real) |
| `v150_spy` | 150 | None | 2008-01-31 (real) |
| `v150_spy_asymexit20` | 150 | 20 | 2008-01-31 (real) |
| `p_spx_100d` | 100 | None | ~Sep 1986 (proxy; graded from 1995) |
| `p_spx_100d_asymexit20` | 100 | 20 | ~Sep 1986 (proxy; graded from 1995) |
| `p_spx_150d` | 150 | None | ~Dec 1986 (proxy; graded from 1995) |
| `p_spx_150d_asymexit20` | 150 | 20 | ~Dec 1986 (proxy; graded from 1995) |

## Portfolio construction

- Each month hold 100% in the selected rung; weights always sum to 1. Occupancy / rung changes (graded run, 2026-11-24): real panel — `v100_spy` SPY 67.4 / TLT 16.5 / UUP 10.9 / UDN 3.9 / BIL 1.3, 58 changes (3.0/yr); `v100_spy_asymexit20` SPY 50.4 / TLT 19.6 / UUP 15.2 / UDN 9.6 / BIL 5.2, 146 changes (7.7/yr); controls `v150_spy` 40 (2.1/yr), `v150_spy_asymexit20` 145 (7.7/yr). Proxy panel (1995 window) — `p_spx_100d` 111 changes (3.5/yr); `p_spx_100d_asymexit20` 245 (7.7/yr); `p_spx_150d` 79 (2.5/yr); `p_spx_150d_asymexit20` 239 (7.5/yr).
- Runner representation: `run()` returns an `AlgoResult` with `B` = monthly decision weights reindexed/ffilled to the daily index (NOT pre-shifted) and `X` = gross price relatives (`pct_change + 1`, NaN → 1.0), trimmed to start at the first selection date.
- Hybrids (graded run, 2026-11-24): mean daily weights / decision-date weight changes — real panel: `v100150_blend5050` SPY 71.5 / TLT 15.1 / UUP 8.8 / UDN 2.8 / BIL 1.8, 71 changes (3.8/yr); `v100150_agreement` 66.1 / 15.5 / 11.3 / 3.5 / 3.6, 57 (3.0/yr); `v100150_fastin_slowout` 72.3 / 16.2 / 7.6 / 2.9 / 1.1, 37 (2.0/yr); `v100150_slowin_fastout` 70.8 / 15.7 / 8.8 / 4.0 / 0.7, 59 (3.1/yr); `v100150_blend5050_asymexit20` 47.9 / 15.1 / 8.8 / 2.8 / **25.4 BIL**, 135 (7.2/yr). Proxy panel (1995 window): blends SPX ≈ 67 / LTT ≈ 21 / DXY ≈ 7 / IDXY ≈ 3 / BIL ≈ 2, 82–132 changes (2.6–4.2/yr); H5 twins SPX 43.8, BIL 25.6, 229 (7.2/yr). Hybrid B rows sum to 1 on every date; hybrid `run()` returns the same AlgoResult contract, B trimmed to the first both-parents-invested date.

## Validation (2026-11-24 standalone run of the sandbox file, repo panel through 2026-11-19; ALL controls reproduced the 2026-11-22 sweep / trial / from-1995 slice figures exactly — asserted in the file's `__main__`)

Conventions: real-ETF — Sharpe vs zero on daily returns, CAGR on n/252 years. Proxy — Sharpe vs zero on daily returns, CAGR on calendar years (days/365.25, the trial's convention).

### Real-ETF panel — CAGR / Sharpe / MaxDD

| Mode | Published (post-2008) 2008-01-31 → 2026-08-31 | Full → 2026-11-19 | Common 2008-03-31 → 2026-08-31 |
|---|---|---|---|
| `v100_spy` | 10.82% / 0.80 / −21.30% | 10.45% / 0.77 / −21.30% | 10.82% / 0.80 / −21.30% |
| `v100_spy_asymexit20` | 10.84% / 0.86 / −20.96% | 10.61% / 0.85 / −20.96% | 10.80% / 0.86 / −20.96% |
| `v150_spy` (control) | 13.06% / 0.92 / −22.43% | 12.50% / 0.89 / −22.43% | 13.08% / 0.92 / −22.43% |
| `v150_spy_asymexit20` (control) | 11.54% / 0.90 / −19.39% | 11.60% / 0.91 / −19.39% | 11.50% / 0.90 / −19.39% |

### Proxy panel (from 1995) — CAGR / Sharpe / MaxDD

| Mode | 1995 → 2026-11-19 | Pre-2008: 1995 → 2007-12-31 | Post-2008 overlap: 2008-01-01 → 2026-08-31 |
|---|---|---|---|
| `p_spx_100d` | 8.27% / 0.67 / −21.65% | 6.59% / 0.57 / −20.95% | 9.56% / 0.75 / −21.65% |
| `p_spx_100d_asymexit20` | 8.62% / 0.76 / −24.82% | 6.36% / 0.61 / −24.82% | 10.31% / 0.86 / −20.58% |
| `p_spx_150d` (control) | 10.15% / 0.79 / −20.25% | 11.19% / 0.88 / −20.25% | 9.87% / 0.76 / −20.11% |
| `p_spx_150d_asymexit20` (control) | 9.13% / 0.79 / −20.58% | 8.90% / 0.79 / −17.59% | 9.29% / 0.78 / −20.58% |

### Episode evidence (return / in-window MaxDD)

Real-ETF: GFC — `v100_spy` −11.02% / −21.04% vs `v150_spy` +5.82% / −17.05% (the 100d's worst era episode); 2022 — `v100_spy` −1.85% / −13.42% vs `v150_spy` −11.75% / −16.53% (the 100d's best); COVID — asym modes +13.52% / −15.73%, plain modes −2.77% / −18.50% (identical at both horizons); 2011 — plain modes +13.92%, asym modes −6.07% (`v100`) / −3.54% (`v150`) — the fast exit whipsaws the V-recovery at both horizons.
Proxy: dot-com bear — `p_spx_100d` +5.02% vs `p_spx_200d` (prior sweep) +27.37% (the slow-exit prize the 100d forfeits); 2022 — `p_spx_100d` −2.78% / −13.91%, best SPX horizon; LTCM 1998 — plain 100d and 150d identical (−14.61% / −20.25%), asym modes +1.21% / −7.24%.

### Worst drawdown episodes (observed, graded run)

- `v100_spy`: (1) Dec 2014 → Aug 2015, −21.30% (SPY at peak and trough; recovered 2017-07-19) — the 2015-16 grind, not a crash. (2) Dec 2008 → Mar 2009, −21.04%. (3) Feb → Mar 2020, −18.50%.
- `v100_spy_asymexit20`: (1) Jan 2015 → Aug 2015, −20.96% (recovered 2018-01-04). (2) Dec 2008 → Mar 2009, −18.17%. (3) Aug → Oct 2011, −17.23% (new episode created by the fast exit).
- `p_spx_100d_asymexit20`: (1) Jun 2003 → Jun 2006, −24.82% — the worst MaxDD of any SPX mode in the from-1995 study (three-year whipsaw grind; recovered 2008-12-18). (2) Jan 2015 → Aug 2015, −20.58%. (3) Sep 2021 → Jan 2022, −16.29%.

### Hybrid validation (2026-11-24, same run; plain parents re-measured in the same run as controls — real published: `v100_spy` 10.82% / 0.80 / −21.30%, `v150_spy` 13.06% / 0.92 / −22.43%)

Pre-registered pass bar: a hybrid is "worth adding" only if its post-2008 real-ETF Sharpe beats BOTH plain parents (> 0.92) with MaxDD no worse than the better parent's (−21.30%), AND it is not the worst form pre-2008 (proxy PRE2008 Sharpe among the nine graded forms). **No hybrid passes.**

Real-ETF — CAGR / Sharpe / MaxDD:

| Mode | Published (post-2008) | Full → 2026-11-19 | Common |
|---|---|---|---|
| `v100150_blend5050` (H1) | 12.02% / 0.90 / **−19.60%** | 11.70% / 0.88 / −19.60% | 12.03% / 0.90 / −19.60% |
| `v100150_agreement` (H2) | 10.35% / 0.78 / −21.58% | 10.28% / 0.78 / −21.58% | 10.35% / 0.78 / −21.58% |
| `v100150_fastin_slowout` (H3) | 12.56% / 0.90 / −25.56% | 12.00% / 0.86 / −25.56% | 12.57% / 0.90 / −25.56% |
| `v100150_slowin_fastout` (H4) | 11.70% / 0.85 / −20.21% | 11.33% / 0.82 / −20.21% | 11.70% / 0.85 / −20.21% |
| `v100150_blend5050_asymexit20` (H5) | 8.22% / 0.72 / −18.39% | 8.22% / 0.73 / −18.39% | 8.19% / 0.72 / −18.39% |

Proxy (from 1995) — CAGR / Sharpe / MaxDD:

| Mode | 1995 → 2026-11-19 | Pre-2008 | Post-2008 overlap |
|---|---|---|---|
| `p_spx_100150_blend5050` (H1) | 9.27% / 0.76 / −20.88% | 8.92% / 0.75 / −20.25% | 9.78% / 0.78 / −20.88% |
| `p_spx_100150_agreement` (H2) | 8.39% / 0.69 / −21.65% | 8.19% / 0.70 / −20.50% | 8.63% / 0.70 / −21.65% |
| `p_spx_100150_fastin_slowout` (H3) | 9.67% / 0.76 / −22.38% | 10.05% / 0.80 / −22.38% | 9.85% / 0.76 / −22.37% |
| `p_spx_100150_slowin_fastout` (H4) | 9.03% / 0.72 / −30.86% | 10.18% / 0.83 / −20.25% | 8.57% / 0.68 / −30.86% |
| `p_spx_100150_blend5050_asymexit20` (H5) | 7.23% / 0.70 / −18.93% | 7.59% / 0.77 / −14.44% | 6.93% / 0.66 / −18.93% |

Episode evidence: GFC (real, return / in-window MaxDD) — H3 +5.98% / −17.05% ≈ the 150d parent (+5.82%) and far above the 100d (−11.02%); H1 −1.45% / −17.92%; H2 −8.76%. 2022 (real) — H2 **+4.53%** / −9.73%, the best of any form including both parents (100d −1.85%, 150d −11.75%); H1 −6.78% with the shallowest in-window MaxDD of the non-asym forms (−9.95%). Worst episodes: H3's Dec 2008 → Jul 2009 −25.56% is the worst MaxDD of any real-ETF form (fast entries re-bought the 2009 bear rallies while exits waited for the 150d); H4's proxy −30.86% is the worst of the from-1995 study; H5's −18.39% (real) / −14.44% (proxy pre-2008) are the shallowest MaxDDs in their panels/eras, bought with a ~25% mean cash weight.

### Exit-combo validation (2026-11-24, same run; plain parents and asymexit20 re-measured in the same run as controls — real published: `v150_spy` 13.06% / 0.92 / −22.43%, `v150_spy_asymexit20` 11.54% / 0.90 / −19.39%, `v100_spy` 10.82% / 0.80 / −21.30%, `v100_spy_asymexit20` 10.84% / 0.86 / −20.96%; H4 `v100150_slowin_fastout` 11.70% / 0.85 / −20.21%)

Pre-registered pass bar (per base, headline real published window): MaxDD improves by ≥ 2pp vs the plain base at ≤ 0.5pp CAGR cost, OR Sharpe beats the base's. Exits/partials/whipsaws: an exit is a decision month-end where the equity weight goes from > 0 to 0 (partials = falls but stays > 0, X6 only); a whipsaw is an exit re-entered within 60 sessions at a higher equity close.

Real-ETF, 150d base — CAGR / Sharpe / MaxDD; exits/partials/whipsaws (published window):

| Mode | Published | Full | Exits/Part/Whip |
|---|---|---|---|
| `v150_spy_exit50d` (X1) | 9.41% / 0.71 / −23.53% | 9.34% / 0.71 / −23.53% | 35/0/27 |
| `v150_spy_exiteither100` (X2) | 11.12% / 0.81 / −22.43% | 11.03% / 0.81 / −22.43% | 24/0/18 |
| `v150_spy_exitslope` (X3) | 12.68% / 0.85 / −22.43% | 12.12% / 0.82 / −22.43% | 9/0/4 |
| `v150_spy_exitconfirm2` (X4) | 12.44% / 0.81 / −33.72% | 11.88% / 0.78 / −33.72% | 8/0/3 |
| `v150_spy_exithyst` (X5) | 11.15% / 0.82 / −22.43% | 11.06% / 0.82 / −22.43% | 19/0/11 |
| `v150_spy_exitstaged` (X6) | 12.15% / 0.89 / −22.43% | 11.82% / 0.87 / −22.43% | 14/9/8 |
| `v150_spy_exitvix` (X7) | 12.05% / 0.86 / −22.43% | 11.50% / 0.83 / −22.43% | 18/0/12 |
| `v150_spy_exitdd10` (X8) | 13.06% / 0.92 / −22.43% | 12.50% / 0.89 / −22.43% | 14/0/8 (= plain, exactly) |

Real-ETF, 100d base:

| Mode | Published | Full | Exits/Part/Whip |
|---|---|---|---|
| `v100_spy_exit50d` (X1) | 8.73% / 0.68 / −24.73% | 8.68% / 0.67 / −24.73% | 34/0/25 |
| `v100_spy_exiteither100` (X2) | 10.75% / 0.80 / −21.30% | 10.66% / 0.79 / −21.30% | 21/0/12 |
| `v100_spy_exitslope` (X3) | 10.91% / 0.75 / −33.72% | 10.38% / 0.72 / −33.72% | 11/0/3 |
| `v100_spy_exitconfirm2` (X4) | 11.08% / 0.75 / −33.72% | 10.54% / 0.71 / −33.72% | 10/0/4 |
| `v100_spy_exithyst` (X5) | 11.02% / 0.82 / −21.30% | 10.94% / 0.82 / −21.30% | 19/0/11 |
| `v100_spy_exitstaged` (X6) | 12.18% / 0.90 / −21.04% | 11.86% / 0.88 / −21.04% | 14/9/8 |
| `v100_spy_exitvix` (X7) | 10.34% / 0.77 / −21.30% | 10.27% / 0.77 / −21.30% | 22/0/13 |
| `v100_spy_exitdd10` (X8) | 10.82% / 0.80 / −21.30% | 10.74% / 0.80 / −21.30% | 20/0/11 (= plain) |

Proxy — pre-2008 (1995 → 2007) / full 1987-03-02 → 2026-11-19:

| Mode | 150d base: Pre-2008 | 150d base: Full 1987 | 100d base: Pre-2008 | 100d base: Full 1987 |
|---|---|---|---|---|
| X1 exit50d | 10.72% / 0.91 / **−13.84%** | 8.12% / 0.69 / −23.22% | 7.11% / 0.64 / −17.40% | 7.26% / 0.63 / −24.70% |
| X2 exiteither100 | 9.73% / 0.79 / −20.25% | 8.14% / 0.65 / −33.24% | 6.59% / 0.57 / −20.95% | 7.50% / 0.61 / −33.24% |
| X3 exitslope | **13.09% / 0.96** / −20.25% | **10.53% / 0.77** / −33.24% | **10.51% / 0.81** / −20.25% | 8.96% / 0.66 / −33.92% |
| X4 exitconfirm2 | 12.53% / 0.91 / −19.34% | 9.46% / 0.67 / −33.92% | 9.69% / 0.73 / −19.34% | 8.38% / 0.61 / −33.92% |
| X5 exithyst | 8.65% / 0.73 / −21.12% | 7.93% / 0.64 / −33.24% | 7.39% / 0.64 / −20.50% | 7.53% / 0.61 / −33.24% |
| X6 exitstaged | 9.95% / 0.82 / −20.25% | 8.54% / 0.68 / −33.24% | 8.73% / 0.73 / −20.25% | 8.22% / 0.66 / −33.24% |
| X7 exitvix | 10.92% / 0.86 / −20.25% | 8.61% / 0.67 / −33.24% | 6.59% / 0.57 / −20.95% | 7.36% / 0.59 / −33.24% |
| X8 exitdd10 | 11.19% / 0.88 / −20.25% (= plain) | 9.10% / 0.70 / −33.24% (= plain) | 6.59% / 0.57 / −20.95% (= plain) | 7.54% / 0.61 / −33.24% (= plain) |

(Proxy controls on the same windows: plain 150d pre-2008 11.19% / 0.88 / −20.25%, full-1987 9.10% / 0.70 / −33.24%; 150d+asymexit20 pre-2008 8.90% / 0.79 / −17.59%; plain 100d pre-2008 6.59% / 0.57 / −20.95%.)

Episode evidence: X4 (150d base) and X3 (100d base) post a −33.72% real-panel MaxDD — the COVID crash ridden in SPY (peak 2020-02-19 → trough 2020-03-23, SPY at both ends): at the Feb-2020 month-end the failure was unconfirmed (X4) or single-leg (X3), so both held through the fastest crash in the sample. X1 (150d base) creates a new worst episode in the 2015-16 grind (−23.53%, Dec 2014 → Aug 2015) by whipsawing it. Every other 150d-base combo's worst episode is the shared Dec 2008 → Jul 2009 TLT-leg drawdown at exactly −22.43% — no equity-rung exit can shallow it, because the ladder is in bonds when it happens; that is why nothing in this battery dominates asymexit20, whose fast exit applies to the HELD rung (TLT included).

## Verdict

PARTIAL — HOLD. Keep sandbox-only. **Exit-combo addendum (2026-11-24): no exit combo dominates asymexit20 on either base.** On the 150d base 0 of 8 pass the pre-registered bar and every combo's headline MaxDD is −22.43% or worse (the binding episode is a bond-rung drawdown an equity-only trigger cannot touch); X8 is exactly the plain ladder (the 10% trip never binds) and X2 is NOT H4 — H4's edge is its whole-ladder fast exit. On the 100d base, X6 exitstaged (12.18% / 0.90 / −21.04%) and X5 exithyst (11.02% / 0.82) pass on the Sharpe clause, and X6 beats its plain base on all three figures with zero added whipsaws — but X6's MaxDD is still 0.08pp deeper than the 100d asymexit20's, so it does not dominate the benchmark either. The era split is the battery's real finding: pre-2008 the persistence forms (X3 slope, X4 confirm2) are the best forms on both bases and the fast exits (X1) post the shallowest drawdowns, while post-2008 the same persistence rides the COVID crash (−33.72%). X6 (100d base) and X3 (150d base) stay registered as labeled sandbox modes. **Hybrid addendum (2026-11-24): no 100d/150d hybrid passes the pre-registered bar either** — every hybrid's post-2008 Sharpe (0.72–0.90) sits at or below the plain 150d's 0.92; the best form, H1 blend5050 (12.02% / 0.90 / −19.60%), is a near-miss that improves on both parents' drawdowns but not on the 150d's Sharpe. The two parents are the same ladder on the same month-ends, so combination interpolates rather than diversifies. H1 stays registered as a labeled sandbox mode; nothing is promoted. The 100d's post-2008 drawdown edge is real (shallowest plain-horizon MaxDD post-2008; far better 2022) but small (1.13pp vs the plain 150d) and is captured better by the already-promoted 150d+asymexit20 (−19.39%); the 100d costs −2.24pp CAGR post-2008, is the worst horizon pre-2008 (6.59% vs 11.19%), and adding the asym exit — nearly free post-2008, unlike on the 150d — still leaves it behind the 150d pair on CAGR/Sharpe in every era and produces the study's worst pre-2008 drawdown (−24.82%). Full analysis: `~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/vermeulen_100d_2026-11-24.md`.
