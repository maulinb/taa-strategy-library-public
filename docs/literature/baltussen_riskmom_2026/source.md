# Source: Baltussen, Dom, van Vliet & Vidojevic (2026), "Momentum factor investing: Evidence and evolution"

- **Paper:** Baltussen, Guido, Sipke Dom, Bart van Vliet & Milan Vidojevic,
  "Momentum factor investing: Evidence and evolution", forthcoming in the
  Journal of Portfolio Management, 2026.
- **SSRN:** 5561720 (SSRN page gated; full text paywalled) — rules for the
  sandbox build come from the **CFA Institute summary** below, labeled as a
  labeled reconstruction from summary.
- **CFA Institute summary (captured 2026-10-21):**
  https://rpc.cfainstitute.org/blogs/enterprising-investor/2025/momentum-investing-a-stronger-more-resilient-framework-for-long-term-allocators
  (published 2025-12-17, "Momentum Investing: A Stronger, More Resilient
  Framework for Long-Term Allocators").
- **Quantpedia listing:** https://quantpedia.com/strategies/momentum-factor-effect-in-stocks
  (abstract: momentum "exposed to crash risk, but ... risk-managed momentum
  strategies mitigate the crash risk and improve the risk efficiency of the
  momentum factor").

## Claims ledger (from the CFA Institute summary + published abstract)

1. Sample: momentum factor evidence across **46 countries and up to 150
   years** of data; >4,000 portfolio-specification variations (all with
   positive Sharpe; median Sharpe 0.61, range 0.38–0.94).
2. Long-run: simple long-short price momentum 1866–2024 turned $1 into
   >$10,000 — **annualized returns ≈8–9%**.
3. **Crash risk:** traditional price momentum has **maximum drawdowns as
   large as −88%**, with left-skewed, fat-tailed returns.
4. **EW_ALL (NOT buildable):** equal-weighted composite of price momentum +
   **ten alternative momentum signals** (fundamental, residual,
   anchor/52-week-high, industry, network, factor momentum, ...). The
   ten-signal list is not public; composite "delivers higher average
   returns, stronger t-statistics, and substantially improved drawdown
   characteristics". NOT implemented in the sandbox — documented gap.
5. **RM_MOM (the built rule):** "we implement **volatility-scaling at both
   the portfolio and stock levels**, dramatically reducing drawdowns and
   improving Sharpe ratios. The resulting risk-managed momentum strategy
   (RM_MOM) delivers **annualized returns of nearly 18% at volatility
   comparable to standard momentum, with drawdowns cut nearly in half.**"
6. Multi-dimensional view: momentum transitioned from pure price trends to
   fundamental / firm-specific / network-based trends; alternative signals
   are imperfectly correlated with price momentum and with each other.

## Build notes

- Exact RM_MOM construction details (vol-target level, trailing windows,
  weighting scheme) are NOT public — the sandbox implementation
  (`research/sandbox/sandbox_strategy_baltussen_riskmom.py`) is a LABELED
  RECONSTRUCTION: stock-level = inverse trailing-vol weighting within
  winner/loser legs of a 12-1 cross-sectional sort; portfolio-level =
  ex-ante vol targeting to the unscaled momentum portfolio's own
  full-sample vol (operationalizes "volatility comparable to standard
  momentum"), capped at 2× leverage.
- Published absolute numbers (~18% return) come from a 46-country,
  150-year sample; the sandbox validates the STRUCTURE (vol parity with
  unscaled momentum + drawdown roughly halved) on the repo's S&P 500 PIT
  panel (2016+), not absolute levels.
