# Pure momentum — Renò, Tédongap & Zhang (2026)

- **Paper:** Roberto Renò, Roméo Tédongap, Xinyi Zhang, "Pure momentum",
  Amundi Investment Institute Working Paper #188 (ESSEC-Amundi Chair on
  Asset & Risk Management). Draft dated November 14, 2025; released as
  Working Paper #188, March 2026.
- **Free full-text PDF URL:**
  https://research-center.amundi.com/files/nuxeo/dl/d7bc1c57-7420-4526-8dd4-af51d5ff5fb3?inline=
- **Captured:** 2026-10-19 (20 pages, PDF 1.7). Saved here as `paper-page.pdf`.
- **Method lineage:** drift-significance test of Renò & Shi (2025);
  jump truncation à la Mancini (2009); wild bootstrap (Davidson &
  Flachaire 2008).

## Headline claims (our implementation targets)

1. Formation: [t−12, t−1] = **11 months of daily returns (~230 obs),
   skipping the most recent month** (Sec. 6: "[t−12, t−1] skipping the
   last month"; Fig. 16 caption: "[t−12, t−1] formation period
   (11 months)").
2. Jump truncation: drop daily log returns with |r| ≥ 3·MAD/Φ⁻¹(3/4),
   MAD = median(|r − median(r)|) (Mancini 2009; Sec. 2, fn. 2).
3. Wild bootstrap B = 1000 with ±1 Bernoulli sign flips on truncated
   returns; one-sided p-value p* = (1/B)·Σ 1{R̃* ≤ R̃}. Small p* =
   significant negative drift; large p* = significant positive drift
   (one-sided p for positive drift = 1 − p*).
4. Double sort (§4.1): 5 quintiles by cumulative formation return ×
   5 sub-quintiles by p-value → 25 portfolios, equal-weighted,
   monthly rebalance, 1-month holding.
   LONG High-Winners (top return quintile × highest p* sub-quintile),
   SHORT Low-Losers (bottom return quintile × lowest p* sub-quintile).
5. Published (CRSP NYSE/Amex/Nasdaq common stocks, Jul 1963–Dec 2022,
   23,086 stocks, avg 3,835/month), annualized excess over T-bills:
   - HW−LL (pure momentum long-short): **19.20%**, vol 30.29%, Sharpe **0.63**
   - W−L(25) (traditional, same # stocks): 15.48%, vol 35.04%, Sharpe 0.44
   - W−L(5) (classic 5-quintile): 9.21%, vol 21.41%, Sharpe 0.43
   - Return/vol/Sharpe differences HW−LL vs both traditionals are
     significant (t-test p = 0.04 vs W−L(25), 0.00 vs W−L(5)).
6. Lower tail risk (skewness/kurtosis), lower transaction costs than
   traditional momentum; net of costs only the winner leg survives
   (net Sharpe of pure winners at α=1%: 0.55 vs 0.01 traditional).
7. Signal-based variant (§4.2): pure winners = p* ≥ 1−α, pure losers =
   p* ≤ α, α ∈ {1%..10%}; ≥10 stocks per leg else risk-free.
8. Robustness: winners do NOT need the last-month skip (Fig. 16,
   11-month ≈ 12-month for winners); effect stronger in small caps
   (large-cap HW−LL Sharpe 0.36 vs 0.46 W−L(25), n.s.).

## Sandbox implementation

`research/sandbox/sandbox_strategy_puremomentum.py` — labeled
reconstruction of the §4.1 double-sort on the repo's S&P 500 PIT
universe (price-only, 2015→present). Modes: `puremom_ls` (faithful
long-short), `puremom_longonly` (long High-Winners). Validation
compares the pure-vs-classic **spread** on the same universe, not the
absolute CRSP levels.
