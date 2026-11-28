# Source: Wang "trend_vol_target" (financial-agent / fa-quant 1.3.0)

- **URL:** https://github.com/BichengWang/financial-agent
- **Author:** Bicheng Wang
- **Published:** Medium article Nov 2, 2026 (per the build's SOURCE
  section; the article URL was not recovered in this capture — see
  Gaps below). The GitHub repository is the captured source.
- **Captured:** 2026-11-08 (repository page text in `repo-page.md`;
  repo state at capture: default branch `main`, commit
  `a277a39ae59a38feb49db34df6418ce754a9ed91`, 194 commits, 47 stars,
  MIT license, created 2025-09-08).
- **Full-page PDF:** NOT captured — no live-browser PDF tool was
  available in the promotion run (no chromium / wkhtmltopdf /
  weasyprint). Best-effort per the standing web-source rule
  (same precedent as eomspread / sadekoom).

## Claims (as stated on the repository README, captured 2026-11-08)

1. The project is "a Python platform for systematic ETF trading
   that has to earn its way to capital: cost-aware backtests, a
   statistical promotion gate, journaled paper trading and explicitly
   gated Alpaca and IBKR execution." It is beta; "live performance
   is unproven."
2. The example universe is SPY, QQQ, IWM, EFA, EEM, TLT, IEF, LQD,
   GLD, DBC and VNQ, "with weekly next-open fills, whole shares, a
   2% cash buffer and 2 bps half-spread plus 3 bps slippage per
   side."
3. `trend_vol_target` "passes all eight checks with its frozen
   identity `target_vol=0.12, max_weight=0.25` (data through
   2026-10-27, DSR 0.994)."
4. Full-period backtests, 2006-02-06 through 2026-10-12, at default
   parameters:

   | Strategy | CAGR | Net Sharpe | Max drawdown | Turnover/year |
   | --- | --- | --- | --- | --- |
   | Trend vol target | 5.625% | 0.740 | 16.533% | 14.375x |
   | Dual momentum | 11.100% | 0.754 | 26.397% | 10.550x |
   | SPY buy-and-hold | 11.122% | 0.652 | 54.299% | 0.048x |
   | 60/40 SPY/IEF | 8.212% | 0.785 | 31.979% | 0.206x |

5. Promotion gate (walk-forward out-of-sample, 3,528 sessions):
   four-variant search 2006-02-06 to 2026-10-12, OOS Sharpe 0.729,
   DSR 0.996, OOS max drawdown 17.1%, PBO 0.650, "Pass; selects
   0.12 / 0.25"; frozen 0.12 / 0.25, four trials disclosed,
   2006-03-01 to 2026-10-27, OOS Sharpe 0.704, DSR 0.994, OOS max
   drawdown 13.7%, "Pass". The README notes "PBO 0.650 means
   picking the in-sample winner added no reliable value, and the
   choice switched 6 times in 13 folds" — and that "the frozen
   row's walk-forward returns aren't out-of-sample for the choice
   of identity, which used the same history."
6. Paper trading: "Alpaca paper sessions run weekdays before the
   open, starting 2026-10-29. Of 20 sessions required, 6 are
   clean; the 2026-10-30 session halted on a market-data
   download." Live: "Not authorized. Earliest decision 2026-11-30."
7. Frozen config: `examples/quant/paper.toml`; strategy source:
   `src/financial_agent/quant/strategies/trend.py`. The PyPI
   distribution is `fa-quant`.
8. Limitations (README): "Yahoo's adjusted OHLCV is revised
   retrospectively and isn't raw auction data"; "The fixed ETF
   universe carries selection bias. Simulations omit taxes, cash
   interest, capacity, market impact and exact corporate-action
   accounting."

## Implementation notes

- The rule implemented in `strategy_trendvoltarget.py` was verified
  by the parent agent against `trend.py` and `paper.toml` before
  the build; this folder captures the public README claims, not
  the strategy source files themselves.
- Our independent reconstruction (Yahoo adjusted closes, first run
  Nov 3, 2026): 6.29% CAGR / 0.75 Sharpe / −13.95% MaxDD
  (2007-02-09 → 2026-10-30, 1007 nonzero signal weeks) vs
  published 5.625% / 0.740 / −16.533% (2006-02-06 → 2026-10-12).
  Sharpe matches to 0.01; the CAGR/MaxDD differences are
  consistent with our window starting ~1 year later (253-session
  warmup after DBC inception). Promotion re-run Nov 8, 2026:
  6.14% / 0.74 / −13.95% (data through 2026-11-06).
- Deviations from the author's sims, documented in the strategy
  docstring: the 2% cash buffer is omitted from return math;
  whole-share rounding omitted (fractional weights); residual cash
  earns 0 return (no T-bill leg); execution is next-trading-day
  close-to-close via a single shift, where the author uses weekly
  next-open fills.

## Gaps (recorded, not silently fixed)

- The Medium article (Nov 2, 2026) cited in the strategy
  docstring was not located by web search during this capture
  (search returned unrelated results); no Medium URL is recorded
  here. The repository README above carries the same published
  numbers the article reports.
- No full-page PDF (see header).
- `trend.py` and `paper.toml` were read by the parent agent during
  the original build verification but are not copied into this
  folder; only the README text was captured here.
