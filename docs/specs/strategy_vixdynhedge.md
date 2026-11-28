# Algorithm Strat: Cloutier (2018) VIX Dynamic Hedge — `vixdynhedge`

Source: Richard Cloutier, "Using VIX to Dynamically Hedge Portfolio
Risk", International Journal of Financial Management 8(3), 2018,
pp. 15-22.
PDF: `docs/literature/cloutier-2018-using-vix-to-dynamically-hedge-portfolio-risk.pdf`
(supplied by Maulin Nov 9, 2026; committed on main as 5323d623).
Build: `research/sandbox/sandbox_strategy_vixdynhedge.py`, promoted
to repo root as `strategy_vixdynhedge.py` on 2026-11-11.
Status: LABELED RECONSTRUCTION, not a replication. The paper's
numbers come from Morningstar Direct INDEX data (Russell 1000, MSCI
EAFE, SG CTA Trend Sub-Index, Credit Suisse Global Macro Replication
Index, Morningstar Market Neutral / Long Bias benchmarks, Barclays
bond indices) that is not in this repo and cannot be downloaded
without a Morningstar Direct licence. This build reproduces the
paper's RULE exactly (Table 2 weights, VIX > 30 + upper-Bollinger
trigger, next-day implementation) on ETF/fund PROXIES for all 17
sleeves (see the proxy map below). Three sleeves have no ETF at all
and use labeled invented proxies.
Verdict: PARTIAL (labeled reconstruction). The rule is verified
against Table 3's trigger structure and every directional claim in
Tables 4-6 replicates on ETF proxies; absolute levels run ~0.4pp
below the paper's overlapping-window CAGRs (known discrepancy, see
Validation).

This is a DAILY strategy, not monthly: the trigger is evaluated on
the daily VIX close and the allocation switch takes effect the next
trading day, exactly as the paper specifies ("Trades were placed ...
the day after VIX ended the day over 30 and above its upper
Bollinger band"). Do not convert it to month-end signals; that
would not be the paper's rule.

## Universe

Exactly 17 sleeves, fixed. The base portfolio is a balanced-growth
blend, 60% growth / 40% fixed income (Global Macro counts as fixed
income in the paper's 60/40 accounting), with real-return
(commodities, REITs, infrastructure) and absolute-return (market
neutral, managed futures, hedged equity, global macro) sleeves.

| Sleeve (role) | Paper index | Proxy ticker in this build |
|---|---|---|
| `gnma` | GNMA 15yr | AGG (no GNMA/MBS ETF in panel; AGG holds ~30% agency MBS) |
| `govt15` | Govt/Credit 1-5yr | SHY |
| `tips` | US TIPS | TIP |
| `commodity` | Bloomberg Commodity | DBC |
| `hy` | Citi HY Market | HYG |
| `globalmacro` | CS Global Macro Repl. | * 50/50 SPY/AGG blend (no ETF exists) |
| `reit` | FTSE NAREIT All Eq. | VNQ |
| `embi` | JPM EMBI Global Div. | EMB |
| `mktneutral` | Morningstar Mkt Neutral | * BIL (cash proxy; market-neutral returns ~ T-bill + spread) |
| `longbias` | Morningstar MSCI Long Bias N America | SPY (directionally long US equity; closest proxy) |
| `eafe` | MSCI EAFE | EFA |
| `eafesc` | MSCI EAFE Small Cap | SCZ |
| `em` | MSCI EM | EEM |
| `r1000` | Russell 1000 | IWB |
| `midcap` | Russell Mid Cap | VO |
| `infra` | S&P Global Infrastructure | * 1/3 XLU + 1/3 XLE + 1/3 XLI (no infrastructure ETF in panel) |
| `cta` | SG CTA Trend Sub-Index | RYMFX (Rydex Managed Futures fund, net of fees; starts 2007-02-22) |

`*` = labeled invented proxy (assumption A4 in the strategy
docstring). The CTA sleeve uses RYMFX, a managed-futures mutual
fund net of fund fees, standing in for the gross SG CTA Trend
index — this is the largest single source of the ~0.4pp CAGR gap
vs the paper. Blends (`BLEND:SPY/AGG`, `BLEND:XLU/XLE/XLI`) are
equal-weighted means of the component daily returns.

Cash leg: there is no separate cash sleeve; the most defensive
holding is BIL as the market-neutral proxy, and the tactical
rotation funds the CTA/GNMA increase by zeroing five sleeves.

## Data inputs

- Pinned daily panel `data/vixdynhedge_daily.csv` (18 ETF/fund
  proxies + `^IRX` + `^VIX`, daily closes 1990-01-02 -> 2026-11-02,
  9,283 rows; seeded 2026-11-11 from the sandbox pinned panel
  `research/sandbox/data/vixdynhedge_daily.csv`, md5
  `89cd07de48bb96b265a885ee47b2f1e0`). The strategy is SELF_LOADING
  (`SELF_LOADING = True`): `run()` ignores the runner panel and
  loads the pinned panel itself. `DATA_SOURCES` declares
  `csv: ["vixdynhedge_daily.csv"]` and empty yahoo/fmp/fred/parquet.
- If the pinned panel is deleted, the loader rebuilds it from the
  repo caches `data/taa_prices.csv` (ETF proxies + `^IRX`) and
  `data/vix_cache.csv` (`^VIX`) and re-pins it — no live downloads,
  no FMP (FMP at 98.6% of plan limit). If a cache or a ticker is
  missing it fails LOUDLY (`FileNotFoundError` / `ValueError`
  naming the file or ticker) — never silently degrades or
  zero-fills.
- Price type: split/dividend-adjusted closes (total return).
  Returns are daily simple returns (`pct_change`).
- Evaluation window: 2007-12-20 -> 2016-06-30 (n = 2,147 trading
  days), the paper window shortened by proxy availability (EMB
  incepts 2007-12-19), so the paper's 2002-2007 episodes are out of
  sample for this build. `min_history_days = 20` (Bollinger warmup).
- 0 bps costs (the paper is also gross).

## Signal computation

All signals are computed from daily closes. No intraday data, no
forecasts, no lookahead: signal[t] uses only closes through t.

1. Upper Bollinger band: 20-trading-day SMA of the VIX close plus
   2 standard deviations (pandas rolling std, ddof=1,
   min_periods=20). The 20-day lookback is NOT stated in the paper
   (assumption A1); it is the standard Bollinger default and is
   CORROBORATED, not merely assumed: with latching (step 3) it
   reproduces the paper's in-window trigger exactly — 8 episodes /
   234 days vs Table 3's 8 episodes / 241 days — and the
   no-Bollinger episode count is 23 vs 8 = 2.9x, matching the
   paper's "increased nearly three times". Sensitivity (latching):
   BB10 4.80%/0.50/-25.97% (238d/9ep); BB50 4.92%/0.51/-25.97%
   (239d/9ep) — the rule is not lookback-fragile once latching is
   in place.
2. Entry condition at the close of day t (headline mode): VIX close
   > 30 AND VIX close above the upper Bollinger band. No-Bollinger
   mode: VIX close > 30 only. Buy-and-hold mode: never enters.
   Table 2's tactical column header reads "VXX Above 30" — a typo
   for VIX; the text and Table 3 make clear the trigger is the VIX
   index (assumption A6).
3. Latching state (assumption A7 — the EXIT rule is never stated in
   the paper): enter the tactical allocation the day AFTER the entry
   condition fires at the close; STAY tactical until the day after
   VIX closes below 30. Entry and exit are mutually exclusive on
   any day (entry needs VIX > 30, exit needs VIX < 30), so the state
   is exactly "the most recent event was an entry", implemented
   with a forward-filled event series. Evidence: Table 3's episodes
   are long contiguous spans (the 2008 episode runs 169 days),
   which a non-latching reading cannot produce — the non-latching
   variant fires only 28 days in-window vs the paper's 241, while
   latching gives 8 episodes / 234 days. The rejected non-latching
   reading is computed in the smoke test as a diagnostic.
4. Days are included only where every sleeve has a return (no
   zero-filling through the warmup) and inside the paper window.

## Portfolio construction

Fixed Table 2 weights (fractions; the paper prints percents). Only
seven sleeves move between the neutral and tactical allocations;
everything else is identical in both states, and the 60/40 split
is preserved. The rotation is OUT of the six most VIX-sensitive
sleeves (commodity, high yield, long bias, EAFE small cap,
infrastructure — all zeroed — plus GNMA's increase is funded from
them) and INTO managed futures (+14.1pp) and GNMAs (+4.2pp).

| Sleeve | Neutral weight | Tactical weight | Change |
|---|---|---|---|
| `gnma` (AGG) | 0.030 | 0.072 | +0.042 |
| `govt15` (SHY) | 0.190 | 0.190 | 0 |
| `tips` (TIP) | 0.043 | 0.043 | 0 |
| `commodity` (DBC) | 0.030 | 0.000 | -0.030 |
| `hy` (HYG) | 0.042 | 0.000 | -0.042 |
| `globalmacro` (SPY/AGG blend) | 0.030 | 0.030 | 0 |
| `reit` (VNQ) | 0.030 | 0.030 | 0 |
| `embi` (EMB) | 0.065 | 0.065 | 0 |
| `mktneutral` (BIL) | 0.060 | 0.060 | 0 |
| `longbias` (SPY) | 0.039 | 0.000 | -0.039 |
| `eafe` (EFA) | 0.030 | 0.030 | 0 |
| `eafesc` (SCZ) | 0.042 | 0.000 | -0.042 |
| `em` (EEM) | 0.039 | 0.039 | 0 |
| `r1000` (IWB) | 0.216 | 0.216 | 0 |
| `midcap` (VO) | 0.054 | 0.054 | 0 |
| `infra` (XLU/XLE/XLI blend) | 0.030 | 0.000 | -0.030 |
| `cta` (RYMFX) | 0.030 | 0.171 | +0.141 |
| **Total** | **1.000** | **1.000** | 0 |

Each day's portfolio return = sum over sleeves of target weight x
sleeve return, with the target being the neutral or tactical table
according to that day's hedge state. The paper's "annual rebalance"
is implemented as target weights applied each day (no drift,
assumption A3); a drifting-weights variant (weights drift within
the year, reset each January and on each switch) is computed in the
smoke test as a diagnostic: 4.51%/10.07%/-26.86% vs no-drift
4.83%/10.52%/-25.97% (CAGR -0.33pp, MaxDD -0.89pp).

## Rebalance schedule and execution timing

- Rebalance: on each switch between neutral and tactical (plus the
  daily target-weight application above); no calendar rebalance.
- Execution timing — Convention A (no inner shift on B): the
  strategy's B/X encoding is synthetic single-column (see Panel
  contract). The one-day execution lag is inside the hedge-state
  computation (`entry.shift(1)` / exit `.shift(1)`): the allocation
  decided at close t applies from trading day t+1.
- No leverage, no shorting. Weights always sum to 1.0 (asserted at
  import: both tables sum to 1 within 1e-9).

## Panel contract

- SELF_LOADING: the runner hands the strategy a panel through
  `run(price_df)` but `run()` ignores it entirely and loads
  `data/vixdynhedge_daily.csv`. `Algo.prepare_panel` returns the
  panel untrimmed for SELF_LOADING strategies, so no warmup history
  is destroyed. The runner must not pre-trim.
- Runner result contract (asymstickynco precedent): `run()` returns
  an `AlgoResult` with a synthetic single-column B/X — B = 1.0 on
  the mode column, X = 1 + net daily return — plus a leading flat
  row at the last pre-signal date (X = 1.0), so the runner's
  `(B.shift(1) * (X - 1)).sum(axis=1)` reproduces the standalone
  equity exactly (first-row return is 0: no position held yet).
  0 bps costs, so gross = net. B/X check 2026-11-11: all 3 modes
  PASS — rebuilt returns match the mode's own returns to 1.1e-16,
  rebuilt equity final matches standalone exactly (see Validation).
- Extra attributes on the result (diagnostics, not part of the
  runner contract): `decision_signal` (entry series),
  `upper_band`, `vix`, `irx`, `hedge_days`, `port_ret`,
  `n_hedge_days`, `equity_curve`.

## Modes (one row per mode; modes are NEVER collapsed)

| Mode | Label | Trigger | Role |
|---|---|---|---|
| `vixdynhedge` | Cloutier (2018) VIX dynamic hedge, Bollinger 20d +/-2sd | VIX > 30 AND above upper Bollinger band, latching | Headline — the paper's rule |
| `vixdynhedge_nobb` | Cloutier (2018) VIX dynamic hedge, VIX>30 only (no Bollinger) | VIX > 30 only, latching | Paper's Table 6 variant |
| `vixdynhedge_bh` | Cloutier (2018) neutral buy-and-hold control (no hedge) | Never (always neutral) | Control — the paper's "Without TAA" leg |

Per-mode parameter tables:

### `vixdynhedge` (headline)

| Parameter | Value |
|---|---|
| `tickers` (role → ticker) | gnma → AGG, govt15 → SHY, tips → TIP, commodity → DBC, hy → HYG, globalmacro → BLEND:SPY/AGG, reit → VNQ, embi → EMB, mktneutral → BIL, longbias → SPY, eafe → EFA, eafesc → SCZ, em → EEM, r1000 → IWB, midcap → VO, infra → BLEND:XLU/XLE/XLI, cta → RYMFX |
| `neutral_weights` | Table 2 neutral column (see Portfolio construction) |
| `tactical_weights` | Table 2 tactical column (see Portfolio construction) |
| `vix_threshold` | 30.0 |
| `use_bollinger` | True |
| `bollinger_window` | 20 |
| `bollinger_std` | 2.0 |
| `buy_and_hold` | False |
| `window_start` / `window_end` | 2007-12-19 / 2016-06-30 |

### `vixdynhedge_nobb` (Table 6 variant)

| Parameter | Value |
|---|---|
| `tickers` (role → ticker) | Same 17-sleeve map as `vixdynhedge` |
| `neutral_weights` / `tactical_weights` | Same Table 2 columns as `vixdynhedge` |
| `vix_threshold` | 30.0 |
| `use_bollinger` | False |
| `bollinger_window` | 20 (unused when `use_bollinger` is False) |
| `bollinger_std` | 2.0 (unused when `use_bollinger` is False) |
| `buy_and_hold` | False |
| `window_start` / `window_end` | 2007-12-19 / 2016-06-30 |

### `vixdynhedge_bh` (control)

| Parameter | Value |
|---|---|
| `tickers` (role → ticker) | Same 17-sleeve map as `vixdynhedge` |
| `neutral_weights` / `tactical_weights` | Same Table 2 columns as `vixdynhedge` (tactical never used) |
| `vix_threshold` | 30.0 (unused — never enters) |
| `use_bollinger` | True (unused — never enters) |
| `bollinger_window` / `bollinger_std` | 20 / 2.0 (unused) |
| `buy_and_hold` | True |
| `window_start` / `window_end` | 2007-12-19 / 2016-06-30 |

All modes construct via `VixDynHedge.from_registry(mode)`; unknown
modes raise `ValueError`. Registry keys are matched
case-insensitively (`mode.lower()`).

## Validation (standalone, re-verified 2026-11-11 on the root file; bit-identical to the 2026-11-09 sandbox smoke run; daily, 0 bps; library Sharpe here is rf=0 unless noted)

Paper window is 2002-01-01 -> 2016-06-30 (Table 4, full window) and
the honest comparison is the OVERLAPPING window 2008-01-01 ->
2016-06-30, compounded from the paper's Table 5 annual returns:
With TAA total +54.25% / CAGR 5.23%; Without TAA +49.70% / 4.86%.
2008 annual (Table 5): With TAA -16.59% vs Without TAA -20.51%
(a 19.1% reduction in the year's loss). Trigger (Table 3 + text):
12 episodes, 281 days per the text — BUT Table 3's "Days on"
column sums to 311, not 281 (paper-side inconsistency, flagged);
in-window the Table 3 episodes sum to 241 days / 8 episodes.

| Mode | Ours (2007-12-20 -> 2016-06-30, n=2,147d) | Published |
|---|---|---|
| `vixdynhedge` | CAGR 4.83%, Total 49.52%, Vol 10.52%, Sharpe(rf=0) 0.50, Sharpe(^IRX) 0.48, MaxDD -25.97%, Calmar 0.19; 2008 -14.99%; hedge 234 days / 8 episodes (10.90%) | With TAA, full window (Table 4): 7.61% / 7.43% / 0.85; overlapping window (Table 5 compounded): total 54.25% / CAGR 5.23%; 2008 -16.59%; in-window trigger 8 ep / 241 d |
| `vixdynhedge_nobb` | CAGR 4.46%, Total 45.07%, Vol 10.41%, Sharpe(rf=0) 0.47, Sharpe(^IRX) 0.45, MaxDD -25.97%, Calmar 0.17; 2008 -14.99%; hedge 292 days / 23 episodes (13.60%) | No-Bollinger (Table 6): 7.51% / 7.35% / 0.84; deployed ~3x as often as the Bollinger version |
| `vixdynhedge_bh` | CAGR 4.64%, Total 47.20%, Vol 12.24%, Sharpe(rf=0) 0.43, Sharpe(^IRX) 0.41, MaxDD -33.39%, Calmar 0.14; 2008 -19.63%; hedge 0 days | Without TAA, full window (Table 4): 7.27% / 8.09% / 0.75; overlapping window: total 49.70% / CAGR 4.86%; 2008 -20.51% |

Reading the gap honestly — KNOWN DISCREPANCY (annotated, not
excused): ours runs ~0.4pp below the paper's overlapping-window
CAGRs on BOTH legs (hedged 4.83% vs 5.23%, -0.40pp; BH 4.64% vs
4.86%, -0.22pp). Cause: ETF/fund proxies for Morningstar Direct
indices (RYMFX net of fund fees vs the gross SG CTA Trend index,
AGG vs GNMA, BIL vs market neutral, SPY vs Long Bias) plus the
shorter proxy window (the paper's 2002-2007 episodes are out of
sample). The code was NOT adjusted to close it. Every directional
claim replicates on the same proxy panel and window: hedged beats
BH on CAGR (+0.19pp), vol (-1.72pp), Sharpe (+0.07 rf=0), MaxDD
(+7.42pp), and 2008 (-14.99% vs -19.63%, a 23.6% cut in the year's
loss vs the paper's 19.1%). No-BB matches Table 6's pattern too:
lower vol than the BB version (10.41% vs 10.52%) at a slightly
lower Sharpe (0.47 vs 0.50) and lower CAGR (4.46% vs 4.83%).
Trigger check: BB20 latching gives 8 episodes / 234 days vs the
paper's 8 / 241 in-window; no-BB gives 23 episodes = 2.9x the BB
count, matching "nearly three times".

Sharpe convention (assumption A2): the paper's Sharpe is NOT
stated. Return/StdDev gives 7.61/7.43 = 1.02, not the published
0.85, so the paper's Sharpe subtracts a risk-free rate: the
implied rf is ~1.2-1.3% (average 3-month T-bill over the window).
Sharpe is therefore reported both ways — rf=0 (library
convention) and rf = mean ^IRX over the window.

B/X check (2026-11-11, runner formula
`(B.shift(1) * (X - 1)).sum(axis=1).dropna()`): all 3 modes PASS.
Rebuilt returns match the mode's own returns to 1.1e-16; rebuilt
equity finals match standalone exactly (vixdynhedge 1.495223,
vixdynhedge_nobb 1.450690, vixdynhedge_bh 1.472025). The rebuilt
series carries one extra leading 0.0 return (the leading flat row
at the last pre-signal date, by design).

Out-of-sample diagnostic (same rule, 2016-07-01 -> 2026-11-02,
n=2,597d): hedged 7.62%/8.71%/0.89/-17.47% (116 days / 17 episodes)
vs BH 7.76%/9.50%/0.84/-21.79% — the protection pattern holds out
of sample (vol -0.79pp, MaxDD +4.32pp, Sharpe +0.05) at a 0.14pp
CAGR cost.

Full-library run context: this strategy's mode rows first appear
in the NEXT full-library run after this promotion; until then the
figures above are the standalone validation (the runner trial is
run by the coordinator after this promotion).

## Drawdowns (see strategy docstring DRAWDOWN ANATOMY for full episodes)

- GFC (observed in this build): peak 2008-05-20, trough 2009-03-09,
  -25.97% hedged vs -33.39% buy-and-hold, recovered 2010-01-04
  (hedged) vs 2010-10-01 (BH). Mechanism: the 169-day hedge (Sep
  2008 -> May 2009 per Table 3) rotated 18.3pp of the portfolio
  into RYMFX + AGG at the height of the crisis; the trough date is
  the same (Mar 9, 2009) — the hedge softened the crash, it did
  not avoid it. The hedge recovered 9 months sooner.
- 2015-16 grind: peak 2015-04-27, trough 2016-02-11, -10.79%, not
  recovered by end of sample (2016-06-30). Mechanism: a slow grind
  with VIX mostly below 30 — the hedge fired only 3 days (Aug
  2015); a slow bear without a VIX spike is invisible to the
  trigger. Lesson: the strategy protects against volatility
  explosions, not against drift.
- 2011 debt ceiling: peak 2011-05-02, trough 2011-10-03, -10.30%
  hedged vs -11.55% BH, recovered 2012-02-23. Mechanism: the
  51-day hedge (Aug -> Oct 2011) contained the drawdown.
- Out-of-sample COVID: peak 2020-02-20, trough 2020-03-23,
  -17.47% hedged, recovered 2020-07-21 (BH MaxDD -21.79%).
  Mechanism: the hedge fired through the March 2020 spike and the
  CTA sleeve trended the flight-to-safety move.

## Caveats (do not remove)

- Labeled reconstruction, not a verified replication: A1 (20-day
  Bollinger lookback, corroborated by the trigger match), A2
  (Sharpe rf convention), A3 (no-drift target weights vs the
  paper's annual rebalance), A4 (proxy map; three invented
  proxies), A5 (daily-close trigger, next-day implementation),
  A6 ("VXX" typo), A7 (latching exit — the paper never states the
  exit rule; the latching reading is the one Table 3's episode
  structure supports). If the paper's index data ever becomes
  available, re-run on the real indices before upgrading the
  status past PARTIAL.
- The hedge is bought the day AFTER the spike: one-day VIX spikes
  that revert immediately are pure whipsaw (the 1-day episodes in
  2007-11, 2008-01, 2009-11). Slow-grinding bears where VIX creeps
  above 30 without an upper-band breakout never trigger the
  Bollinger filter at all.
- The 17.1% CTA allocation is a concentrated bet on managed
  futures trending: in choppy, reversal-heavy markets it adds
  volatility instead of removing it.
- It cannot help when the damage comes without a VIX spike (e.g. a
  slow rates-driven bond drawdown — the bond sleeves are the
  hedge's funding source).
- Paper-side inconsistency, flagged not fixed: Table 3's "Days on"
  sums to 311 vs the text's 281; the in-window comparison uses
  the Table 3 episode sum (241 days / 8 episodes).
