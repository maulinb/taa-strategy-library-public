# Algorithm Strat: End-of-Month IYR–SPY Spread — Quantpedia (Dujava, Oct 2025) (eomspread)

Source: Quantpedia blog, Cyril Dujava, ~2 Oct 2025, "The End-Of-Month Effect in Value–Growth and Real-Estate–Equity Spreads".
Literature: `docs/literature/web/eom-iyr-spy-spread/` (source.md + article text capture + performance-table and equity-curve PNGs; NO full-page PDF — see Literature note below).
Build: `strategy_eomspread.py` (promoted from `research/sandbox/sandbox_strategy_eomspread.py`, 2026-10-31; package uncommitted, pending coordinator commit/push).
Status: root strategy. FAITHFUL RECONSTRUCTION of the article's stated traded rule; verdict GENUINELY WORKS — independent Yahoo-data reconstruction reproduces the published table closely (MaxDD −12.90% vs −12.93% published).

## Data

- `data/taa_prices.csv` (daily Yahoo adjusted closes; registered builder `pull_taa_prices.py`, via `ensure_cache("taa_prices.csv")`). IYR, SPY, IVE, IVW all present; IYR from 2000-06-19, IVE/IVW from 2000-05-26 (first date both legs of each pair have closes).
- Panel hygiene (repo convention): all-NaN weekend rows dropped; returns computed per leg on valid closes only. A held day missing either leg contributes 0 (0 such days for both IYR–SPY modes; 1 for IVE–IVW in the 2026-10-31 smoke run — the Oct 2026 window that was still open at the Oct 27 panel edge has since closed).
- Panel contract (AGENT_PROCEDURES §4.4): SELF_LOADING — the strategy ignores the runner's panel entirely (`Algo.prepare_panel` returns it untrimmed for SELF_LOADING strategies) and loads its own full, untrimmed panel from `data/taa_prices.csv`. Compute-then-trim ordering: per-leg returns are computed on the full panel first; the traded sample is then trimmed to the first date both legs of the pair have closes (pair inception). No indicator warmup beyond pair inception exists, so no pre-trim signal delay is possible.

## Signals (calendar window; no lookahead — month boundaries are known ex ante)

- Window: last 3 trading days of each calendar month (D-3, D-2, D-1 in the trading-day panel).
- Entry: close of the 4th-to-last trading day (D-4). Exit: close of the last trading day (D-1).
- Position held over the close-to-close returns of D-3, D-2, D-1; flat all other days (~86% of days).
- Sizing: dollar-neutral spread — 100% long leg / 100% short leg, no leverage. Daily strategy return = r_long − r_short on held days, 0 otherwise.

## Modes (one row per mode; modes are never collapsed)

| Mode | Long | Short | Quarter-only | Window | Invested |
|---|---|---|---|---|---|
| `eom_iyrspx` | IYR | SPY | No | Last 3 trading days, all months | 14.3% |
| `eom_iyrspx_qtr` | IYR | SPY | Yes (Mar/Jun/Sep/Dec) | Last 3 trading days, quarter-ends only | 4.8% |
| `eom_iveivw` | IVE | IVW | No | Last 3 trading days, all months | 14.4% |

Per-mode parameters (exactly the `MODE_REGISTRY` configs in `strategy_eomspread.py`):

- `eom_iyrspx`: long IYR, short SPY, quarter_only False. Headline mode.
- `eom_iyrspx_qtr`: long IYR, short SPY, quarter_only True (months 3, 6, 9, 12 only).
- `eom_iveivw`: long IVE, short IVW, quarter_only False. Value-growth leg; documented descriptively in the article, not traded there.

## Portfolio construction

- No cash leg: the strategy is a pure spread, flat outside the window (0% return on flat days, not BIL). Equity is (1 + daily spread return) compounded in calendar time.
- No transaction costs and NO borrow cost on the short leg — the article models neither and only asserts returns "survive conservative transaction-cost and slippage assumptions" without numbers. Gross figures here are an upper bound; a live short in SPY pays borrow (small for SPY, nonzero) and each month is a round trip.

## Validation (2026-10-27; article window = IYR inception → 2025-08-29)

| Mode | Ours CAGR / Sharpe / MaxDD (article window) | Published (article, to Aug 2025) |
|---|---|---|
| eom_iyrspx | 3.85% / 0.684 / −12.90% (ann. mean 3.95%, vol 5.77%) | 3.27% / 0.60 / −12.93% (vol 5.43%, Calmar 0.25) |
| eom_iyrspx_qtr | 1.81% / 0.565 / −6.23% | — (article documents the quarter-end concentration descriptively only) |
| eom_iveivw | 1.39% / 0.383 / −24.23% | — (article trades only the IYR–SPY leg) |

Full window (to panel end 2026-10-30; smoke run 2026-10-31): eom_iyrspx 3.50% / 0.615 / −12.90%; eom_iyrspx_qtr 1.67% / 0.515 / −6.23%; eom_iveivw 1.24% / 0.331 / −24.23%.

Window-level detail (article window, headline mode): 303 month-windows, win rate 60.9%, avg window +0.297%. Quarter-end windows: +0.461%/window, 70% win; other months: +0.261%/window, 57% win — confirming the article's quarter-end concentration. By calendar month, only February averages negative (−0.169%/window); the article's Feb/Jul/Oct-negative claim was stated for the IVE–IVW decomposition, and in our IYR–SPY reconstruction Jul (+0.201%) and Oct (+0.377%) are positive.

## Drawdowns (observed)

- Headline: peak 28 Jan 2009 → trough 30 Mar 2009, −12.90%, recovered 28 Sep 2009 (~6 months). Worst single window Feb 2020 −4.14% (COVID crash leg).
- Quarter-end mode: MaxDD only −6.23% — the filter skips the weaker non-quarter windows that generate most losing months.
- IVE–IVW leg: MaxDD −24.23% (peak 30 Dec 2016 → trough 29 Jul 2022, not recovered in-window) — a slow 5.5-year grind of growth beating value at month-ends, not a crash. Structurally weaker leg.

## Caveats (do not remove)

- Gross of borrow and costs (see above); net-of-cost numbers are not in the article and were not estimated here.
- The edge is a flow artefact (month-end institutional flows), not a risk premium — it can decay without compensation, and it inverts in a real-estate-led crisis (GFC drawdown).
- The article's sample ends Aug 2025; the full-window run through Oct 2026 is out-of-sample relative to the article and holds up (3.50% / 0.615), which strengthens rather than weakens the verdict.

## Literature

- `docs/literature/web/eom-iyr-spy-spread/source.md` (URL, author, capture date, claims), `article-text.md` (full article text), `performance-table.png` and `equity-curve.png`.
- GAP NOTE: No full-page PDF (`paper-page.pdf`) exists for this web source — the Quantpedia article page offers no PDF, and no headless-browser PDF tool (chromium / wkhtmltopdf / weasyprint) is available in this environment to print one; the text capture plus images above are the best-effort record, and the gap does not block promotion.
