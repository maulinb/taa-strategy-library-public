# Source: Zarattini, Pagani & Wilcox (2025) — "Does Trend-Following Still Work on Stocks?"

- **Paper:** Carlo Zarattini (Concretum Research), Alberto Pagani (Univ. of Parma),
  Cole Wilcox (Longboard Asset Management), "Does Trend-Following Still Work on
  Stocks?", SSRN abstract_id=5084316. First version November 26, 2024; this
  version January 17, 2025.
- **PDF:** `paper-page.pdf` in this folder (37 pages), captured 2026-10-19 from
  https://cdn.prod.website-files.com/6666e810f1ece690fd70bf82/6a35c4a1162d9d62827998db_DTFSWOS%20Research%20Paper%20-%20for%20Web.pdf
- **Extends:** Wilcox & Crittenden (2005) white paper "Does Trend Following Work
  on Stocks?" (1950→2024 update; out-of-sample 2005–2024).

## Claims relevant to the implementation

1. **Database:** 31,000 US common stocks (NYSE/AMEX/Nasdaq), 1950–Aug 2024,
   survivorship-bias-free incl. ~24,000 delisted (Norgate). 66,000+ simulated trades.
2. **Liquidity/price filters** (§3.1, close of day *t*): unadjusted close > $10;
   42-trading-day average dollar volume > $1M, CPI-adjusted back in time
   ($80k in 1951, $300k in 1980, $600k in 2005). Stocks failing filters are
   retained until the stop-loss hits (filters gate entries only).
3. **Entry** (§3.2/§4.2): close_t ≥ highest *adjusted* close in history (ATH)
   → buy at open t+1. (ATH on split- and dividend-adjusted closes.)
4. **Exit** (§3.2): trailing stop `Stop_t = ATH_t × (1 − 10·ATR42_t / Close_t)`,
   ratcheted upward only (`Stop_t = max(Stop_{t-1}, …)`); close below stop →
   sell at open t+1. Stat section deducts 0.50%/round-turn.
5. **Skew** (§3.5): avg +0.50R/trade; avg win +1.90R; avg loss −0.70R; win rate
   43.90%; avg winning duration 370 days; **<7% of trades drive all cumulative
   profit**; 8% of trades lose >1R (overnight gaps); 22% win >1R; avg 0.39R
   pre-2005 → 0.31R post-2005.
6. **Theoretical portfolio** (§4, 1991–Oct 2024, Russell 3000 + filters):
   CAGR **15.02%**, Sharpe **0.85**, MaxDD **31.75%**, alpha **6.19%**/yr
   (p≈0.05), beta 0.66, vol 14.93% — vs market 11.18% / 0.54 / 54.68%.
   Dividends reinvested; fractional shares; no costs.
7. **Position sizing** (§4.3): `w~_t,i = (30% / σ42_t,i) × (1 / max(200, N_t))`
   (σ = 42-day annualized vol); leverage capped at 200% via proportional
   scale-down `w = w~ × 2/W̄` when Σw~ > 2.
8. **Realistic costs** (§4.7): IBKR $0.0035/share, $0.35 minimum (sells: doubled
   + SEC fee); I-Star slippage `708·(Q/ADV30)^0.55·σ30^0.71` (bps);
   interest: French RF on cash, 2×RF (min +100bp) on borrowing; no fractional
   shares; AUM reset to initial each January.
9. **Net without Turnover Control** (Table 2): $100k AUM → CAGR **2.45%**
   (alpha −4.63%); $1M → 9.01%; $10M → 12.53% (sweet spot, ~2.5%/yr drag);
   $100M → 10.97% (slippage ≈3%/yr).
10. **Turnover Control** (§4.8): (1) skip rebalancing adjustments below a
    threshold, (2) distribute large/new trades over multiple days,
    (3) skip rebalances whose expected commission exceeds a threshold vs
    notional. **Exact thresholds are NOT published** (footnote 11: "please
    contact us via email at [email redacted]") — any implementation
    must label its TC parameters as reconstruction choices.
11. **Net with Turnover Control** (Table 3): $100k → **12.97%** (commission
    drag ~10%→<1%/yr); $1M → 13.40%; $100M → 12.43% (slippage 3%→1.3%/yr);
    alphas 4.28–5.00, significant; avg leverage ~120%, beta ~0.64.
12. **Alpha stability** (§4.9): cumulative abnormal return vs equal-weighted
    Russell 3000 trends upward; weak in post-crash V-recoveries (2009, 2020 —
    portfolio sits in cash); 2024 alpha >15% (dispersion year).

## Implementation notes for the sandbox build

- Universe substitute: S&P 500 + S&P 600 PIT membership (repo
  `data/membership/*.csv`) — Russell 3000 history not available.
- Panel closes are split-adjusted but NOT dividend-adjusted → ATH reference
  drifts ~1.5–2%/yr vs the paper's total-return ATH; documented deviation.
- TC thresholds are our documented choices (paper's are proprietary).
