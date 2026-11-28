# Algorithm Strat: Good Carry — Bekaert & Panayotov (2020) (goodcarry)

Source: Bekaert & Panayotov (2020), Journal of Financial and Quantitative Analysis 55(4), 1363–1404, DOI 10.1017/S0022109019000261; NBER w25420.
Literature: `docs/literature/bekaert_panayotov_goodcarry_2020/` (NBER w25420 PDF + source.md).
Build: `research/sandbox/sandbox_strategy_goodcarry.py`.
Status: sandbox only. LABELED RECONSTRUCTION (3M-rate forward proxy; Apr 2002–Mar 2026), verdict MIXED — enhanced replicates in direction; fixed-subset claim reverses.

## Data

- `data/fx_g10_spot_daily.csv` (daily spot, USD per foreign, 1971–2026) → month-end spot.
- `data/fx_g10_rates3m.csv` (monthly 3M interbank rates, FRED; dated 1st of month, shifted to month-end for formation alignment; ffilled ≤2 months).
- No cache registration — the files are already in data/.

## Signals (formation at month-end t, held through month t+1)

- Forward-differential proxy fd_i = (r_i − r_US)/12 (monthly fraction of the 3M annual rate; the paper uses 1M forward premia FD = F/S − 1 — labeled deviation).
- Currency excess return (paper eq. 1): R_i = (X_{t+1}/X_t)(1+r_i/12)/(1+r_US/12) − 1 for a long foreign currency; a short position earns 1 − the same factor. USD: X=1, r_i=r_US, R=0.

## Modes (one row per mode; modes are never collapsed)

| Mode | Subset | Note |
|---|---|---|
| `sc_all10` | All 10 G-10 | Standard carry (paper benchmark) |
| `g1_good7` | Excl. AUD/NOK/JPY (7 ccy) | Paper's G1 |
| `g2_cad_nzd` | GBP/SEK/USD + CAD/NZD | Paper's G2 |
| `g3_cad_chf` | GBP/SEK/USD + CAD/CHF | Paper's G3 |
| `g4_nzd_chf` | GBP/SEK/USD + NZD/CHF | Paper's G4 |
| `g5_good3` | GBP/SEK/USD only | Paper's G5 |
| `b1_bad3` | AUD/NOK/JPY only | Complement of G1 (prototypical carry) |
| `enhanced` | Dynamic | Sequential Sharpe-based exclusion (§III.A) |

## Portfolio construction

- Rank the included currencies by fd; long top half / short bottom half, equal weights, total |investment| = 1 (each leg sums to 1/2); odd N drops the median currency.
- Enhanced: from the first decision month (after 60 months of history — paper: 10 years), the benchmark Sharpe of the all-10 trade is computed over all history to date; each 9-currency subset's trailing Sharpe is computed and the best is adopted if it beats the benchmark; then 8-currency subsets are tried against the same benchmark, and so on until no exclusion improves it. The selected subset is traded for the next month. All 2^10 subset trade-return series are precomputed once.
- No transaction costs (paper's headline Sharpes are gross too).

## Validation (2026-10-24, Apr 2002–Mar 2026, N=288; enhanced N=228 from Apr 2007)

Paper (Dec 1984–Jun 2014): SC Sharpe 0.32 / skew −0.33; enhanced up to 0.61 with positive skew; G1–G5 Sharpe > SC; B1–B5 Sharpe 0.04–0.18.

| Mode | Ours Sharpe | Ours skew | Paper Sharpe |
|---|---|---|---|
| sc_all10 | 0.270 | −0.66 | 0.32 |
| g1_good7 | 0.155 | −0.18 | > 0.32 |
| g2_cad_nzd | 0.078 | −0.11 | > 0.32 |
| g3_cad_chf | −0.040 | −0.49 | > 0.32 |
| g4_nzd_chf | 0.183 | −0.30 | > 0.32 |
| g5_good3 | 0.047 | −0.38 | > 0.32 |
| b1_bad3 | 0.353 | −1.07 | 0.04–0.18 |
| enhanced | 0.493 | −0.20 | up to 0.61 |

Verdict MIXED: SC replicates approximately (0.27 vs 0.32) and the enhanced mode replicates in direction (0.49 vs up to 0.61; skew improves −0.66 → −0.20; MaxDD halves to −8.45%). But the fixed-subset claim REVERSES in 2002–2026: every G subset is WORSE than SC, and the prototypical B1 set has the best Sharpe of all fixed subsets (0.353 vs the paper's 0.04–0.18) — with the worst skew (−1.07), i.e. the paper's crash-risk story holds even as the Sharpe ranking flips. Plausible cause: the post-GFC low-rate compression collapsed differentials (carry returns compressed) and AUD/NOK/JPY had strong 2002–2007 and 2009–2012 runs in this window; plus the 3M-rate proxy vs 1M forwards.

## Results

| Mode | Mean | CAGR | Sharpe | Skew | MaxDD |
|---|---|---|---|---|---|
| sc_all10 | +0.06%/mo | 0.73% | 0.270 | −0.66 | −10.69% |
| g1_good7 | +0.04%/mo | 0.38% | 0.155 | −0.18 | −11.06% |
| g2_cad_nzd | +0.02%/mo | 0.21% | 0.078 | −0.11 | −14.54% |
| g3_cad_chf | −0.01%/mo | −0.18% | −0.040 | −0.49 | −21.60% |
| g4_nzd_chf | +0.05%/mo | 0.58% | 0.183 | −0.30 | −15.94% |
| g5_good3 | +0.02%/mo | 0.11% | 0.047 | −0.38 | −24.28% |
| b1_bad3 | +0.20%/mo | 2.22% | 0.353 | −1.07 | −24.20% |
| enhanced | +0.15%/mo | 1.77% | 0.493 | −0.20 | −8.45% |
