# Algorithm Strat: Holy Grail Dual Momentum — Hentea (2020) via Schwoerer, BestFolio (holygraildm)

Source: Toma Hentea, Seeking Alpha, Jan 2020 (original publication 2020-01-31), nicknamed the Holy Grail by Martin Schwoerer; as catalogued by BestFolio, strategy page bestfolio.app/strategies/schwoerer-holy-grail; listed in BestFolio, "8 New Strategies for November, Plus 5 From October" (2026-10-26).
Literature: `docs/literature/web/bestfolio-holy-grail/` (source.md + retrieved page text; NO full-page PDF — no live browser / headless Chromium available to the builder).
Build: `strategy_holygraildm.py` (promoted from `research/sandbox/sandbox_strategy_holygraildm.py` on 2026-10-31; sandbox copy retained as a record; commit/push by the promotion coordinator).
Status: PROMOTED 2026-10-31 (local promotion; commit pending coordinator). LABELED RECONSTRUCTION, verdict VALIDATED-STRUCTURAL — both modes' CAGRs land within 0.45pp of published, MaxDDs within 2.1pp, the Sharpe order matches (schwoerer > hentea), and the worst-drawdown episodes match the published narrative exactly. It is NOT a verified replication of the author's backtest because the 10-fund list is INFERRED from categories on the public page (D0) — the author's tickers are not public. The fund-list caveat must travel with any promotion.
Full-library context: Oct 31, 2026 post-split full-library run (data as of 2026-10-30, `data/final_summary_report.csv`, RUN COMPLETENESS 1683 ran / 0 omitted / 25 quarantined). This strategy was promoted after that run's planning, so its validation numbers below remain the Oct 27-28 standalone validation on the same data vintage, not a row of that run.

## Data

- `data/taa_prices.csv` via `ensure_cache` (AdjClose, daily, through 2026-10-26), per-ticker month-end closes on valid closes only (no forward-fill; a ticker with no close that month-end has no observation).
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored; the strategy self-loads `taa_prices.csv` via `ensure_cache`. If the file is missing/empty it fails loudly naming the manual rebuild step (`python3 data/pull_taa_prices.py`).
- Emerging leg: VWO with EEM before 2005-03-10 — the stand-in the page itself discloses ("VWO: EEM before Mar 10, 2005").
- T-bill leg: BIL with SHY (1-3yr Treasuries) before BIL's 2007-05-30 launch (labeled D2).
- Switch leg: the actual Vanguard Total Bond Market fund VBMFX (in the cache since 1986) — no proxy needed.
- Deviations (from the docstring): (D0) the fund list is inferred, not the author's; (D5) MDY's last close in the cache is 2026-10-16 (stale vs 2026-10-26 for the other funds), so the final held month (Oct 2026) uses a truncated MDY return — one month only.

## Signals (monthly, month-end closes)

- 3-month total return per fund = month-end close / close 3 months earlier − 1.
- Risk switch: if VBMFX's 3-month return < T-bills' 3-month return → 100% risk-off leg for the next month; otherwise hold the four funds with the highest 3-month return at 25% each.
- Risk-off leg: BIL (schwoerer) or TLT (hentea) — the ONLY difference between the modes.
- Execution: month-end closes (house convention — the page does not specify close vs next open). Costs: 10bp one-way on traded notional (BestFolio convention; the page's "scaled up to 3x under stress" is unspecified and NOT modeled).
- First decision month-end Feb 2005 (GLD, first close 2004-11-18, is the binding constraint once EEM stands in for VWO); first held month Mar 2005. Window Mar 2005–Oct 2026, 260 held months.

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Per-mode parameters |
|---|---|---|
| `schwoerer` | Schwoerer default — risk-off leg 100% BIL (cash) | Menu: SPY/QQQ/MDY/EFA/VWO(EEM pre-2005-03-10)/FXI/VNQ/GLD/TLT/LQD; switch VBMFX vs BIL(SHY pre-2007-05-30); top 4 at 25%; lookback 3m; cost 10bp one-way |
| `hentea` | Hentea original — risk-off leg 100% TLT (long Treasuries) | Same menu, switch, top-4 and cost as `schwoerer`; risk-off leg TLT instead of BIL |

Inferred ticker mapping (LABELED, not the author's): US large SPY, tech QQQ, mid-cap MDY (S&P MidCap 400 — IWM is small-cap), international EFA, emerging VWO, Chinese FXI, real estate VNQ, gold GLD, long Treasuries TLT, corporate bonds LQD. Each mode carries its own `"tickers"` dict (role → ticker); logic reads config, never literals.

## Portfolio construction

- Monthly rebalance at month-end closes; top 4 at 25% each when risk-on, 100% risk-off leg when risk-off. Risk-off months: 38.8% of the window (both modes — the switch is identical; only the leg differs).
- No leverage, no shorting, fully invested at all times (cash leg included).

## Validation (2026-10-27, live funds, Mar 2005–Oct 2026, monthly, Sharpe above T-bills, 10bp cost)

| Mode | Ours CAGR / Sharpe / MaxDD | Months / Final | Trailing 12m |
|---|---|---|---|
| schwoerer | 11.29% / 0.801 / −16.69% | 260 / 10.16x | −4.38% |
| hentea | 11.70% / 0.666 / −40.56% | 260 / 10.99x | −5.66% |

Published (Feb 2005–Oct 2026): schwoerer 11.7% / 1.00 / −18.7%; hentea 11.7% / 0.76 / −42.6%; trailing 12m −5.16%. SPY same window (ours): 10.90% / −50.78% vs published 11.0% / −55.2% (published MaxDD is daily; ours is monthly — the gap is in the expected direction). Re-run reproduces the numbers exactly (diff of two runs: empty).

CAGR gaps: schwoerer −0.41pp, hentea 0.00pp. MaxDD gaps: schwoerer +2.0pp (shallower), hentea +2.0pp — both within 2.1pp. Sharpe gaps: schwoerer 0.801 vs 1.00, hentea 0.666 vs 0.76 — plausibly the inferred menu differing from the author's, monthly vs daily computation, and the 10bp cost. Worst drawdowns: schwoerer peak 2007-10 → trough 2009-02 → recovered 2009-05 (GFC — published worst is also 2008-2009); hentea peak 2021-11 → trough 2023-10 → unrecovered at Oct 2026 (2022 bond crash — published −42.6% from the Dec 2021 high). The schwoerer-vs-hentea gap (−16.69% vs −40.56%) is entirely the risk-off leg: cash cannot fall, long Treasuries fell ~30% in 2022.

Distinct from root `strategy_holygrail.py` (Raschke/Connors ADX pullback — name collision, not a duplicate; verified by reading that file's spec, 2026-10-27). Distinct from other dual-momentum library entries: the only one ranking ten funds on 3-month return with a bond-vs-bills switch and a top-4 equal-weight hold.

## Flags owed

- Fund list is inferred (D0) — any promotion must carry the LABELED RECONSTRUCTION label and the inferred mapping; do not present ours-vs-published as a replication of the author's backtest.
- Sharpe is below published on both modes (0.80 vs 1.00; 0.67 vs 0.76) while CAGR/MaxDD match closely — worth a second look at promotion time (menu sensitivity: try IWM vs MDY for mid-cap, or VEA vs EFA, and check whether the author's menu closes the Sharpe gap), but not a blocker for the structural verdict.
- MDY stale last close (2026-10-16) truncates the final held month's MDY return — one month, disclosed in D5.
- Hentea mode is still below its Nov 2021 high at Oct 2026 (~5 years underwater) — the 2022 bond-crash drawdown has not recovered; any promotion note should say so plainly.

## `_ext_gcf` mode (low-drawdown extension, Nov 25, 2026)

`schwoerer_ext_gcf`: same rules; the gold leg is a CHAIN-LINKED series
— GC=F (COMEX gold futures) returns before GLD's first valid date
(seam 2004-11-18), GLD returns after it; post-seam month-end closes
equal GLD exactly. Built by `_splice_gold_prices()` in `_load()`:
`m["GOLD"]` = month-end closes of the spliced daily series. GLD was
the last unstitched menu leg (BIL already stitched via SHY, VWO via
EEM in-file). The mode holds a futures contract, not bullion, before
the seam — roll/contract difference disclosed; the `_gcf` tier label
marks it.

| Mode | New start | CAGR / Sharpe / MaxDD-d / MaxDD-m | Overlap vs original |
|---|---|---|---|
| `schwoerer_ext_gcf` | 2005-02-28 | 11.26% / 1.135 / -16.69% / -16.69% | digit-exact on the rebased window (dCAGR +0.00pp, max\|dret\| 2.2e-16, 0 diff days) — PASS |

Window end 2026-11-30 (monthly curve). CORRECTION to the audit's
conditional start 2005-01-31: measured 2005-02-28 — FXI (first valid
2004-10-08) binds, not VNQ (2004-09-29). Warmup-prefix note: the
Mar-2005 monthly return differs by 7.5bp — the original's first-held-month
full-entry turnover cost vs the `_ext` already invested; absorbed by the
window-start rebase (batch-A style). Canonical CAGR 11.26% vs the
paper-convention `main()` 11.51% — the §7.1 calendar-year convention
(same as the original: canonical 11.58% vs `main()` 11.26%). Figures
standalone, runner-equivalent panel, canonical `compute_stats`;
runner-trial verified (coordinator-run FILE_FILTER trial, Nov 25, 2026: 45 ran, 0 omitted).
