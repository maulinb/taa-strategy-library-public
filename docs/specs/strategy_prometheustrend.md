# Algorithm Strat: Prometheus Basic Trend Program — Prometheus (@AahanPrometheus / @prometheusmacro), X thread Feb 7, 2026 (prometheustrend)

Source: Prometheus, "Basic Trend Following: Primer", X thread, Feb 7, 2026 (23 tweets).
ThreadReader unroll (read live 2026-11-08): https://threadreaderapp.com/thread/2020234019108266368.html
(also served as PDF at https://github.com/tradingstrategy-ai/docs/raw/refs/heads/master/articles/basic-trend-following-primer.pdf).
Literature: `docs/literature/web/prometheus-basic-trend/` (source.md + full thread text; NO full-page PDF — not producible from this environment, no live browser; precedent: eomspread / trinitypub).
Build: `strategy_prometheustrend.py` (promoted 2026-11-08). The sandbox copy was removed; this root file is the only copy.
Status: PROMOTED. LABELED RECONSTRUCTION of a practitioner thread (no paper, no published numbers).
Verdict: PARTIAL. **Labeled RISK-MANAGED DIVERSIFIER, NOT a beta-beater.** The thread claims the program "outpaces beta and cuts the drawdowns quite a bit" (tweet 22). The drawdown claim is confirmed decisively (base MaxDD −13.55% vs beta −26.27%, roughly halved; Calmar 0.92 vs 0.67) but the "outpaces beta" claim is NOT confirmed: base trails beta by 5.17pp CAGR (12.51% vs 17.68%) at lower vol (9.70% vs 14.21%), Sharpe a dead heat (1.07 vs 1.08). Even the author's levered form (step-4 scale uncapped, diagnostic only, NOT a mode) trails beta on CAGR (16.44% vs 17.68%). Never describe this strategy as outpacing beta.

## Universe

| Role | Ticker | Notes |
|---|---|---|
| stocks | SPY | S&P 500 ETF |
| bonds | TLT | Long-duration Treasuries (labeled builder choice A5: TLT over AGG — the more trend-sensitive leg) |
| gold | GLD | Gold ETF |
| bitcoin | BTC-USD | Bitcoin SPOT price from the repo panel (labeled builder choice A5: spot, not an ETF — IBIT history starts Jan 2024, too short; BITO starts Oct 2021). Trades 7 days/week. |
| cash | BIL | 1–3 month T-Bill ETF; the cash sleeve (uninvested weight earns the BIL monthly return) and the Sharpe risk-free rate |

No shorts, ever (thread tweets 10–11: cost/management burden; assets have upward drift).

## Data

- `data/prometheustrend_daily.csv` via `ensure_cache` (registered in `data/ensure_cache.py`; builder `data/pull_prometheustrend_inputs.py` rebuilds it from `data/taa_prices.csv` — verified byte-identical, 7623 rows). Daily closes for SPY/TLT/GLD/BTC-USD/BIL from 2002-07-01 (TLT inception; BTC-USD joins 2014-09-17; GLD joins Nov 2004). Zeros in the panel are replaced with NaN. Set `PROMETHEUSTREND_REFRESH=1` to re-read `data/taa_prices.csv` and rewrite the cache.
- Monthly closes are derived from the daily panel: forward-fill (last traded price), then month-end last. Month-end labels are CALENDAR month-ends (§2.2 treatment, deliberate — see below); a trailing PARTIAL month is dropped if the last daily observation is more than 2 calendar days before its month-end. Monthly returns are simple percentage changes of the monthly closes.
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored. The engine self-loads the full daily panel, derives the full monthly panel, and computes every signal on that full panel; the track record then starts at the first decision month satisfying the 6-month lookback with complete asset history (compute-then-trim: the trim is the NaN-skip inside the decision loop, not a panel trim — trimming the panel first would shift the start). `Algo.prepare_panel` is never applied to the engine's data because `run()` ignores its argument.

### Month-end labels (§2.2 — verified judgment, not a silent pass)

84 of 293 monthly labels fall on weekends. This is NOT relabeled to the last equity trading day, deliberately: BTC-USD trades 7 days/week, so for this 4-asset universe the month's last trading day IS the last calendar day; relabeling to Friday would mislabel Sunday's BTC close as Friday's (2 days of lookahead on the BTC leg) or require recomputing BTC closes at Friday (different numbers). Equity legs already carry their last-trading-day closes via the forward-fill, and each decision uses only data through its labeled date — no lookahead. The synthetic monthly B/X encoding (below) means the runner's `shift(1)` moves to the next monthly row, not a daily lag, so no rebalance is skipped or delayed by weekend labels.

## Signals (monthly, month-end closes)

All signals are computed at the month-end close (decision date `t`, month index `i`) and held during month `i+1`.

### Step 1 — Beta / benchmark (the hurdle)

Static 60% stocks / 15% bonds / 15% gold / 10% bitcoin (thread tweet 4), monthly rebalance. Implemented as the `prometheus_beta` mode over the same window as `prometheus_base` (see Modes).

### Step 2 — Two-speed binary trend (per asset)

Two lookbacks, 1 month and 6 months. "Rising" = month-end close above the close 1 (resp. 6) months ago — a plain price comparison, NO moving average (the thread says "price are rising over both periods", with no moving average mentioned; verified against the thread text 2026-11-08). The author states the lookbacks are "not optimal in any way" and "not a religion".

| 1-month | 6-month | Trend factor |
|---|---|---|
| rising | rising | 1.0 (full position) |
| one rising, one falling | | 0.5 (half position) |
| falling | falling | 0.0 (flat) |

Breadth `n_pos` = count of positive 1m/6m signals across all assets (0..8 for the 4-asset modes, 0..6 for `prometheus_nobtc`).

### Step 3 — Risk parity (inverse volatility)

Weight each asset inverse to its volatility, equal expected returns assumed ("asset weight = expected/vol relative to rest of universe", tweets 13–15). Labeled builder choice A2: volatility is the standard deviation (pandas default, ddof=1) of the trailing 63 trading days of daily returns per asset, each asset on its own trading calendar (dropna, then the last 63 daily returns ending at the decision date). Inverse-vol weights are normalized to sum to 1; if the total inverse-vol is ≤ 0, fall back to equal weights.

The binary trend signal scales the risk-parity weight (tweet 15). Labeled builder choice A1: the per-asset risk-parity weight is multiplied by its trend factor (1.0/0.5/0.0) and the surviving weights are RENORMALIZED to sum to 1, so the trend filter reallocates across legs rather than leaving cash; the overall exposure level is set by step 4 alone. Without renormalization the trend filter would double-count the de-risking (cash from step 3 AND from step 4).

### Step 4 — Dynamic vol target scaled by breadth (with NO leverage)

Max volatility 15%. Target vol = 15% × (positive signals / total signals) — linear in breadth: 8/8 positive → 15%, 4/8 → 7.5%, 0/8 → 0% (cash). Eight discrete vol levels for the 4-asset modes (six for `prometheus_nobtc`).

Labeled builder choice A3: portfolio vol is the annualized vol of the (trend-scaled, renormalized) portfolio from the trailing 63-day covariance of daily returns on the common trading days (rows where EVERY held asset has a price; BTC weekend returns are excluded from the covariance, though BTC's own vol in A2 uses its full daily series), annualized with √252. Scale = min(1, target_vol / port_vol). If fewer than 20 common-day returns exist, or port vol is not finite or ≤ 0, scale = 1.0.

Labeled builder choice A4 (material deviation, library convention): the thread's step 4 is a LEVERAGE rule — scale exposure UP to reach the target vol when the risk-parity portfolio's vol is below target (in calm periods the 4-asset RP vol is ~8–10%, so the author's program would run ~1.5× levered to reach 15%). This build does NOT lever: the vol scale is capped at 1.0 and the remainder sits in BIL. Consequence: the base mode runs at materially lower vol (and lower return) than the author's program, so the "outpaces beta" claim is tested here in unlevered form only.

### Monthly return

At decision month-end `i`, with next-month monthly returns `mret[i+1]`:

```
r = scale × (w · mret[i+1, assets]) + (1 − scale) × mret[i+1, BIL]
```

where `w` is the trend-scaled, renormalized risk-parity weight vector (sums to 1) and `scale` is the step-4 vol scale. If the BIL next-month return is NaN it contributes 0. If ALL trend factors are 0, `w` = 0 and `scale` = 0, so the month earns the BIL return (100% cash).

## Portfolio construction

- Decision at month-end `i` is held during month `i+1` (monthly rebalance, decision-date aligned — Convention A: no inner shift on B; the runner applies the single execution lag).
- Invested weight = `scale` (0..1); cash weight = `1 − scale`, parked in BIL. Within the invested sleeve, weights are the renormalized trend-scaled risk-parity weights (sum to 1).
- No zero-filling through the warmup: a decision month is skipped unless all assets have a full 6-month lookback (no NaN in the 7 monthly closes `i−6..i`). The track record starts at the first qualifying decision.
- Costs: 0 bps. Sharpe is excess over monthly BIL.

## Modes (one row per mode; modes are never collapsed)

| Mode | Assets | Signals | max_vol | vol_window | Beta weights | Window (first return → last) | n |
|---|---|---|---|---|---|---|---|
| `prometheus_base` | SPY/TLT/GLD/BTC-USD + BIL | 8 (2 × 4) | 15% | 63d | 60/15/15/10 | Apr 2015 → Oct 2026 | 139m |
| `prometheus_beta` | SPY/TLT/GLD/BTC-USD + BIL | — (static) | 15% | 63d | 60/15/15/10 | Apr 2015 → Oct 2026 | 139m |
| `prometheus_nobtc` | SPY/TLT/GLD + BIL | 6 (2 × 3) | 15% | 63d | 60/15/15/10 (unused) | Jun 2005 → Oct 2026 | 257m |

- `prometheus_base` (headline): full rule on all four assets. First decision Mar 2015 (BTC monthly closes start Sep 2014 + 6-month lookback); first return month Apr 2015.
- `prometheus_beta`: the thread's own benchmark — static 60/15/15/10, monthly rebalance. Window is hard-matched to `prometheus_base` (first decision fixed at the 2015-03-31 month-end) for a fair comparison; BTC history is the binding constraint.
- `prometheus_nobtc`: same rule on SPY/TLT/GLD only (6 signals; target vol 15% × breadth/6). Longer window (GLD inception Nov 2004 binds the start; first decision May 2005, first return Jun 2005) and cleaner validation without the bitcoin leg. Its `beta_weights` entry is carried in the registry but unused by the trend engine.
- NO LEVERED MODE. The levered diagnostic below is not a mode and must not be added as one without a new promotion decision.

## Runner encoding

The library runner recomputes returns from B/X with no per-month cost term, so `run()` returns a synthetic single-column B/X (B = 1.0 on the mode name upper-cased, X = 1 + net monthly return; trinitypub / etfrot precedent): a leading flat row at the last pre-window month-end (X = 1.0) makes the runner's `B.shift(1)` reproduce the standalone equity exactly. Verified at promotion for all three modes: returns rebuilt from B/X match `port_ret` to ≤1.11e-16 and final equities are identical (base 3.9166, beta 6.5892, nobtc 5.1352). The real per-name decision-date-aligned weights are in `res.decision_weights` (monthly, indexed by decision date); `res.scales`, `res.breadth`, `res.port_ret`, and `res.equity_curve` are also attached. Runner tax stats for these modes are computed on the synthetic B and are not meaningful.

## Validation (2026-11-08, 0 bps, Sharpe excess over monthly BIL; trailing partial month dropped — last complete month Oct 2026)

| Mode | Ours CAGR / Vol / Sharpe / MaxDD / Calmar | n |
|---|---|---|
| `prometheus_base` | 12.51% / 9.70% / 1.07 / −13.55% / 0.92 | 139m |
| `prometheus_beta` | 17.68% / 14.21% / 1.08 / −26.27% / 0.67 | 139m |
| `prometheus_nobtc` | 7.94% / 7.77% / 0.81 / −13.19% / 0.60 | 257m |

- Head-to-head, common 139m window: base − beta = CAGR −5.17pp, Sharpe −0.02, MaxDD +12.72pp (shallower). `prometheus_nobtc` on the common 139m window: 6.51% / 0.59 / −10.85% vs beta 17.68% / 1.08 / −26.27%.
- Base diagnostics: mean vol scale 0.756; scale < 1 in 53.2% of months. Breadth: 8/8 signals positive in 14 months, 0/8 in 3. Mean invested weights: SPY 0.385 / TLT 0.224 / GLD 0.267 / BTC-USD 0.103. Nobtc mean vol scale 0.804.
- LEVERED DIAGNOSTIC (same code, step-4 scale uncapped — the thread's rule as stated, NOT a mode): 16.44% CAGR / 13.13% vol / 1.08 Sharpe / −15.77% MaxDD / 1.04 Calmar; mean scale 1.00×, max scale 3.11×, levered in 47% of months. Even the author's levered form trails beta on CAGR by 1.24pp at similar vol, with Sharpe identical and MaxDD still far shallower. The levered form needs up to ~3× leverage in calm periods — a real implementation cost (borrow, futures margin) not modeled here.
- No published numbers exist to validate against; the comparison is ours-vs-thread-benchmark over the same window, not ours-vs-published.

### Drawdown anatomy (observed, this build)

- 2022 Fed-tightening / inflation bear (worst): base peak Aug 2021 → trough Aug 2022, −13.55%, recovery Feb 2024. Beta over the same episode: peak Dec 2021 → trough Sep 2022, −26.27%, recovery Dec 2023. Mechanism: the trend filter cut the SPY and BTC legs as their 1m/6m signals broke and the vol target fell with breadth, and risk parity kept any single leg from dominating — but stocks AND bonds fell together (the stock-bond correlation flipped), so the filter could only dampen the loss, not avoid it; gold did not offset enough. Lesson: trend + risk parity roughly halves the bear drawdown versus static beta, but a joint stock/bond decline still produces the strategy's worst episode. Calendar 2022: base −11.24% vs beta −23.02%.
- 2015 China-devaluation / oil slide: base peak May 2015 → trough Sep 2015, −8.66%, recovery Feb 2016. Mechanism: SPY and BTC trends broke together in the summer selloff; the 1-month leg sized down quickly but the 6-month leg held half weight through the fall, and TLT's rally only partly offset. Lesson: the two-speed design means the slow leg always rides part of a fast correction — the price of staying invested for V-shaped recoveries.
- Q4 2018 selloff: base peak Jan 2018 → trough Oct 2018, −7.74%, recovery May 2019 (beta −12.94% peak Jan 2018 → trough Dec 2018). Mechanism: same as 2015 — the fast leg exited, the slow leg lagged, and the December flush hit the residual half-weights. Lesson [inferred]: in a grinding multi-month decline the half-weight state persists for months, which is why the drawdown is shallower than beta's but not small.
- Non-episode: COVID crash, Feb–Mar 2020 [observed]. Base produced no top-3 drawdown in 2020 and finished 2020 +25.68% — but beta finished 2020 +39.06%, mostly on bitcoin's rebound. Mechanism: the 1-month signals flipped in March and cut exposure into the crash, then re-entry lagged the V-recovery while BTC ripped. Lesson: the filter trades upside for downside protection; in a V-shaped crash-and-recovery it wins the crash and loses the bounce, which is exactly the CAGR gap vs beta.

## Labeled builder choices (thread leaves these open — recorded as deviations, not paper rules)

- (A1) Trend scaling + renormalization: per-asset RP weight × trend factor, then renormalize to sum 1 (reallocates across legs; exposure set by step 4 alone).
- (A2) Risk-parity vol window: 63 trading days trailing daily-return volatility per asset, at each month-end decision from data through that date. The thread gives no window.
- (A3) Portfolio vol for the step-4 scale: trailing 63-day covariance of daily returns on the common trading days (weekdays where all held assets have prices), annualized with √252; BTC weekend returns excluded from the covariance (its own vol in A2 uses its full daily series). Scale = min(1, target_vol / port_vol).
- (A4) No leverage: scale capped at 1.0; remainder in BIL. The author's program levers up to the target; ours does not.
- (A5) Bond leg = TLT (long duration) rather than AGG; bitcoin leg = BTC-USD spot rather than an ETF; cash sleeve = BIL.
- (A6) Trend definition: close(t) vs close(t−1m) and close(t−6m) on month-end closes. The thread says "price are rising over both periods" with no moving average; this is the literal reading.

## Reproducibility checklist (for the independent reviewer)

1. Rebuild the panel: `python3 data/pull_prometheustrend_inputs.py --force` → must be byte-identical to `data/prometheustrend_daily.csv` (md5 07842d9c6087d3eab7a48922711250f0, 7623 rows, 2002-07-01 → 2026-11-08).
2. Run `python3 strategy_prometheustrend.py` → base 12.51%/1.07/−13.55%, beta 17.68%/1.08/−26.27%, nobtc 7.94%/0.81/−13.19%; AlgoResult final must equal standalone final for every mode.
3. Run `python3 tests/test_prometheustrend.py` → ALL TESTS PASSED.
4. Rebuild returns from each mode's B/X with `(B.shift(1) * (X − 1)).sum(axis=1)` → matches `port_ret` to ≤1e-12 on the common index (one extra leading flat row at the first decision date is intentional).
