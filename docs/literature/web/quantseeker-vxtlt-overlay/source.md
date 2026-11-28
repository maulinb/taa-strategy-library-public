# QuantSeeker — ΔVXTLT bond-volatility overlay on a 60/40 — source record

- **Page:** https://www.quantseeker.com/p/can-bond-volatility-improve-a-6040
- **Title:** "Can Bond Volatility Improve a 60/40 Portfolio?"
- **Published:** 2026-10-04 (page metadata: 2026-10-04T23:44:29+00:00)
- **Captured:** 2026-10-22 (full free text; page copy in `page-text.md`
  in this folder)
- **paper-page.pdf:** NOT produced — headless PDF capture was not
  attempted in the sandbox build environment; the full text is saved
  as `page-text.md` instead (precedent: other web folders carry
  page-text.md without a PDF). The three results figures on the page
  are images; the numbers stated in the article text are transcribed
  below.
- **Underlying paper:** Siddartha Kodithyala & Riccardo Rebonato
  (2026), "Can one volatility-manage fixed-income portfolios?", SSRN
  Working Paper 7526798 (Date Written: September 23, 2026). Abstract
  page RETRIEVED 2026-10-22 and saved at
  docs/literature/kodithyala_rebonato_2026_abstract.html; the PDF is
  NOT downloadable anonymously (SSRN Delivery.cfm returns a JS
  challenge page) — see docs/literature/DOWNLOAD_LOG.md. Abstract:
  Δ implied Treasury vol carries short-horizon information about
  Treasury returns across the curve; a Moreira & Muir (2017)
  volatility-managed construction extended to US fixed income
  recovers the positive equity alpha, with Sharpe significantly
  higher than buy-and-hold for every maturity, much lower leverage,
  strictly no-peek-ahead, no severe drawdowns, robust to
  conservative transaction costs. Paper facts below are as reported
  in this post.

## Rules as published (frozen)

- Base portfolio: 60% SPY / 40% TLT, rebalanced monthly.
- Signal (daily): ΔVXTLT_t = VXTLT_t − VXTLT_{t−1};
  z_t = (ΔVXTLT_t − μ̂_{t−1}) / σ̂_{t−1}, with μ̂, σ̂ the expanding
  mean/SD of daily ΔVXTLT estimated using only information through
  t−1; first 252 trading days are the initial estimation period.
- When z_t > c, c ∈ {1, 1.5, 2}: move the TLT sleeve to cash for the
  next session; otherwise hold TLT. One-day horizon, no leverage, no
  shorting; only the risk-reduction side of the paper's signal (the
  paper also adds exposure after large Δ declines).
- Cash earns DTB3 − 50bp, floored at 0. Cost: 2.5bp per TLT transaction.
- Data in the post: FirstRate Data (daily + intraday VXTLT, ETF
  prices); DTB3 from FRED.
- Execution variants: (a) close signal, close-to-close (research, not
  strictly tradable); (b) close signal, next-day open-to-close
  (tradable, TLT repurchased at the following close); (c) 15:45 ET
  intraday signal, close-to-close (tradable via MOC; needs 5-min
  VXTLT, available only from May 2020).

## The underlying paper, as reported in the post

- Studies changes in the MOVE Index vs constant-maturity zero-coupon
  Treasury portfolios, Apr 1988 – May 2026.
- Increases in implied bond volatility predict lower subsequent
  (next-day) Treasury returns; decreases predict higher returns.
  Strongest for large changes; negative across maturities, strength
  varies along the curve.
- Dynamically adjusting Treasury exposure on ΔMOVE produces higher
  Sharpe ratios than unconditional Treasury exposure.
- The post's two translations: MOVE → VXTLT (Cboe TLT-options implied
  vol, 30-day), constructed Treasury portfolios → TLT. "This is
  therefore not an exact replication of the paper."

## Published numbers (post's backtest, net of costs)

- Sample: Dec 2013 – Sep 2026 (VXTLT limits the ETF test to the
  post-2012 period).
- Variant (a), c=1: CAGR 8.99% → 10.40%, Sharpe 0.68 → 0.80,
  MaxDD about −27% → −25%.
- Variant (b), c=2: CAGR 10.55%, Sharpe 0.82 vs 0.68 baseline.
  Year-by-year results "considerably less uniform"; much of variant
  (b)'s improvement is concentrated in 2020 (author's disclosure).
- Variant (c), c=1 (May 2020+ sample): CAGR 6.84% → 8.54%,
  Sharpe 0.36 → 0.50, MaxDD −27% → −25%.
- All 9 threshold × execution overlays beat their baseline on CAGR,
  Sharpe and MaxDD net of costs (author's summary claim; per-cell
  numbers are in figure images, not in the article text).

## Author's own caveats

- Investable VXTLT sample much shorter than the paper's MOVE evidence.
- TLT is the long end of the curve, where the paper's predictive
  evidence is weaker than at some shorter maturities.
- The signal is explicitly short-term; not a long-run Treasury
  market-timing indicator.
- Variant (a) "is not intended as a directly implementable trading
  rule" (signal uses the official close to trade at the close).

## Our replication

- Sandbox: `research/sandbox/sandbox_strategy_vxtlt_overlay.py`
  - Modes: `vx6040_control` (mandatory plain 60/40 control),
    `vxtlt_c1` / `vxtlt_c15` / `vxtlt_c2` (variant (a)),
    `move_c1` / `move_c15` / `move_c2` (LABELED DEVIATION: ^MOVE in
    place of VXTLT, longer history — the paper's original index).
  - Data: `data/vxtlt_overlay_cache.csv` via
    `data/pull_vxtlt_overlay.py` (SPY/TLT/^MOVE from Yahoo, VXTLT
    from Cboe's official index-history CSV — Yahoo serves only 1d/5d
    for ^VXTLT — DTB3 from FRED). Labeled deviations D1–D8 are listed
    in the strategy file's SOURCE block (estimation anchored at
    Dec 2012 to mirror the post's implied data start; full-Cboe-
    history z-scores printed as a sensitivity, not a mode).
  - Validation numbers and verdict: see the strategy file's
    WHERE TO FIND RESULTS section.
