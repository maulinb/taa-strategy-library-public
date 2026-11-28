# AlphaPilot Tech Rotation — source record

- **Page:** https://www.alphapilot.tech/playbooks/tech-stock-momentum-rotation-with-trend-filter-and-volatility-brakes-5ddcac
- **Title:** "Tech Stock Momentum Rotation with Trend Filter and Volatility Brakes"
- **Published:** 2026-10-04 (page metadata: 2026-10-04T08:51:58Z)
- **Captured:** 2026-10-21 (full page text re-fetched on promotion day;
  page copy in `page-text.md` in this folder; no PDF — practitioner web
  source)
- **Author:** AlphaPilot user-contributed playbook (practitioner source,
  labeled reconstruction)

## Rules as published (frozen)

- Universe (17 stocks + 1 ETF): AAPL, MSFT, GOOGL, AMZN, META, NVDA,
  TSLA, AVGO, AMD, ORCL, NOW, PLTR, COST, NFLX, QCOM, MU, INTC, SMH.
  Long-only, daily bars, 1x leverage.
- Every daily close, four steps:
  1. Trend filter: eligible only if close > 50-day SMA.
  2. Momentum filter: 63-day return > 0.
  3. Ranking: rank eligible by 63-day return, keep top 6.
  4. Sizing: inverse 20-day-vol weights, 30% cap then rescale, whole
     book multiplied by a risk scale.
- Two volatility brakes (risk scale starts at 1.0): average across the
  universe of (20d vol / 100d vol) > 1.3 → scale halved; fewer than 3
  names pass the filters → scale halved again; none pass → cash.
  Exposure steps: 100% / 50% / 25% / 0%.
- Sizing formula as printed on the page:
  w_i = s · min((1/σ_i)/Σ_j(1/σ_j), 0.30) / Σ_k min((1/σ_k)/Σ_j(1/σ_j), 0.30)
  (single-pass cap-then-rescale; the page notes the cap "is not a hard
  limit when only a few names qualify" because of the rescale).

## Published numbers (author's backtest, 2024-06-03 → 2026-08-20)

- $10,000 → $20,979.77 (+109.8% total)
- Sharpe 1.48; MaxDD 27.9% (longest drawdown 118 days)
- 2,587 trades, 74.0% win rate, profit factor 1.48
- Turnover averaged 30.7% of equity per day (~171× equity over the test)
- Costs/funding NOT included: "Real fees, slippage and funding would
  reduce the return."

## Author's own caveats (quoted/paraphrased from the page)

- Universe is a hand-picked list of today's large growth names
  (hindsight selection); names are correlated (mostly tech/semis), so
  six holdings diversify less than the count suggests.
- Test covers a little over two years; a hindsight universe and a short
  sample both flatter results.
- Sideways markets are the hard case (50-day crossings whipsaw); sharp
  V-shaped rebounds are re-entered late (needs close > SMA50 AND
  positive 63-day return).

## Our replication

- Sandbox: `research/sandbox/sandbox_strategy_techrot.py`; promoted
  2026-10-21 to `strategy_techrot.py`.
- Author window: ours +116.4% total / Sharpe 1.27 / MaxDD −27.7% /
  turnover 30.6%/day vs author +109.8% / 1.48 / −27.9% / 30.7%/day —
  STRONG replication.
- Full history (2015-06 → 2026-10-20): base 33.20%/1.27/−36.76%;
  10bp cost mode 23.85%/0.97/−39.92% (~9.4pp/yr cost drag — the
  author's turnover warning is the dominant real-world fact; the 10bp
  mode is the honest headline).
