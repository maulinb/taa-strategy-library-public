# AlgoEdge Insights — Momentum 2.0

- **URL:** https://algoedgeinsights.beehiiv.com/p/momentum-2-0-two-fixes-for-the-oldest-strategy-in-quant
- **Page title:** "Momentum Strategy Improvements: Two Research-Backed Fixes"
  (article title: "Momentum 2.0: Two Fixes for the Oldest Strategy in Quant")
- **Author:** Ayrat Murtazin (AlgoEdge Insights, beehiiv)
- **Published:** Oct 19, 2026 (page shows "October 19, 2026"; page
  updated Nov 12, 2026 per the Medium cross-posting)
- **Captured:** Nov 18, 2026
- **Capture contents:** `paper-page.md` (full text of the free portion,
  extracted from the page HTML) + `paper-page.pdf` (same text rendered
  to PDF). The "Pro Quant" section at the end of the page — the full
  Colab notebook, the 2009 crash table, the placebo test detail and the
  live signal — is paywalled and is NOT part of this capture; the
  article's Aug-2026 long/short lists quoted in the strategy docstring
  were read from the page's live-signal section during the Oct/Nov 2026
  sandbox validation.

## Claims (the article's published backtest, Aug 1968 – Aug 2026, net of 0.1%-per-unit-turnover costs)

| Version | Ann. return | Vol | Sharpe | MaxDD |
|---|---|---|---|---|
| Classic industry momentum | 7.1% | 15.9% | 0.44 | −56% |
| + Fix 1: residual ranking | 8.0% | 13.2% | 0.60 | −38% |
| + Fix 2: vol scaling only | 8.4% | 14.0% | 0.60 | −38% |
| Momentum 2.0 (both fixes) | 10.1% | 13.6% | 0.74 | −24% |

- Rules as published: French 49-industry value-weighted panel; residual
  momentum = trailing 11-month sum of market-model residuals (36-month
  beta, min 24) divided by trailing 36-month residual std; long top 10 /
  short bottom 10; book scaled by min(2, 12% / trailing-12-month
  realized vol).
- 2009 crash replay: classic −40.8% in Mar–Dec 2009; Momentum 2.0 −12%.
- Improvement claimed in every decade and every robustness setting,
  plus a placebo test (paywalled detail).

## Implementation note (the promotion's key finding)

The article's printed code forms the signal with
`rolling(11).sum().shift(2)` — a 12-2 formation in decision-month
indexing — which does NOT reproduce any of the published numbers. The
implementation in `strategy_momentum2.py` uses `shift(1)` — the
standard 12-1 skip-one, i.e. the article's own stated t−12…t−2 window
read relative to the holding month — which reproduces every published
figure to rounding (headline 9.91%/13.58%/0.73/−23.97% vs published
10.1%/13.6%/0.74/−24%). See docstring deviation D1 in
`strategy_momentum2.py` and §9 of `docs/specs/strategy_momentum2.md`.

## Capture method

Page fetched Nov 18, 2026; the article body was extracted from the
server-rendered HTML (`paper-page.md`). The managed Chromium in this
environment refuses headless print-to-pdf, so `paper-page.pdf` was
rendered from the same extracted page content with PyMuPDF — same
text, plain layout, no images.
