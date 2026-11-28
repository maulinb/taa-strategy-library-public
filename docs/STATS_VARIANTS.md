# Canonical performance statistics (Proposal #34, issue #34)

Standardised Nov 14, 2026 (PR: proposal #34). This file is the library's single
source of truth for how CAGR, Sharpe, and max drawdown are defined. The historical
variants inventory this file used to hold (Oct 2026, pre-standardisation) is at the
bottom; it is history, not current practice.

## The canonical definitions

The runner's definitions are canonical — the dashboard, paper map, and all docstring
"ours" figures are runner figures, so everything else standardises onto them.

| Metric | Definition |
|---|---|
| **CAGR** | Geometric: `(E_last / E_first) ** (1 / Y) - 1`, `Y` = calendar days between the first and last equity observation / 365.25. Not bar-count years (`n/252`, `n/12`), not arithmetic mean × 252. |
| **Vol** | Std (ddof=1) of simple returns at native frequency: √252 daily / √52 weekly / √12 monthly, with day-split detection (see below). |
| **Sharpe** | `CAGR / Vol`, risk-free rate 0%. Not mean/std annualised (differs by ~Vol/2). |
| **MaxDD** | `min(E / running_max(E) - 1)` on the native-frequency equity series. Month-end-sampled MaxDD understates intra-month troughs. |

**Day-split detection.** Some meta-strategies split a monthly return geometrically
across the month's trading days, producing a daily series whose within-month returns
are near-constant. Daily annualisation would understate vol ~4.6×, so when >90% of
months have near-zero within-month return variance (std < 0.1% of the mean daily
return), vol is computed from month-end returns with √12 instead. The detection is
part of the canonical implementation, not a per-strategy choice.

**Edge cases.** Empty or single-point series → NaN; same-day first/last (years ≤ 0)
→ all zeros; flat series (vol 0) → Sharpe 0; MaxDD of a flat series is 0.

## Where it lives

- `taa_common/metrics.py::perf_stats(equity)` — the single implementation. Returns
  `{Start, End, CAGR, Vol, Sharpe, MaxDD, equity, final_weights}`.
- `taa_common/metrics.py::annualized_vol_and_sharpe(equity, cagr)` — the vol/Sharpe
  half, used by the legacy variants that delegate to it.
- `utils_plotting.py::compute_stats` / `compute_stats2` /
  `annualized_vol_and_sharpe` — thin delegates to `taa_common.metrics` (same
  contracts, including `compute_stats2`'s years≤0 quirk of omitting `End`).
- The runner's `record()` calls `compute_stats` on the dropna'd, normalised,
  first-position-trimmed equity — so runner figures ARE canonical figures.
- `data/rebuild_site_data.py::curve_stats` calls `perf_stats` on the daily equity
  series, so detail/master numbers equal the runner's for the same mode. (The
  month-end resample in that function is display only — the stored equity/drawdown
  series. Start/End are the daily first/last observation dates, matching the runner.)
- Tests: `tests/test_canonical_stats.py` — hand-computed synthetic series,
  Sharpe == CAGR/Vol, day-split detection, monthly series, edge cases, delegate
  contracts, and reproduction of the Nov 11 2026 full-run numbers
  (`final_summary_report.csv`) from the saved equity curves to <1e-6 on a 120-mode
  sample. Procedures rule: `docs/AGENT_PROCEDURES.md` §2.7.

**New stats code MUST call `perf_stats`. Do not write another local CAGR/Sharpe/MaxDD.**

## What #34 changed (Nov 14, 2026)

- `taa_common/metrics.py`: all 14 legacy variants (`_metrics`, `monthly_stats`,
  `compute_perf_summary`, `monthly_stats_v2/v3`, `_stats_from_weights`,
  `stats_9abae25`, `stats_from_weights_6414771`, `stats_from_weights_c4de839`,
  `stats_550c74a`, `stats_95661df`, `stats_d0205d6`, `stats_2e707b8`,
  `metrics_d961f46`) now delegate to `perf_stats` with signatures and return keys
  preserved. Runner figures unchanged (reproduces the Nov 11 2026 run to <1e-6).
- `utils_plotting.py`: `compute_stats`, `compute_stats2`,
  `annualized_vol_and_sharpe` are now thin delegates.
- ~45 strategy-local stats functions migrated to `perf_stats` (same input → same
  output shape). Their standalone figures moved toward the runner's: the Sharpe
  change (mean/std → CAGR/vol) is the usual move (~Vol/2, typically 0.03–0.10);
  CAGR moves only where the old code used bar-count years or month-end endpoints
  (typically 0.0–0.3pp); MaxDD moves only where the old code sampled month-end
  (deeper now, intra-month troughs included). The full before/after reconciliation
  table is in the proposal-#34 PR body.
- `data/rebuild_site_data.py::curve_stats`: Sharpe was monthly mean/std × √12 —
  now canonical. CAGR was month-end-endpoint — now daily-endpoint (canonical).
  MaxDD was already daily (canonical) and is unchanged. Site-data numbers now
  equal the runner's for the same mode.
- Docstrings updated only where they quoted a standalone figure that moved; runner
  figures (the usual docstring quote) did not move.

## Deliberate exceptions — PAPER-CONVENTION, labelled in the docstring

These helpers replicate a paper's (or publisher's) reported figures with a different
convention. They are kept on purpose and labelled `PAPER-CONVENTION` in their
docstring. They must never be quoted as the strategy's headline figure; the runner
(canonical) figure is the headline.

| Function | Convention kept | Why |
|---|---|---|
| `strategy_asymstickynco._stats` | Sharpe on monthly excess over ^IRX (paper Sec. III-B) | Replicates Supriadi's reported figures |
| `strategy_prometheustrend._stats` | Sharpe excess over monthly BIL; CAGR bar-count (12/n) | Replicates Prometheus's reported figures |
| `strategy_qlambda._paper_style_stats` | Monthly excess Sharpe × √12; Sortino downside at 0% | Replicates the paper's Table 1 |
| `strategy_holygraildm._stats` | Sharpe above T-bills; CAGR bar-count (n/12) | BestFolio's definition |
| `strategy_eomtreas._monthly_stats` | Monthly Sharpe mean/std × √12 | Paper's unit of analysis (Tables 1/3) |
| `strategy_prerefund._event_stats` | Event-day series annualised (mean × 252) | Paper Table 7 convention |
| `strategy_valueboom._stats` | Excess-return Sharpe (paper-style) | Replicates the paper's figures |
| `strategy_sadekoom._stats` (`sharpe_tb`) | Sharpe excess over cash/TB | Kept alongside canonical `sharpe0` |
| `strategy_vxtlt_overlay._stats` (`sharpe`) | Sharpe excess over DTB3 | Kept alongside canonical `sharpe_total` |
| `strategy_gayedvix2._stats` (cash branch) | Sharpe excess over cash when a cash series is given | Paper-style; RF=0 path is canonical |
| `strategy_triggerratchet` | Documented mixed gross/net design | Deliberate design, see its docstring |
| `taa_common/metrics.qp_sharpe` | Quantpedia-style mean/std Sharpe | Labelled helper, not a headline path |
| `strategy_quantpedia_gtaa._paper_metrics` | perf/stdev, perf/MaxDD | Already canonical-equivalent (perf IS the canonical CAGR, stdev daily √252) |
| `strategy_gat._stats_monthly` | Dual: paper-style Sharpe + `runner_sharpe` (CAGR/vol) | Already dual-labelled |

## Left alone (not headline stats paths)

Optimizer internals (`_max_sharpe*`, `_perf_fee`, `_hypothetical_ls_sharpe`),
event/window/trade stats (`_trade_stats`, `_bucket_stats`, `_window_stats`,
`trend_regression_stats`), drawdown-episode finders, and `result.py`'s Sharpe
(unused by the runner path). `strategy_shu_jump._perf_summary` was already
canonical (CAGR/vol) and was not touched. `strategy_merton_rule[2].get_stats`,
`strategy_eaa/vmm/paa2.compute_performance` were already canonical.

## History — the pre-standardisation variants (Oct 2026)

Before #34 the library computed CAGR / Sharpe / MaxDD with 65 separate functions
(excluding ones already imported from `taa_common`). FX-RF3 merged only the 9 pairs
that were byte-identical (same AST) into `taa_common/metrics.py`; everything else
differed in ways that could change reported numbers, so it was left in place. The
dimensions on which the copies differed:

| Dimension | Variants seen | Effect |
|---|---|---|
| CAGR horizon | `years = days/365.25` (calendar) vs `years = n_obs/252` (trading days) vs monthly `n/12` | Calendar vs bar-count years differ when the series has holidays/gaps or weekend rows; typically 0.0–0.3pp CAGR. |
| CAGR vs arithmetic | geometric CAGR vs `mean(daily)*252` | Arithmetic overstates by ~σ²/2 (≈1–2pp for equity-like vol). |
| Sharpe annualisation | `sqrt(252)` daily, `sqrt(52)` weekly, `sqrt(12)` monthly, or CAGR/vol (utils_plotting.compute_stats) | Monthly vs daily Sharpe differ through autocorrelation; CAGR/vol ≠ mean/std. A weekly series annualised with `sqrt(12)` understates vol ~2.08× and inflates Sharpe ~2.08× (fixed Nov 2026: weekly detection in `taa_common/metrics.py`). |
| Risk-free | 0% vs FRED/French RF subtracted (several sources: TB3MS, French RF daily, BIL/SHV returns) | RF-adjusted Sharpe is lower by roughly RF/vol. |
| Std dev | pandas default ddof=1 vs numpy/ddof=0 | Tiny (<0.1% relative) on long samples. |
| Equity construction | given equity vs `cumprod(1+r)` from returns, with/without dropping the first NaN | Can shift start date by one bar. |
| Max drawdown | from running peak of equity (all) — but on daily vs month-end sampled equity | Month-end MDD understates intra-month troughs. |
| Edge cases | return 0.0 vs NaN when std==0 / years<=0 | Affects only degenerate runs. |
| Extras | some add Sortino, Calmar, vol, win-rate, trade stats | No effect on the core three. |

The Oct 2026 per-function inventory (65 functions, AST hashes) was retired with the
standardisation; the pre-#34 file is preserved in git history
(`docs/archive/STATS_VARIANTS.md` at commit `cfc8ed65`).
