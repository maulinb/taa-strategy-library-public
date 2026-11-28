# Algorithm Strat Spec — fundgrowth (Fundamental Growth)

Source: Rob Arnott, Christopher Brightman, Campbell R. Harvey,
Vitali Nguyen & Ardi Shakernia, "Fundamental Growth", Financial
Analysts Journal 82(2), 2026. DOI 10.1080/0015198X.2026.2627219.
Sandbox file: `research/sandbox/sandbox_strategy_fundgrowth.py`
Literature: `docs/literature/arnott_brightman_harvey_nguyen_shakernia_fundamental_growth_2026.pdf`

## 1. Universe and data

- Paper universe: top 98% of US equities by market cap.
- ADAPTED universe (D1): PIT S&P 500 members
  (`data/membership/sp500.csv`, membership panel like hqm) ∩
  symbols with income-statement rows in
  `data/fundamentals_pit_annual.csv` (via `ensure_cache`) ∩ the
  `data/taa_prices.csv` panel. Eligible names number in the
  several hundreds per year (selections fill their caps in every
  sampled year 1996–2025).
- Prices: daily adjusted closes, trading days only.

## 2. Signal construction (at the March rebalance of year Y)

Uses fiscal years FY = Y−1 ("current") and FY−5 = Y−6 ("lagged") —
the paper's March-on-prior-December availability design (D3: the
fundamentals file has no filing date; FY is used at March of
FY+1, a ≥ ~3-month lag for December fiscal years).

Per-share metrics (shares = `weightedAverageShsOut`):
`rev_ps`, `gp_ps`, `rd_ps` = metric / shares.

Per metric m ∈ {R&D, Sales, Gross Profit}, growth rate:
`g_m = (X_ps,FY − X_ps,FY−5) / rev_ps,FY−5` (D2: per-share-space
reading of the paper's "scaled by lagged sales").
Missing R&D → `g_rd = 0` BEFORE standardization (paper rule).
Firms need finite Sales and GP growth to be eligible.

Composite = mean of the cross-sectional Z-scores of
(g_rd, g_sales, g_gp) over the eligible universe.

## 3. Portfolio formation

- Selection: top N by composite (N = 200 / 100 for the two
  adapted modes; all eligible for the cap-weighted control).
- Weights (paper): per metric, `w_m,i = max(Δ5 X_ps,i · shares_i,
  0) / Σ_j max(Δ5 X_ps,j · shares_j, 0)` over the selected set;
  stock weight = mean of its three metric weights, renormalized
  to sum to 1.
- Control: market-cap weights (shares_FY × price at rebalance)
  over the full eligible universe.
- Weights set at the last trading day of March, held to the next
  March (full reset each rebalance — non-reselected names exit),
  masked to index membership between rebalances, `shift(1)`
  before earning returns. Gross of costs (paper turnover 17%).

## 4. Mode configs

| Mode | Selection | Weighting | Paper analog |
|---|---|---|---|
| fg1000_adapt | top 200 | growth magnitude | FG1000 |
| fg500_adapt | top 100 | growth magnitude | FG500 |
| fg_capwt_ctrl | all eligible | market cap | CW1000 |

## 5. Validation (2026-10-23)

Ours (Mar 1996 → Oct 2026, gross): fg1000_adapt 14.20% / 0.80 /
−52.14%; fg500_adapt 15.03% / 0.80 / −54.73%; control 12.68% /
0.71 / −53.09%. Paper (1969–2024): FG1000 12.4% / 0.47 / −48.5%,
CW1000 10.6% / 0.39. FG-minus-control gaps replicate (+1.52pp /
+0.09 Sharpe vs paper +1.8pp / +0.08); levels not comparable
(universe/sample). Verdict: PARTIAL (structural). Full detail in
the strategy file docstring.
