# Master Code Review Findings — 2026-10-10

## strategy_tco.py — REVIEWED

### Bugs found and fixed
1. **TCO1 forecast direction (CRITICAL)**: Implemented as momentum (f=x_t) following the Julia reference, but the paper specifies single-period mean reversion (f=1/x_t). Confirmed via MDPI GMR paper and universal-portfolios (defaults to reversal). The Julia package appears to carry this bug. Fixed 2026-10-10; committed.
2. **_run_close 1-day P&L misalignment (MATERIAL)**: `B_d.iloc[t+1] = b_next` and `turnover[t+1] = to` recorded decisions one day late vs the repo convention (B[t] = decided end of day t, cf. strategy_rsi2.py). Every daily decision was evaluated on the following day's returns. Fixed to `[t]` indexing; committed.
3. **_run_open B_d display lag (cosmetic)**: same t+1 pattern, but P&L uses on_rets/id_rets directly so unaffected. Fixed for consistency.

### Lookahead verdict
- **CLEARED** after fixes. Signal uses data through close t only. `_universe` uses PIT membership at first date (with 1996 fallback — minor lookahead if prices predate 1996, documented). `_run_open` overnight/intraday split is causally correct (verified: b_hat bookkeeping, turnover from overnight-drifted weights, cost commutativity).
- `smar_forecast` verified algebraically identical to Julia's relative-price form.
- `project_simplex` (Duchi) verified as exact minimizer of Julia's QP.

### Documentation
- STALE sections updated: PAPER-UNIQUE (TCO1 correction documented).
- STALE sections remaining: ALGORITHM INTUITION ("TCO1 forecasts with the last observed relative price (momentum-flavored)"), WHEN IT WORKS ("TCO1 rides the last winners"), WHEN IT DOESN'T ("TCO1's last-price forecast piles into pre-crash winners"), DRAWDOWN ANATOMY (discusses TCO1 as momentum/overnight bet — needs rewrite for mean-reversion).
- PAPER-UNIQUE deviation #2 says "gamma=0.5%" but default is now 2bps — stale.

## data/investable_universe.py — REVIEWED, CLEAN
- PIT logic correct: `da <= as_of and (dr is None or dr > as_of)`.
- No lookahead: pure function of spell data + query date.
- Note: `dr > as_of` (strict) means removal date is exclusive — reasonable convention.

## data/pull_ohlcv.py — REVIEWED, CLEAN
- Data pipeline, no strategy logic. ffill is backward-safe.
- Coverage filter (90%) is full-sample but consistent with consumer's complete-history requirement.
- Minor: delisted tickers re-pulled on resume (inefficiency, not a bug).

## strategy_tlh.py — REVIEWED
### Bugs found and fixed
1. **Missing run() method (CRITICAL)**: No `run()`, `weights()`, or `step()` — strategies could not run through the standard runner (run_all_strategies.py). Added `run()` delegating to `run_daily_direct()`. Smoke-tested.
### Lookahead verdict
- **CLEARED**. Harvest decisions use close-time data only. `vol63` trailing. Cost basis from historical lots only. B_d timing correct for runner's shift(1) convention (end-of-day holdings earn next day).
### Documentation
- Seven sections present. MODE_PARAMS documents all 8 modes.

## strategy_tlh_stock.py — REVIEWED
### Bugs found and fixed
1. **Missing run() method (CRITICAL)**: Same as ETF version. Added `run()` delegating to `run_daily_direct()`.
### Lookahead verdict
- **CLEARED with caveat**. Harvest logic uses close-time data only. Peer map uses trailing 252d correlation (no lookahead).
- **CAVEAT — survivorship via 80% filter**: `valid = px.count() > len(px) * 0.8` drops stocks with <80% data coverage over the FULL sample. A stock delisted mid-sample is excluded, but this decision uses future delisting info. Combined with the fixed inception-date universe (labeled L2), this introduces subtle survivorship bias: only inception-members that survived are backtested. Documented as limitation, not fixed (would require per-date validity tracking).
### Documentation
- Seven sections present. 14 modes documented.

## strategy_volmanaged.py — REVIEWED, ISSUE FOUND
### Lookahead issue (low impact)
- Line ~188: `c = f_m.loc[valid].std() / g.loc[valid].std()` where `g = f_m.shift(-1)/rv_m`. The calibration constant `c` uses full-sample statistics including future returns. At month t, weight `w_t = c/sigma^2_t` uses a `c` computed from the entire history.
- Impact: LOW. `c` is a single scalar leverage constant; the time-variation (the actual signal) comes from lagged `sigma^2_t`. Full-sample `c` vs expanding-window `c` changes average leverage slightly, not timing.
- Fix: use expanding-window `c` or pre-sample fixed value. Not fixed yet — flagged for batch reviewer.

## strategy_tutor_student.py, strategy_tutor_student_keller.py — REVIEWED, CLEAN
- `Rnext = pct_change().shift(-1)` is training labels only, used walk-forward (train on [:T], predict [T:T+REFIT]).
- Feature normalization (mu/sd) from training window only. No lookahead.

## Batch A (aaa2-dmscatalyst) — 59 files reviewed (strategy_aaa2.py through strategy_dmscatalyst.py), 2026-10-10

Review method: per-file signal-path inspection (month-end signal construction, trailing vs full-sample
statistics, shift timing vs the runner's B.shift(1) convention, annualization, warmup trimming); static
triage greps for shift(-1)/bfill/full-frame corr/quantile/zscore/ilocal-0 rebasing; construction smoke
tests for all touched files. No shift(-1) or bfill() in signal code anywhere in range. All zscore uses
are cross-sectional-per-date (commsat) or trailing rolling windows (consensus_canary rolling-24,
defcyc rolling-10y) — no full-sample normalization in signals.

- strategy_aaa2.py — CLEAN (reviewed, no issues). Extended mode's 2026-10-09 fixes verified in code
  (daily trailing vol, LedoitWolf on raw obs, gate/conviction logic). Runner-shift timing consistent.
- strategy_aca.py — CLEAN. Donchian channels use .shift(1) (prior-day high/low); signals shifted 1 day
  in run(). Warmup validity mask prevents pre-history "risk-on".
- strategy_aca_daily.py — CLEAN. Thin subclass of StokenACADaily(mode='baseline'); no logic reimplemented.
- strategy_aca_goldsleeve.py — CLEAN. Single-sleeve subclass; same shifted-channel mechanics as aca.py.
- strategy_aca_reitsleeve.py — CLEAN. Same as goldsleeve (REIT sleeve).
- strategy_aca_stockssleeve.py — CLEAN. Same as goldsleeve (stocks sleeve).
- strategy_adapmom.py — CLEAN. All signals trailing (12-1 skip via shift(1), rolling 63d vol, trailing
  VIX/event legs); quarterly signals carried forward; crisis override monthly.
- strategy_adaptive.py — CLEAN. Four modes all trailing; _monthly_to_daily applies ffill().shift(1).
- strategy_adaptive6040.py — CLEAN. Pre-start fallback allocation exists but is trimmed by
  compute_valid_start_date; momentum trailing.
- strategy_adaptive_canary.py — CLEAN. StressEnsemble.stress_score is causal (shifted 1 day);
  VIX quantile and HY median trailing; curve/VIX regime read at month-end.
- strategy_adaptiveaa.py — CLEAN. 126d momentum + trailing corr/vol windows; equal-weight fallbacks.
- strategy_adm.py — DOC-FIX. Logic clean (month-end signals, shift(1) in daily engine, 7-month
  warmup). Added the seven-section docstring standard.
- strategy_adm6.py — CLEAN. B_d is signal-date monthly weights ffill'd without shift, but the repo
  runner applies B.shift(1) — timing consistent with convention.
- strategy_adts.py — CLEAN. Thompson posteriors updated only on past rewards (causal); pool
  (adaptive/dmbear) run_daily_direct returns already-shifted holdings so (B*(X-1)) is correct.
- strategy_aggregate.py — CLEAN. Same pool/convention as adts; blend-level monthly weights shifted.
- strategy_allweather.py — CLEAN. Static target weights; no signal.
- strategy_amp.py — CLEAN. 12-1 momentum, 60m reversal, cross-sectional z-scores per date.
- strategy_asymmetric.py — CLEAN. Causal stress throttle (shifted score) + trailing VRP quantile;
  B shifted 1 day.
- strategy_attribselect.py — BUG-FIXED: 1-month lookahead. The monthly strategy selection made at
  month-end t (from data through t) was multiplied by month t's own return
  (`port_rets_monthly = (strat_rets * weights_hist).sum(axis=1)`). Fixed by lagging the selection
  one month (`weights_hist.shift(1)`, first month filled equal-weight per the existing warmup
  convention) so the selection earns from t+1. Verified the pool's (res.B*(res.X-1)) convention is
  correct (all pool members return shifted holdings). Smoke-tested: import + from_registry +
  synthetic run OK. Commit 061028c.
- strategy_awea.py — CLEAN. Warmup risk-on emission trimmed by compute_valid_start_date; gate logic
  trailing.
- strategy_baa4.py — CLEAN. Trailing 13612W momentum, canary, 200d SMA filter; ^GSPC temp column
  excluded from investables.
- strategy_benfelixtiming.py — CLEAN. Trailing SMA gate per sleeve; cash accumulates correctly.
- strategy_bfsector.py — CLEAN. Trailing 12m multi-horizon scores + 200d MA filter; B shifted.
- strategy_bondui1.py — DOC-FIX. Logic clean (UNRATE 1m reporting lag vs 12m SMA, month-end signals
  shifted). Added the seven-section docstring standard.
- strategy_breadth.py — CLEAN. All indicators trailing (McClellan EWM, 50d MA, A/D rolling
  highs/lows). Constituent-panel survivorship bias explicitly labeled in docstring (A2).
- strategy_caa.py — CLEAN. Per-window eligibility (trailing, not full-sample); B.shift(1) applied;
  warmup trimmed; explicit comment against bfill.
- strategy_capevalue.py — CLEAN. December-only annual rebalance from trailing 10y returns.
- strategy_carry.py — CLEAN. All legs read data <= signal month (div yields trailing-12m, FRED
  slope with 1m lag via iloc[-2], FX 3m trailing).
- strategy_catbrake.py — CLEAN. Trailing 10m SMA, 3-month confirmation state machine.
- strategy_cdaropt.py — CLEAN. Estimation window ends the month before the signal month
  (conservative); quarterly rebalance; B shifted.
- strategy_centurymomentum.py — CLEAN. Trailing SMA gate; pre-start parks in safe asset (trimmed
  by runner convention).
- strategy_chimeric.py — CLEAN. VITRAL signals all trailing (rolling corr, daily efficiency
  ratios, SMAs); percentile ranks cross-sectional per date.
- strategy_commsat.py — CLEAN. Cross-sectional z-scores per month (no time-series normalization).
- strategy_compositedm.py — CLEAN. Trailing lookback momentum + BIL absolute filter per module.
- strategy_compositemomentum.py — CLEAN. Trailing momentum + SPY-vs-200d gate at month-end.
- strategy_condvol.py — DOC-FIX. Logic clean (expanding target/vol quantiles through signal month
  only; B is signal-frame, runner shifts). Kept the "LOCAL BUILD ONLY. Not pushed." notice.
  Added the seven-section docstring standard.
- strategy_conover.py — CLEAN. Fed funds MoM change from trailing month-end prints.
- strategy_consensus_canary.py — CLEAN. Trailing rolling z-scores/quantiles; monthly weights
  shifted; daily VIX spike overlay shifted 1 day. Pre-2007 synthetic BIL splice uses a constant
  scale factor (data construction, not a signal).
- strategy_correlation.py — DOC-FIX. Logic clean (trailing 252d windows, per-window warmup skip,
  MCA verified vs paper example). Added the seven-section docstring standard.
- strategy_corrregime.py — CLEAN. All regime inputs trailing (rolling corr, rolling dispersion
  quantiles); warmup parks in BIL.
- strategy_cvarconc.py — CLEAN. Trailing 60m estimation window; quarterly rebalance; B shifted.
- strategy_daa3.py — CLEAN. Trailing 13612-weighted momentum; canary cash fraction; B shifted.
- strategy_defcyc.py — DOC-FIX (comment only): header comment said "rebalance Feb 1" but code
  shifts P/E z-scores 14 months and rebalances in March — comment corrected to March (conservative
  filing lag, no lookahead). Constituent-panel survivorship bias explicitly labeled in docstring.
- strategy_defensefirst.py — CLEAN. Trailing 13612 momentum; BIL hurdle; strict weight-sum checks.
- strategy_defensiverotation.py — CLEAN. Trailing 12m momentum; pre-start parks in T-bills.
- strategy_delongis.py — CLEAN. FRED macro signals carry an explicit 1-month reporting lag
  (sig.shift(1)); vol regime trailing. Annualization sqrt(12) on monthly excess — correct.
- strategy_desert.py — CLEAN. Static weights; no signal.
- strategy_dfzweig.py — CLEAN. Thrust from trailing EMA ratio; override starts at thrust date in
  signal frame (runner shifts, so earns from t+1).
- strategy_dga.py — CLEAN. All crash-protection inputs trailing (div yield, curve inversion lags,
  12m canary SMA, 6m defensive momentum).
- strategy_dikhit.py — CLEAN. Trailing 12-1/12-0 windows; B shifted.
- strategy_diversifieddm.py — DOC-FIX. Logic clean (per-sleeve GEM signals at month-end t held
  during month t+1; annual sleeve reset; drift handled explicitly). Added the seven-section
  docstring standard.
- strategy_dm3.py — CLEAN. Trailing momentum; B shifted.
- strategy_dmbear.py — CLEAN. Trailing 24m return + 126d vol vs 5y median; B shifted.
- strategy_dmrebound.py — CLEAN. Trailing drawdown/vol crash detector; 12-1 loser momentum.
- strategy_dms_triad.py — DOC-FIX. Logic clean (7m SMA distance, sleeve rules, best-bond,
  month-end signals shifted). Added the seven-section docstring standard.
- strategy_dmsbamboo.py — DOC-FIX. Logic clean (running month-end high via expanding().max()
  through t only; 15% trigger; 12-month leverage blocks). Added the seven-section docstring
  standard.
- strategy_dmsblends.py — CLEAN. Verified _run_component_daily_returns' unshifted (B*(X-1)) is
  correct: DMSCarrier.run_daily_direct already returns ffill().shift(1)'d daily holdings, so no
  double-shift and no lookahead. Blend-level monthly weights shifted.
- strategy_dmscarrier.py — CLEAN. Trailing spread window; drift-aware holdings; B shifted.
- strategy_dmscatalyst.py — CLEAN. Trailing growth/inflation axes (T5YIE month-end known at
  close); circuit breaker on trailing highs; B shifted.

Counts: 59 files reviewed | 1 bug fixed (strategy_attribselect.py, 1-month lookahead) |
8 files with doc/comment fixes (7 seven-section docstrings + 1 comment correction) |
51 files reviewed with no issues. Committed locally as 061028c (9 files). NOT pushed.
Note: strategy_eaa.py and strategy_gtaa4.py show uncommitted modifications from a parallel
reviewer — left untouched.

## Batch A summary (from subagent, 2026-10-10)
- 59 files reviewed (aaa2 → dmscatalyst)
- 1 BUG FIXED: strategy_attribselect.py — 1-month lookahead (selection at t earned t's return); fixed with shift(1)
- 8 files: doc fixes (7-section docstring added or comments corrected)
- 51 files: CLEAN
- Commit 061028c (not pushed)

## Batch B (dmsglobalnav-haa_simple2x) — 2026-10-10

41 files reviewed (strategy_dmsglobalnav.py → strategy_haa_simple2x.py).
2 BUG-FIXED, 8 DOC-FIX, 31 CLEAN. Bug-fix commit db5d1d7 (not pushed).
Doc-fix commit follows (not pushed).

### Per-file verdicts
- strategy_dmsglobalnav.py — CLEAN (momentum/trailing signals causal; inner ffill().shift(1) = house convention, see note)
- strategy_dmsltgain.py — DOC-FIX (seven-section docstring added; signal logic causal: 25/25/50 momentum, drawdown vs expanding PRIOR peak, arm/deploy same-month prohibition)
- strategy_dmstriadplusplus.py — DOC-FIX (seven-section docstring added; sleeve drift/guardrail and Smart Leverage state machine causal)
- strategy_donchian.py — CLEAN (breakouts vs prior-day channel; skip-rule shadow tracking causal)
- strategy_downsidevol.py — DOC-FIX (seven-section docstring added; causal expanding constant A3 correctly replaces the paper's full-sample fit — no lookahead)
- strategy_dualgate.py — CLEAN (daily hysteresis on trailing SMA, causal)
- strategy_durham.py — CLEAN (trailing N-month ROC ranking; long/short dollar-neutral correct)
- strategy_dynamicmacro.py — CLEAN (trailing SMA/gauge momentum; mild macro publication-lag caveat same class as GTT — not changed, source-replication faithful)
- strategy_eaa.py — BUG-FIXED (two): (1) exec-day mapping was `dt + pd.offsets.MonthEnd(1)`, putting the Jan-31 signal into effect at end-February (held during March — a full month late), contradicting the file's own "Last-day signal / first-day execution" design; fixed to `MonthBegin(1)`; verified: 2006-01-31 signal -> effective 2006-02-02. (2) `X[cash_ticker] = 1.0` zeroed the BIL cash leg's return (undocumented); removed so cash earns T-bill yield. No paper validation on file, so no validated numbers invalidated.
- strategy_earnings_breadth.py — CLEAN (breadth signal month-end dated; survivorship caveat A4 already documented)
- strategy_ebp.py — DOC-FIX (seven-section docstring added; 1-month publication lag A2 correctly applied — signal at T uses T-1 est_prob)
- strategy_efficiente.py — DOC-FIX (seven-section docstring added; MVO on trailing 126d, causal; inner ffill().shift(1) = house convention)
- strategy_elm.py — CLEAN (trailing 252/1260d momentum/value, causal)
- strategy_equity_pct.py — CLEAN (CAPE with 1-month publication lag; trailing percentile windows; ra_contrarian_cape 150% cap = documented deliberate leverage)
- strategy_equitymanagedfutures.py — CLEAN (fixed-weight static; RYMFX-x1.2 pre-KMLM splice is return-scaled, causal)
- strategy_eydynamic.py — CLEAN (CAPE 3-month lag, trailing momentum bump, stale-data guard truncates at last signal)
- strategy_faa2.py — CLEAN (paper-faithful RAVC: trailing 4m return/vol/corr ranks; crash filter replaces negative-4m picks with SHY)
- strategy_faabestfolio.py — CLEAN (same chassis as faa2; trailing 84d vol/corr, causal)
- strategy_fabersectorrs.py — DOC-FIX (seven-section docstring added; 3m ROC + 10m SMA gate causal; no inner shift — B is signal-date frame per its own comment, correct)
- strategy_fiveasset.py — CLEAN (trailing multi-horizon momentum sum, causal)
- strategy_gem4.py — CLEAN (HAA-style drift engine; momentum/vol-scale on hist<=t; intra-month trend override uses past-only SMA values)
- strategy_gem_em.py — CLEAN (12m momentum, causal)
- strategy_ggce.py — DOC-FIX (seven-section docstring added; prior-month diffusion = correct anti-lookahead; revised-data caveat already disclosed)
- strategy_gh_credit.py — CLEAN (trailing 24m median spread regime; market data, no publication lag issue)
- strategy_goldhaven.py — CLEAN (monthly shock -> gold rotation; state machine causal)
- strategy_goldxmomentum.py — CLEAN (12m momentum gate gold/bond vs cash, causal)
- strategy_gonzalez.py — CLEAN (macro composite with documented 2-month lag; recession-prob logic causal)
- strategy_gpm.py — CLEAN (zi = r_avg*(1-ci) on trailing 12m windows — no full-sample z-score; monthly target + daily drift correct)
- strategy_gpmv.py — CLEAN (same chassis; n_eff=n+1 tweak and cp_extra selection as documented)
- strategy_growthcycle.py — CLEAN (CLI diffusion shifted 1m — real-time caveat already carried in paper map)
- strategy_gtaa13.py — CLEAN (10m SMA gate on trailing closes; missing-data -> defensive)
- strategy_gtaa4.py — BUG-FIXED: `B_targets = B_monthly.shift(1)` delayed every month-end signal by a full month (Jan signal held during March); removed the shift so signal at t applies to t+1 (runner's B.shift(1) handles the 1-day execution lag). Verified on synthetic data: 2005-10-31 signal -> runner-effective 2005-11-01. NOTE: paper-map "verified" numbers (4.94%/0.5352/-26.34%, gtaa_5_original) were produced WITH the lagged timing — needs a re-run/re-validation.
- strategy_gtaa5.py — CLEAN
- strategy_gtaa_agg3.py — CLEAN
- strategy_gtaa_agg6.py — CLEAN
- strategy_gtt.py — DOC-FIX (PAPER-UNIQUE ITEMS now explicitly names the macro publication-lag caveat: RRSFS/INDPRO/UNRATE used as-dated with no lag, ~1-4 weeks early vs knowable; kept to match the source blog's revised-data backtest — do not add a lag without re-validating "verified" status)
- strategy_gzkelly.py — CLEAN (Kelly fraction from trailing 60d mean/var, capped; causal)
- strategy_haa3.py — CLEAN (13612U momentum trailing; canary/defensive selection causal; inner shift = house convention)
- strategy_haa_gold.py — CLEAN (subclasses haa3; inherits reviewed logic)
- strategy_haa_gold2x.py — CLEAN (subclasses haa3; inherits reviewed logic)
- strategy_haa_simple2x.py — CLEAN (subclasses haa3; inherits reviewed logic)

### Cross-file observations (not changed — needs a repo-wide decision)
1. **Inner `.ffill().shift(1)` convention**: 51 strategy files (5 in this batch: efficiente, equity_pct, gonzalez, growthcycle, haa3, plus dmsglobalnav/dualgate/durham via signal_w.shift(1)) pre-shift B inside run_daily_direct, so the runner's universal `res.B.shift(1)` applies signals one EXTRA day late (month-end signal effective t+2). The documented convention (downsidevol/ebp docstrings: "run_daily_direct() returns signal-date weights in B") says B should NOT be pre-shifted. This is a de-facto house pattern, not an isolated bug — changing only Batch B files would break consistency with 46 other files and their validated numbers. Recommend a repo-wide standardization pass, not piecemeal fixes.
2. **main() diagnostics**: dmsglobalnav and dualgate main()s compute returns as `(res.B * (res.X - 1))` without the runner's shift(1) (most other mains include it) — their printed diagnostics differ from runner results by one day. Left untouched (one-day diagnostic delta; flagging for the convention pass above).
3. **Macro publication lags**: gtt and dynamicmacro use FRED macro series as-dated (no lag). Mild (~1-4 week) real-time caveat; both marked source-replication-faithful. gtt's docstring now discloses it explicitly. Not changed.
4. No `shift(-1)` or future-indexing found in any Batch B signal logic. No full-sample normalization/z-scores in signals (downsidevol's A3 and gpm's zi verified causal). No in-file Sharpe annualization (all use utils_plotting.compute_stats).

## Batch D (percentilechannels-zweig) — 77 files reviewed 2026-10-10

### Previously reviewed (in range, dedicated section above)
- strategy_tco.py — reviewed and fixed in the dedicated "## strategy_tco.py — REVIEWED" section at the top of this file (TCO1 forecast direction, _run_close 1-day P&L misalignment, _run_open display lag; all fixed and committed db3301e). Not re-reviewed in this batch.

### BUG-FIXED (3)

**strategy_thinkselect.py — BUG-FIXED (lookahead, material):** Three compounding issues in the meta-selectors. (1) `_satzilla` and `_metatrader` fit their Ridge/LogReg models on the FULL sample (`StandardScaler.fit_transform` + `model.fit` on all months) and then "predicted" each historical month — textbook in-sample lookahead; the docstring's "Trained on walk-forward winners" claim was false. (2) All three selectors (`satzilla`, `metatrader`, `llm_regime`) earned the CURRENT month's return for a selection made at that month-end — a one-month execution lookahead. (3) `_monthly_to_daily` spread each month-end return over (start-of-month, end-of-next-month] — ~2 months with overlapping windows where later months overwrote earlier ones. Fixed: genuine walk-forward (refit each month-end on pairs known through that date only, scaler fit on train window, >=24 train months, equal-weight warmup), selection held for the NEXT month, day mapping `port_rets[dt] -> (prev_dt, dt]`. Smoke-tested (import + construct all 3 modes + synthetic-data timing test: mapping check `(1+dr).prod()-1 == port_rets[dt]` passes). **Prior validation numbers WITHDRAWN from the docstring (18.44%/1.50/-8.66%) — needs a full re-validation run before quoting.**

**strategy_thinkv2.py — BUG-FIXED (lookahead, material):** Same bug class. (1) `_hodges_ang` fit Ridge models on the full sample. (2) All four selectors (`overlap_penalty`, `hodges_ang`, `two_level`, `factor_diversity`) earned the current month's return for a month-end selection. (3) Same broken `_monthly_to_daily` overlap mapping. Fixed identically (walk-forward + next-month attribution + `(prev_dt, dt]` day mapping). Also replaced stale boilerplate: ALGORITHM INTUITION / WHEN IT WORKS / DRAWDOWN ANATOMY described CAPE valuation timing (unrelated to this meta-selector) and carried inconsistent validation numbers — rewritten honestly, prior numbers withdrawn. Smoke-tested all 4 modes + synthetic timing test. **Needs re-validation before quoting.**

**strategy_vmm.py — BUG-FIXED (plot backfill):** `plot_vol_managed_dashboard` did `equity_bh.reindex(...).ffill().bfill()` — the same benchmark-backfill bug fixed Oct 10 in `plot_standard_dashboard` (paints a fake flat benchmark line before its data starts). Changed to ffill-only; pre-data renders as a gap per the standing rule.

### DOC-FIX (18)

Seven-section docstrings added (brief, honest; "needs review" where the source/validation wasn't verified in this pass):
- strategy_percentilechannels.py, strategy_piardseasonality.py, strategy_pragmaticaa.py, strategy_prepeak.py, strategy_riskmanagedmom.py, strategy_riskparitytf.py, strategy_rsi2.py, strategy_sellinmay.py, strategy_spfrecession.py, strategy_spycomp.py, strategy_stockpick.py, strategy_stockpick_pit.py, strategy_trendycmacro.py, strategy_uscam.py, strategy_varadigrowthinflation.py, strategy_volume2.py, strategy_zambranomomentum.py
- strategy_tacticalyield.py — was missing only SOURCE; added (AllocateSmartly/Faber, BAA-proxy deviation documented).

Notable doc content: stockpick/stockpick_pit document the measured A1 survivorship-bias impact (-10.5pp/-5.3pp); spycomp labeled reconstruction (KCFSI>0 leverage is our approximation); volume2 labeled 'indicator-rule (practitioner)' not a verified paper; zambranomomentum verified (11.60%=11.60%); pragmaticaa two modes 8.18%/-23.23%, 8.43%/-20.04%; rsi2 6.73%/0.62/-17.6%.

### CLEAN (56)

Reviewed signal logic for lookahead (trailing windows only, month-end signals applied to the following month, no full-sample normalization, no future indexing) and gross errors (annualization, weight sums, NaN handling). No issues:
strategy_permgave.py, strategy_permlequeux.py, strategy_portfolioinsurance.py, strategy_profiler.py (diagnostic utility, no signals), strategy_qtaasectors.py, strategy_quadrantstack.py, strategy_quintswitch.py, strategy_raa4.py, strategy_regimev2.py, strategy_riskpremia.py (1m publication lag is deliberate + documented), strategy_robustaa.py, strategy_rp3.py, strategy_rpgoldscv.py, strategy_rpmomentum.py, strategy_russelldms.py, strategy_rvolshifter.py, strategy_sacems.py, strategy_sacevs.py, strategy_sentiment_canary.py, strategy_sentinel.py, strategy_spillover.py, strategy_stockmom.py, strategy_stockmom2.py, strategy_stockmom3.py, strategy_stress_ensemble.py, strategy_tacticalpp.py, strategy_threeway.py, strategy_tlh.py, strategy_tlh_stock.py, strategy_tqqqband.py, strategy_tqqquptrend.py, strategy_treasuryreturns.py, strategy_trendbonds.py, strategy_trendfolios.py, strategy_trendfriend.py, strategy_trinity.py, strategy_triplet15x.py, strategy_tsmom_factor.py (sqrt(12) monthly annualization correct), strategy_tutor_student.py, strategy_tutor_student_keller.py, strategy_utilrs.py, strategy_vaa8.py, strategy_vanguard_dual2.py, strategy_virag.py, strategy_vixadaptive.py, strategy_vixbottom.py, strategy_vixshield.py, strategy_volmanaged.py, strategy_volretro.py, strategy_volume.py, strategy_volweightedmom.py, strategy_vrba.py, strategy_vrp.py, strategy_yccm.py, strategy_zweig.py.

### Reviewed-and-deliberately-not-changed (caveats for the record)

- **tutor_student / tutor_student_keller `shift(-1)`**: `Rnext = prices_m.pct_change(1).shift(-1)` is the RL reward label (next-month returns of the *training* window only); the walk-forward loop trains on months [0,T) and predicts pending months from features through T. Causal. Kept.
- **volmanaged `shift(-1)` / full-sample `c`**: `g = f_m.shift(-1)/rv_m` is used only to calibrate the constant `c = std(f)/std(g)` so Var(managed)=Var(BH) — the paper's own full-sample calibration, documented in the docstring. Weights `w = c/rv_m` use trailing variance only. Kept.
- **vanguard_dual2 `.bfill()` on synthetic T-bill NAV**: fills pre-^IRX dates with the first cumprod value (flat NAV = 0% return) rather than backfilling fake returns. Conservative, no lookahead; the synthetic-T-bill construction is documented. Noted, not changed.
- **riskpremia double shift**: `_premia_signals` applies a 1-month publication lag AND `run_daily_direct` shifts B by 1 day (standard execution). The extra month is deliberate and documented (macro publication lag). Not lookahead.
- **vrba/sentinel/spycomp/trendycmacro FRED series**: latest-vintage (revised) macro data with documented reporting lags — standard library-wide caveat, not a code bug.

### OUT-OF-RANGE FLAG for the batch owner

- **strategy_metatrader_nn.py** (not in Batch D's range): its training is already walk-forward and its attribution is already next-month, BUT its `_monthly_to_daily` has the same broken day-mapping as the think files had (spreads `port_rets[dt]` over (start-of-month(dt), end-of-next-month], overlapping windows where later months overwrite earlier ones). Recommend the same `(prev_dt, dt]` fix.

## Batch C (haavrp-pcp) — 41 files reviewed

Reviewer: subagent c1268cdc, 2026-10-10. Scope: strategy_haavrp.py through strategy_pcp.py inclusive (alphabetical).

### Bugs found and fixed (8)

1. **strategy_kda.py — skipped rebalances + rebalance-day attribution (CRITICAL, fixed)**: `run_daily_direct` matched `if date in B_m.index` against calendar month-end labels, which never occur on weekends — ~1/3 of monthly rebalances silently never fired (verified: 7 of 22 months missed in 2025-01→2026-10). Also recorded post-rebalance weights on the rebalance day, attributing that day's return to weights decided at its close; and the start-date slice could skip the first month's rebalance. Fixed: labels mapped to last trading day on/before each month-end; weights held during each day recorded before any end-of-day rebalance. Smoke-tested: 59/59 month-ends now change weights; B rows sum to 1 (except the flat entry day). Doc contradictions fixed too: "rewrote in registry style" (no MODE_REGISTRY exists — old-style class), "cash=BIL" (code: SHY), "no 40% cap" (code enforces 40% in optimizer bounds). Validation figures flagged PRE-FIX — re-validate.
2. **strategy_kissmomentum.py — inverse-vol silently disabled (MATERIAL, fixed)**: 63d vol frame used `.resample("ME").last()` (calendar labels) while signals use trading-day month-ends, so `date in vol.index` failed on weekend month-ends → fell back to equal weight ~1/3 of months. Fixed: vol aligned to trading-day month-ends via groupby-period tail(1). Smoke-tested: 61/62 months now vol-differentiated (1 = intended warmup fallback). Validation flagged PRE-FIX.
3. **strategy_libmeta.py — monthly returns compounded daily (CRITICAL, fixed)**: `meta_rets.reindex(px.index, method="ffill")` stamped every day with the FULL monthly return (0.5%/mo → ~11%/mo). Fixed: each month's return attributed to its own trading days, split geometrically so the month compounds exactly once. Smoke-tested: max |monthly| now sane (15.4% on synthetic), equity finite. Validation flagged PRE-FIX.
4. **strategy_macroholdings.py — in-sample Ridge fit (CRITICAL, fixed)**: `_macro_select` fit ONE Ridge model on ALL months (including future months relative to each prediction) then "predicted" each month from it — textbook lookahead; also banked the current month's return while the target was next month's. Rewrote as proper walk-forward: at each month-end t (≥24m history), fit on months strictly before t, predict with features at t, hold predicted-best for month t+1. Also fixed `_get_macro_features` returning None on weekend month-end labels (mapped to last trading day ≤ label), and `_monthly_to_daily` day-mapping bleed (Batch-D-style (prev_dt, dt] fix). Causality verified by perturbation test (future-data shock leaves earlier months bit-identical). Validation figures (19.87%/1.54) flagged PRE-FIX — they came from the lookahead version; re-validate.
5. **strategy_metalearner.py — 1-month-stale weight placement (MATERIAL, fixed)**: `weights_hist.iloc[t]` (weights that earned month t in the loop) was placed at month t's end → applied during month t+1 (2 months stale on weekend month-ends). Fixed: placement backed up one month-end so ffill().shift(1) applies w_t during month t. Verified by reimplementing the hedge loop: B_d during months 1-3 == w_1..w_3 exactly. Validation flagged PRE-FIX.
6. **strategy_laa2.py — missing signal shift (MATERIAL, fixed)**: `run()` did `B_m.reindex(daily).ffill()` with no `.shift(1)` — the month-end signal earned the same day's return (one day of lookahead on weekday month-ends). Its own main()/plot helper already applied shift(1), proving next-day was intended. Fixed run(); removed the now-redundant shifts in main/plot helper. Verified: signal at label_m applies from first trading day of m+1, month-end day holds prior signal (12/12).
7. **strategy_ninesig.py — rebalance-day attribution (MINOR, fixed)**: weights recorded post-rebalance on quarter-end days → that day's return attributed to weights decided at its close. Fixed: record pre-rebalance weights (weights held during the day); quarterly mechanics now documented as close-execution affecting the next day. Also corrected the stale TIMING docstring note (claimed B needed shift(1); it doesn't — B[t] is holding-date weights).
8. **strategy_merton_rule.py / strategy_merton_rule2.py — double shift (MINOR, fixed)**: standalone `run()` shifted weights to "apply from next day" then shifted AGAIN in `port_rets = (weights_d.shift(1) * asset_rets)` — one spurious extra day of lag vs the documented intent. Removed the second shift in both. (Standalone research scripts, not runner-integrated; the documented rule1 γσ mis-scaling left untouched.)
9. **strategy_metatrader_nn.py — _monthly_to_daily bleed (MINOR, fixed)**: Batch D's out-of-range flag applied to this batch's file — port_rets[dt] spread over (start-of-month(dt), end-of-next-month]. Fixed to (prev_dt, dt]. Walk-forward training itself verified causal.

### Diagnostic-only fixes (main()/helpers double-shifted an already-shifted B)
Removed the extra `.shift(1)` in main() diagnostics where `run()`→`run_daily_direct` already shifts: highswitch, inflationcompass, ivy, ivytiming, insider, kissmomentum, maxsharpe, mamabear, pairedswitch, papabear, pcp, paa2, movement, ninesig, payout, haavrp, mctriplet, momentumturningpoints, momscale, multicanary, newfound_duration, laa2 (plot helper + main). NOT touched (correct as-is): hymom, neville, medianduration (base-class `weights()` path — res.B unshifted, shift(1) required); novelltacticalbond, overnight (mains don't shift).

### Documentation fixes
- **strategy_insider.py** — DOC-FIX: ALGORITHM INTUITION / WHEN IT WORKS/DOESN'T / DRAWDOWN ANATOMY were ensemble boilerplate (Bates-Granger etc.), completely wrong for insider sentiment. Rewrote for Lakonishok & Lee insider-sentiment timing. Also deduped the double-listed cache file; noted data/insider_opportunistic.csv is absent (opportunistic mode raises FileNotFoundError until built).
- **strategy_kissmomentum.py** — DOC-FIX: same three sections were breakout/Donchian boilerplate. Rewrote for the KISS dual-system momentum blend.
- **strategy_hymom.py** — DOC-FIX: INTUITION/WORKS/DOESN'T were generic bond-timing text. Rewrote for Jostova et al. HY momentum (6m winner, BIL fallback).
- **strategy_ivy.py** — DOC-FIX: WHERE TO FIND RESULTS listed data/carry_divyields.csv (unrelated file). Corrected.
- **9 files gained the full 7-section docstring** (were descriptive-only): maxsharpe, momentumturningpoints, movement, ninesig, novelltacticalbond, openmomentumtrio, optimum3, overnight, payout. Sections written from each file's own documented rules; uncertain drawdown episodes marked "needs review"/"inferred".

### Clean files (reviewed, no issues)
strategy_haavrp.py (parent-method check passed; VRP rolling quantile causal), strategy_herc.py, strategy_hfea_real.py, strategy_ltdchrp.py, strategy_mctriplet.py, strategy_medianduration.py, strategy_mediansector.py, strategy_momscale.py (z-scores/percentiles all trailing-rolling), strategy_multicanary.py (Timestamp→PeriodIndex .get() verified working; stress_score causal), strategy_ocrp.py, strategy_openmomentumtrio.py (monthly blend of realized sleeve returns), strategy_optimum3.py (trailing 126d/60d), strategy_overnight.py (leg accounting documented), strategy_paa2.py, strategy_pairedswitch.py, strategy_papabear.py, strategy_payout.py (1Q lag, expanding tercile), strategy_pcp.py.

### Per-file verdicts
- strategy_haavrp.py — DOC-FIX (main diagnostic shift only)
- strategy_herc.py — CLEAN
- strategy_hfea_real.py — CLEAN
- strategy_highswitch.py — DOC-FIX (main diagnostic shift only)
- strategy_hymom.py — DOC-FIX (rewrote generic bond-timing sections for HY momentum)
- strategy_inflationcompass.py — DOC-FIX (main diagnostic shift only)
- strategy_insider.py — DOC-FIX (rewrote wrong ensemble boilerplate; main diagnostic shift)
- strategy_ivy.py — DOC-FIX (wrong results-file reference; main diagnostic shift)
- strategy_ivytiming.py — DOC-FIX (main diagnostic shift only)
- strategy_kda.py — BUG-FIXED (skipped rebalances + attribution; doc contradictions)
- strategy_kissmomentum.py — BUG-FIXED (vol index misalignment) + DOC-FIX (breakout boilerplate)
- strategy_laa2.py — BUG-FIXED (missing signal shift = 1-day lookahead)
- strategy_libmeta.py — BUG-FIXED (monthly→daily compounding)
- strategy_ltdchrp.py — CLEAN
- strategy_macroholdings.py — BUG-FIXED (in-sample Ridge → walk-forward; feature-date + day-mapping)
- strategy_mamabear.py — DOC-FIX (main diagnostic shift only)
- strategy_maxsharpe.py — DOC-FIX (added 7-section docstring; main diagnostic shift)
- strategy_mctriplet.py — DOC-FIX (main diagnostic shift only)
- strategy_medianduration.py — CLEAN
- strategy_mediansector.py — CLEAN
- strategy_merton_rule.py — BUG-FIXED (double shift)
- strategy_merton_rule2.py — BUG-FIXED (double shift)
- strategy_metalearner.py — BUG-FIXED (1-month-stale placement)
- strategy_metatrader_nn.py — BUG-FIXED (_monthly_to_daily bleed)
- strategy_momentumturningpoints.py — DOC-FIX (added 7-section docstring; main diagnostic shift)
- strategy_momscale.py — DOC-FIX (main diagnostic shift only)
- strategy_movement.py — DOC-FIX (added 7-section docstring; main diagnostic shift)
- strategy_multicanary.py — DOC-FIX (main diagnostic shift only)
- strategy_neville.py — CLEAN
- strategy_newfound_duration.py — DOC-FIX (main diagnostic shift only)
- strategy_ninesig.py — BUG-FIXED (rebalance-day attribution) + DOC-FIX (7-section docstring; TIMING note)
- strategy_novelltacticalbond.py — DOC-FIX (added 7-section docstring)
- strategy_ocrp.py — CLEAN
- strategy_openmomentumtrio.py — DOC-FIX (added 7-section docstring)
- strategy_optimum3.py — DOC-FIX (added 7-section docstring)
- strategy_overnight.py — DOC-FIX (added 7-section docstring)
- strategy_paa2.py — DOC-FIX (main diagnostic shift only)
- strategy_pairedswitch.py — DOC-FIX (main diagnostic shift only)
- strategy_papabear.py — DOC-FIX (main diagnostic shift only)
- strategy_payout.py — DOC-FIX (added 7-section docstring; main diagnostic shift)
- strategy_pcp.py — DOC-FIX (main diagnostic shift only)

### Notes for parent / recommended follow-ups
- **Re-validation needed** (published numbers are pre-fix): kda, kissmomentum, libmeta, macroholdings (was the "best yet" 19.87%/1.54 — expect it to drop under walk-forward), metalearner.
- **Pre-existing data gap**: data/insider_opportunistic.csv missing → insider_opportunistic mode unusable until built.
- **Out-of-batch observation**: strategy_metatrader_nn.py was flagged by Batch D as out-of-range, but it IS in Batch C's range — fixed here.
- No pushes made; commits below are local only.
