# Algorithm Strat: Decision Moose — Global Index Model (weekly CI-rank rotation, 5 modes) — signal-service replication (decisionmoose)

Source: Decision Moose (decisionmoose.com), MooseCalls weekly newsletter; author named as Bill Dirlam by third-party write-ups (Red Dirt Trader, 2008; Quantocracy summary of the CXO review). The flagship Global Index Model ("Index Moose") ranks seven global index ETFs weekly by a proprietary Confidence Index (CI) and holds the single best at 100%, with cash as an in-universe competitor. Literature: `docs/literature/web/decisionmoose/` (source.md with verbatim claims, page copies of the Global Index Model and MooseModels pages, and of CXO Advisory's independent evaluation, Oct 25, 2019).
Build: `research/sandbox/sandbox_strategy_decisionmoose.py` (SANDBOX ONLY — not promoted, no PR).
Status: SANDBOX, graded 2026-11-24, verdict **PARTIAL — labeled reconstruction** (see Validation). The allocation architecture, universe, weekly cadence, CI-is-primary ranking, cash hurdle, TS+ ≥ 60 bullish threshold, PMO sign test and the 20-day channel stop are all published; the exact CI% and TS+ formulas are proprietary and NOT published, so the ranking statistic and the technical-strength score are our reconstructions from the published ingredients (deviations D1–D6 in the build file). Nothing was tuned to the service's track record.

## Data

- Panel: `data/taa_prices.csv` (daily Yahoo AdjClose = total-return closes), tickers SPY/IWM/EFA/EEM/EDV/GLD + BIL, truncated to the 2026-11-19 settled close (`LAST_CLOSE`).
- Panel contract: SELF_LOADING — `run(S)` accepts and ignores `S`; `prepare_panel` passes the runner panel through untouched. The file self-loads the panel, drops all-NaN weekend/holiday rows, forward-fills, then drops to the common valid period (no zero-filling through warmup).
- Cash leg: the site's cash ETF is SGOV, which is not in the panel (inception 2020); the cash leg is **BIL** (D6), whose adjusted close earns the T-bill yield.
- Inceptions: SPY 1993-01-29, IWM 2000-05-26, EFA 2001-08-27, EEM 2003-04-14, GLD 2004-11-18, BIL 2007-05-30, EDV 2008-01-29 — the seven-asset universe cannot start before 2008 on real ETFs. With the ~200-session indicator warmup, the first weekly decision is 2008-08-01; the graded window is **2008-08-01 → 2026-11-19** for every mode.
- Costs: gross, 0 bps (CXO also evaluates the service gross).

## Signals (WEEKLY, week-end close — identical indicator stack for every mode)

Indicators (daily, on adjusted closes), per risky asset:
- **CI proxy (D1/D2):** `EMA10(close)` smoothed price; CI = smoothed price / smoothed price 126 sessions ago − 1 (≈6-month smoothed ROC — the published heart of CI). Only the ranking is used; the published CI% is a relative −100..+100 blend of peer rank and TS and is not reproduced.
- **TS+ proxy (D3):** 20 points each for Close > SMA20, Close > SMA50, Close > SMA200, SMA50 > SMA200, and a positive 126-session log-price regression slope (sign via rolling correlation with time). Bullish threshold 60 is published; the composition is ours.
- **PMO (D4):** standard DecisionPoint formula — 10-day ROC × 10, exponential smoothing factor 2/35, then 2/20. Sign only.
- **RSI:** standard Wilder RSI-14.
- Cash CI: the same smoothed-ROC statistic computed on BIL (the cash hurdle).

Decision day = last trading day of each ISO week, using that close's indicators. Weights DECIDED at close t are returned unshifted in `B`; `AlgoResult` / the runner applies `B.shift(1)` (Convention A, next-close execution).

Weekly pick, by mode:
- `dm_gim_ci`: hold the CI leader if its CI exceeds cash's CI, else BIL.
- `dm_gim_ci_gate` (D5, "walk" reading): walk the CI ranking top-down; hold the first asset with TS+ ≥ 60 AND PMO > 0 AND RSI ≥ 50; if none passes, BIL.
- `dm_gim_ci_leadgate` (D5, "leader" reading): only the CI leader is eligible; hold it if it clears the cash hurdle AND passes the same gate, else BIL.
- Stop modes (`*_stop`): in addition, on any day the held risky asset closes below the lowest close of the prior 20 sessions (new 20-day closing low — the published 20-day price-channel stop), the decided weight becomes BIL until the next weekly decision date re-evaluates.

## Modes (one row per mode; modes are never collapsed)

| Mode | Gate | Stop | Rule summary |
|---|---|---|---|
| `dm_gim_ci` | — | — | CI-rank top-1 vs cash hurdle, weekly |
| `dm_gim_ci_gate` | walk | — | First CI-ranked asset passing TS+/PMO/RSI gate, else cash |
| `dm_gim_ci_gate_stop` | walk | 20d channel | `dm_gim_ci_gate` + mid-week stop to cash |
| `dm_gim_ci_leadgate` | leader | — | CI leader must pass the gate, else cash |
| `dm_gim_ci_leadgate_stop` | leader | 20d channel | `dm_gim_ci_leadgate` + mid-week stop to cash |

Per-mode parameters (all modes share: ROC 126, EMA span 10, TS+ threshold 60, RSI threshold 50, weekly week-end decisions, gross 0 bps): only `gate`, `gate_scope` and `stop` differ, as tabulated. Warmup: `min_history_days = 300`; first decision is the first week-end with all indicators available for all six risky assets.

## Validation (build run 2026-11-24; window 2008-08-01 → 2026-11-19; canonical `perf_stats`)

| Mode | CAGR | Sharpe | MaxDD | Switches/yr |
|---|---|---|---|---|
| `dm_gim_ci` | **10.17%** | **0.48** | −31.91% | 6.3 |
| `dm_gim_ci_gate` | 4.30% | 0.23 | −44.93% | 17.4 |
| `dm_gim_ci_gate_stop` | 3.72% | 0.20 | −42.41% | 20.2 |
| `dm_gim_ci_leadgate` | 3.94% | 0.23 | −35.36% | 15.1 |
| `dm_gim_ci_leadgate_stop` | 3.65% | 0.22 | −34.81% | 15.9 |
| Buy-and-hold SPY (same window) | 11.96% | 0.61 | −47.17% | — |

Published targets and how the reconstruction compares:
- **Switch rate:** the service says "a handful per year"; CXO measured 5.3–7.5/yr. Only `dm_gim_ci` (6.3/yr) matches — the hard-gate readings churn at 15–20/yr, which is itself evidence against them (see Known discrepancy).
- **Site's published annual returns (current model):** 2017 +9.0%, 2018 +5.1%, 2019 −6.5%, 2020 +13.2%, 2021 +11.7%, 2022 −16.3%, 2023 +3.6%, 2024 +5.5%, 2025 +58.7%. Closest mode is `dm_gim_ci`: 2022 −16.7% (vs −16.3% published — near-exact), 2025 +68.5% (vs +58.7% — same gold-led year, ours overshoots), 2018 −4.9% (vs +5.1%), 2019 +5.0% (vs −6.5% — sign miss), 2020 +6.3% (vs +13.2%), 2021 +16.9% (vs +11.7%), 2023 +13.9% (vs +3.6%), 2024 +7.6% (vs +5.5%), 2017 +18.1% (vs +9.0%). Sign agreement 7/9 years; magnitudes differ materially in most years — consistent with a same-architecture, different-formula reconstruction.
- **CXO (context only, NOT like-for-like):** gross CAGR 15.9% vs SPY 8.7% and MaxDD −24.5% over 1996–2019 describe the OLD nine-asset framework and the service's actual published signals (proprietary formula + discretionary-era record), over a window our real-ETF universe cannot cover (EDV starts 2008). Our window's SPY CAGR (11.96%) also differs from CXO's (8.7%) — different eras, no direct comparison is made.
- **Current signal check (qualitative):** at the 2026-11-19 close our snapshot has SPY as the CI-proxy leader (+0.8%) with TS+ proxy 40 (< 60), RSI 31.6 and PMO −0.06 — the same configuration the site published on 11/22/2026 (SPY #1 by CI, TS+ 31%, RSI 24.9, PMO −1.43), and every mode's decided holding is BIL, matching the service's published holding (Cash/SGOV since 11/02/2026). Indicator magnitudes differ (our PMO scale is far smaller); signs and the decision agree.

## Known discrepancy

- The exact CI% and TS+ formulas are proprietary. The published MooseModels description says CI is "a composite of its relative rank among peers and its Technical Strength (TS) reading" — i.e., TS is blended INSIDE CI. Our gated modes instead apply TS+/PMO/RSI as a separate hard gate formalised from one week's decision narrative (D5); both gate readings degrade the model sharply (CAGR 3.7–4.3% vs 10.17% ungated) and triple the switch rate versus the service's published handful per year. Read: the hard gate is almost certainly NOT how the service combines its indicators; the ungated CI-rank mode is the closest faithful reconstruction of the published architecture. The gated modes are kept as documented negative results, not as candidates.
- The service's pre-2020 record (CXO's 15.9%) is not reproducible from public material: it used a different (nine-asset, regional) universe and the unpublished formula, and CXO took the published signals as given. No attempt was made to tune D1–D5 toward it.
- PMO magnitude: our implementation's values are much smaller in absolute terms than the site's published PMO column (e.g. SPY −0.06 vs −1.43 on 2026-11-19); only the sign — the published usage — is relied on.
