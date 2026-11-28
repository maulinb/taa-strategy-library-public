# Algorithm Strat: Post-Earnings Announcement Drift — Bernard & Thomas (1989) (pead)

Source: Victor L. Bernard & Jacob K. Thomas, "Post-Earnings-Announcement Drift: Delayed Price Response or Risk Premium?", Journal of Accounting and Economics 11(1), 1989. Earlier foundations: Ball & Brown (1968); Foster, Olsen & Shevlin (1984). SUE comparison: Livnat & Mendenhall (2006).
Literature: paper-map row `data/paper_algorithm_map.csv` line 409 (search "pead").
Build: `strategy_pead.py` (repo root; PROMOTED 2026-11-19, PR #221).
Status: PROMOTED 2026-11-19 (PR #221 — Maulin: "Release pead", Nov 19 ~15:20 HST). **VERIFIED RULES, WEAKER SUE PROXY** — seasonal random-walk SUE (no analyst data). The Nov 2026 #40 fix restores the code bit-identically to its pre-change behavior (see Validation); the drift vs the Oct 15 baseline is SUE-panel data vintage, closed as a known discrepancy by the §5.5 frozen-snapshot validation (snapshot 2026-11-13 reproduces the fresh validation bit-identically) + runner trial (2/2 modes, 0 omitted).

## Data

- SUE panel `data/pead_sue.parquet` via `ensure_cache` (382 monthly rows, calendar month-end stamped). Built by `build_panels()` from `data/fundamentals_quarterly.csv` (EPS = netIncome / weightedAverageShsOut from the quarterly income statement; requires 12 quarters of EPS history per name). A fresh build from the current fundamentals reproduces the cached panel exactly (max |SUE diff| 0.0, Nov 2026).
- `data/sp500_prices.parquet` via `ensure_cache` (PIT S&P 500 daily closes, 1995+) for holding-period returns.
- PIT membership from `data/membership/sp500.csv` (unchanged since Oct 11, 2026).
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored; the strategy self-loads the caches above. If the SUE parquet is missing, `load_sue_panel` falls back to `build_panels()` (writing to the repo data dir) instead of silently degrading.
- Assumptions (flagged in the docstring): (A1) seasonal random-walk SUE proxy — Livnat & Mendenhall show analyst-based SUE is stronger; ours is the weaker but implementable variant; (A2) 45-day reporting lag after quarter-end (conservative; actual 10-Q deadlines are 40/45 days); (A3) SUE freshness — only quarters ending within 180 days of formation are ranked; (A4) overlapping 3-month cohorts, equal-weighted, no transaction costs (turnover is high); (A5) short side is a paper short (no borrow costs, no hard-to-borrow constraints); (A6) EPS needs 12 quarters of history.

## Signals (monthly, month-end formation)

- SUE for quarter q: SUE_q = (EPS_q - EPS_{q-4}) / std(seasonal EPS diffs over the prior 8 quarters), cross-sectionally winsorized at the 1st/99th percentiles each quarter (the standard time-series SUE).
- At each month-end M, the universe is PIT S&P 500 members whose latest quarter was reported >= 45 days ago and whose SUE is computable and fresh (quarter-end within 180 days).
- Stocks are ranked by SUE into deciles (long-short) or quintiles (long-only).
- Formation-month relabel (Nov 2026 #40 fix): the SUE panel is stamped with calendar month-ends; the Oct 2026 month-end conversion changed the formation-month intersection to trading-day labels without relabeling the panel, dropping 114/382 formation months (382 → 268). Fixed by relabeling the panel index to last-trading-day labels by monthly period (`_relabel_to_trading_days`) before the intersection — all 382 months, 108 cohorts. The fixed numbers are bit-identical to the pre-change code on the same data.
- Holding: each monthly cohort is held 3 months; the portfolio is the equal-weight average of the active cohorts (Jegadeesh-Titman-style overlapping cohorts, to avoid formation-timing luck). The 3-month hold maps the paper's ~60-trading-day drift window onto monthly rebalancing.

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Per-mode parameters |
|---|---|---|
| `pead_ls` | Long top SUE decile / short bottom SUE decile, 3-month overlapping cohorts | long_only = False, n_groups = 10 (deciles), hold_months = 3; each cohort dollar-neutral (long leg +0.5, short leg -0.5) |
| `pead_long` | Long-only top SUE quintile, 3-month overlapping cohorts | long_only = True, n_groups = 5 (quintiles), hold_months = 3; each cohort sums to +1.0 |

Each mode carries its own `"tickers"` dict (cash role: none — dollar-neutral long/short, or long-only with uninvested weight in 0); logic reads config, never literals.

## Portfolio construction

- Monthly formation at month-end closes; 3-month overlapping cohorts, equal-weight average of active cohorts; gross exposure ~1.0 (0.5 long / 0.5 short per cohort in `pead_ls`).
- Gross of transaction costs and borrow costs.
- First position 2017-11-30; last close 2026-10-09; 382 formation months, 108 cohorts.

## Validation (runner path, 2017-11-30 → 2026-10-09, re-measured Nov 2026 after the #40 fix)

| Mode | Ours CAGR / Sharpe / MaxDD | Oct 15 baseline | Δ vs baseline |
|---|---|---|---|
| `pead_ls` | -0.01% / -0.00 / -14.69% | -0.92% / -0.187 / -17.84% | +0.91pp — known discrepancy, data vintage (see below) |
| `pead_long` | 14.66% / 0.85 / -32.81% | 11.91% / 0.804 / -30.27% | +2.74pp — known discrepancy, data vintage (see below) |

Promotion validation (Nov 19, 2026, this PR): standalone re-measurement on the Nov 13 caches reproduces the table exactly (pead_ls -0.01% / -0.00 / -14.69%, pead_long 14.66% / 0.85 / -32.81%, 108 cohorts, 2017-11-30 → 2026-10-09); §5.5 frozen-snapshot run (`data/archives/frozen_snapshot_20261113.tar.gz`, vintage 2026-11-13 — its pead inputs are md5-identical to the run-tree caches) reproduces both modes bit-identically (ΔCAGR 0.00pp, Δstart 0 days); runner FILE_FILTER trial (TAA_OFFLINE=1, `--skip-preflight --no-plots`): 2/2 modes planned and completed, 0 omitted, pead_ls -0.01% / -0.00 / -14.69%, pead_long 14.66% / 0.85 / -32.81% (runner Sharpe = CAGR/vol). The Oct 15 baseline gap (+3.03pp long / +0.79pp ls) is a KNOWN DISCREPANCY — data vintage (Yahoo panel revisions between the Oct 11 and Oct 15 pulls), not code.

Published (1974-86): long-short ~4.5%/quarter (~18%/yr). Replications: quintile long-short ~+3.2% over 60 trading days, ~+5.1% over 120 trading days.

What validates: nothing about the drift survives on recent large-cap data — `pead_ls` is DEAD (mean SUE rank IC vs 63d forward returns = 0.027, t = 1.55, not significant), consistent with the modern decay literature (PEAD no longer broadly significant; persists selectively in large-caps at ~+0.96%, p=0.04). `pead_long` (14.66%/0.85) behaves as a quality/momentum-flavored long book, not as PEAD. The #40 fix itself is verified bit-identical to the pre-change code (code-change effect was only ls -0.12pp, long +0.28pp); the residual gap vs the baseline is SUE-panel data vintage (the panel was rebuilt Oct 15 10:23 UTC from the Oct 10 fundamentals refresh, after the baseline was generated).

Drawdowns (re-measured Nov 2026): `pead_ls` peak 2018-09-04 → trough 2021-03-08, -14.69%, NOT recovered by 2026-10-09 (a 2.5-year grind of a decayed anomaly, not a crash). `pead_long` COVID peak 2020-02-19 → trough 2020-03-23, -32.81%, recovered 2020-08-28; 2018 peak 2018-09-20 → trough 2018-12-24, -19.47%, recovered 2019-04-12; 2021-22 peak 2021-12-29 → trough 2022-06-16, -19.18%, recovered 2023-07-12.

## Flags owed

- PEAD is dead on this universe/window — do not present `pead_ls` as a working anomaly; its value in the library is as a documented honest negative.
- The SUE panel's vintage matters: the panel was rebuilt Oct 15 10:23 UTC from the Oct 10 fundamentals refresh, and a rebuild reproduces it exactly — but the baseline predates that rebuild. Any future baseline must name the SUE panel build (md5 + build time).
- Monthly (not daily) formation; monthly cohorts instead of announcement-day formation; no size adjustment of returns; paper short with no borrow costs.
- KNOWN LIMIT, out of scope (Nov 2026 #43 investigation): the diagnostic `qe` (quarter-end dates) panel is built as datetime64[us] under pandas 3 vs [ns] under pandas 2 — same dates, different resolution. The strategy reads only `d['sue']`, so this is not a pead bug; it is a latent `merge_asof` hazard for any future consumer of `qe`. Normalize to [ns] in `build_panels` if `qe` is ever consumed. DO NOT fix here.
