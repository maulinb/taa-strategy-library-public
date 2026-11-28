# BestFolio — SmartStack™ Return-Stacking Overlay Engine

- **URL:** https://bestfolio.app/blog/smartstack-return-stacking-without-giving-up-equity
- **Captured:** 2026-10-21
- **Author:** BestFolio (practitioner blog)
- **Published:** 2026-04-10; **updated:** 2026-10-18 (backtest cards rerun Oct 15, 2026;
  managed-futures history pre-KMLM switched to the BTOP 50 index with DBMF from 2019)
- **Inspiration cited:** Quantica Capital (Zurich), Mar 2026 note
  "If You Can't Beat It, Stack It: How Portable Alpha Overlays May Enhance Equity Returns"

## The overlay ladder (exact, as published)

Applied monthly over a base TAA strategy's allocation:

1. **Return-stacked ETFs first** — where a purpose-built product exists
   (LQD → RSBT, which wraps investment-grade bonds *and* managed futures in one ticker).
2. **3x leveraged ETFs at 1/3 weight** — SPY → UPRO, QQQ → TQQQ, TLT → TMF.
   Same exposure, frees two-thirds of capital.
3. **2x leveraged ETFs at 1/2 weight** — VNQ → URE, VEA → EFO, etc. Frees half of capital.
4. **Synthetic overlay** for assets with no leveraged equivalent (DBC, AGG, BND):
   keep the base position at full weight and add a managed-futures overlay on top.
5. **Cash and the rest** pass through unchanged.

Every unit of capital freed by steps 2–3 is split 50/50 into GLD (gold) and KMLM
(managed futures). No margin, no futures account — works in a standard brokerage.

## Base strategies tested

HAA ("dynamic nine-asset rotation"), VAA-G4 ("breadth-momentum strategy with a 100%
cash defensive mode"), ADM, Composite Momentum (BestFolio Original). Exact ticker
universes are NOT published in the article.

## Published results (current cards, ~Oct 18 2026; Sharpe measured above cash)

| Strategy | Variant | CAGR | Max DD | Sharpe |
|---|---|---|---|---|
| HAA | Standard | 16.4% | −19.5% | 1.10 |
| HAA | SmartStack (Gold+MF) | **18.4%** | −22.7% | 1.05 |
| VAA-G4 | Standard | 16.0% | −20.9% | 0.92 |
| VAA-G4 | SmartStack (Gold+MF) | **18.7%** | **−18.8%** | **0.93** |
| ADM | Standard | 15.7% | −25.8% | 0.85 |
| ADM | SmartStack (Gold+MF) | **15.9%** | −28.3% | 0.82 |
| Composite Momentum | Standard | 12.4% | −20.3% | 0.90 |
| Composite Momentum | SmartStack (Gold+MF) | **16.1%** | −36.4% | 0.86 |

Author's read: VAA-G4 SmartStack is the clearest win (all three columns improve —
rare; happens because the aggressive defensive posture means the overlay only runs
at full intensity during risk-on regimes). HAA SmartStack is "a trade, not a free
lunch" (+2.0pp CAGR, deeper drawdown, lower Sharpe). Composite Momentum's drawdown
stretch (−20.3% → −36.4%) is "the leverage tax from the 3x ETFs showing up in the
worst-case episodes".

## Author's caveats (as published)

- Leveraged ETFs have decay (daily rebalancing); fractional weight reduces but does
  not eliminate it. Full-history backtests include these costs.
- Drawdowns can stretch: gold had its own brutal 1990s; managed futures get
  whipsawed in sharp V-shaped reversals (2025 cited). Works best when the base
  strategy already has a defensive mode.
- Gold and managed futures are cyclical; the last 20 years have been kind to both.
- Past performance does not predict future results.

## Capture artifacts

- `source.md` (this file)
- `page-text.md` — full text extraction of the article body
- `paper-page.pdf` — NOT captured: headless Chromium in this sandbox cannot
  write PDFs (fails even for data: URLs); retry from an environment with a
  working Chrome if the standing web-source PDF rule must be satisfied.

research/sandbox/sandbox_strategy_smartstack.py — labeled reconstruction.
Base universes are our labeled reconstructions (not published); proxy chains are
labeled in the file (BTOP50 unavailable → RYMFX → DBMF → KMLM, the same
substitution the repo's grdg builder documents; RSBT pre-2023 → 50% LQD + 50%
MF; leveraged ETFs pre-inception → underlying×N from daily returns; gold
pre-GLD → GC=F). Verdict: PARTIAL — overlay engine validated, 3-of-4 delta
patterns match the article's cards; VAA-G4 diverges (our Keller-faithful recon
parks in AGG through crises, keeping the overlay at full intensity, while
BestFolio's VAA-G4 goes fully defensive).
