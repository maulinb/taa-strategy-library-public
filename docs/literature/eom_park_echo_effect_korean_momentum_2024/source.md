# Echo effect in cross-sectional momentum: Evidence from the Korean stock markets — Eom & Park (2024)

- **Paper:** Cheoljun Eom (School of Business, Pusan National University, Busan) &
  Jong Won Park (College of Business Administration, University of Seoul),
  "Echo effect in cross-sectional momentum: Evidence from the Korean stock markets",
  revised version March 2024, 41 pages, preprint (not peer reviewed).
- **File:** `paper-page.pdf` in this folder — byte-identical to the upload
  `~/workspace/user/files/ssrn_id4775531_code659162.pdf`
  (sha256 `fcf0662a3afab278dc51c070789a165ff2cc74299935572cfc8a2c06a6aab292`,
  verified on copy; pdfinfo: 41 pages, A4, created Mar 27, 2024).
- **SSRN ID DISCREPANCY — READ BEFORE CITING:** the upload filename says
  SSRN 4775531, but the paper's own footer on every page says
  "Electronic copy available at: https://ssrn.com/abstract=4559807".
  The string 4775531 appears nowhere in the PDF text. This folder files the
  paper under its own footer ID, 4559807:
  https://ssrn.com/abstract=4559807 — do NOT cite 4775531 for this paper
  without independent verification. The later published version
  ("The Echo Effect of Momentum and Investor Trading Behavior",
  International Review of Finance, doi:10.1111/irfi.70072) carries a
  different title and is a different document from the preprint filed here.

## Sample / universe

- All stocks traded on KOSPI and KOSDAQ, including delisted stocks,
  Jul 2000–Jun 2022 (264 months; first sub-period Jul 1999).
- Daily returns adjusted for splits/cash dividends, FnGuide.com; monthly
  returns by buy-and-hold over actual trading days.
- Screens: financials excluded; December fiscal year-end only; complete
  past+future data; >50% non-zero daily return/volume data; non-negative
  book-to-market and market cap; top 5% daily-volatility and bottom 5%
  market-cap 20-quantile portfolios excluded.
- Average 1,286 stocks per sub-period (range 602–1,760). Non-overlapping
  1-month holdings; 264 sub-periods.

## Construction (full text, not abstract-only)

Four cross-sectional momentum measures, decile sorts, H-L zero-cost
portfolios (long winner decile / short loser decile), equal- and
value-weighted, 1-month holding, Newey-West t-statistics, excess returns
vs 364-day monetary-stabilization rate, plus CAPM/FF3/FF5 alphas:

1. **CMOM** (Jegadeesh–Titman 1993): compounded return over R(-12,-2),
   skipping the most recent month (short-term reversal).
2. **WMOM** (George–Hwang 2004): most-recent price / highest price in
   the past 52 weeks.
3. **IMOM** (Gutierrez–Prinsky 2007): compounded FF3-residual returns
   over the past 12 months, residuals from daily returns, no volatility
   standardisation (CAPM/FF5 qualitatively unchanged, unreported).
4. **RMOM** (Chen et al. 2021): average of daily-return ranks within
   each month, averaged over 12 months (standardised ranks).

Echo test: ALL 78 contiguous past-month combinations within the past 12
months including R(-1) (12+11+…+1; Goyal–Wahal 2015 used 55, excluding
R(-1)). Notation R(-s,-e): starting lag s, ending lag e, lags back from
the holding month. Hypotheses: (H1) distant-start beats near-start
(the echo); (H2) R(-2) drags like R(-1); (H3) R(-12) seasonality drives it.
Experimental windows (authors: "rather an arbitrary choice based on a
visual criterion" from Table 2/Fig. 2): CMOM R(-12,-5), WMOM R(-7,-2),
IMOM R(-6,-1), RMOM R(-12,-9).

## Headline findings (Korea)

Traditional R(-12,-2) H-L monthly mean excess return, Table 1
(EW / VW, t in parentheses):
CMOM 0.90% (2.30) / 1.72% (3.05); WMOM 1.10% (2.70) / 1.10% (2.31);
IMOM 1.78% (4.11) / 1.73% (3.01); RMOM 1.46% (3.42) / 1.72% (3.13).
Experimental windows, Table 3:
CMOM R(-12,-5) 1.22% (3.69) / 1.74% (3.33);
WMOM R(-7,-2) 1.57% (4.04) / 1.33% (2.85);
IMOM R(-6,-1) 2.08% (4.71) / 1.77% (2.88);
RMOM R(-12,-9) 1.49% (4.11) / 1.64% (3.23).
Every experimental window beats its traditional window on magnitude and
significance, and Sharpe ratios improve (clearest for CMOM equal-weighted).

78-combination verdict (Fig. 4 H-L, Fig. 5 factor premium — same story):
- H1 echo CONFIRMED for CMOM (significant H-L only for starting lags
  12/11/10) and weakly for RMOM (starts 12/11/10/9).
- H1 REJECTED for WMOM (significance clusters on near-start months)
  and IMOM (significant for almost all 78 combinations).
- H2 (R(-2) reversal) rejected for every measure — combinations
  including R(-2) are not inferior.
- H3 (R(-12) seasonality) rejected — non-R(-12) starts also significant.
- Paper's conclusion: the echo "cannot be a stylized fact" across
  measures; it is a stylized fact only for CMOM (weakly RMOM).
- Sub-periods: NO echo in 1990.07–2000.06 (1997 FX-crisis window);
  echo survives excluding COVID (2000.07–2019.12).
- Costs: NO explicit transaction-cost model is estimated. Only cost
  discussion is Novy-Marx–Velikov (2016) via winner characteristics
  (IMOM winners: larger SIZE, lower turnover, lower IVOL → lower costs
  than CMOM winners). All figures are gross.

## What was implemented

LABELED US-PIT ADAPTATION (not a Korean replication):
`research/sandbox/sandbox_strategy_echomom_uspit.py`, 10 modes
(`echomom_cmom_trad/exp/distant/near`, `echomom_wmom_trad/exp`,
`echomom_imom_trad/exp`, `echomom_rmom_trad/exp`), plus the full
78-combination diagnostic per measure in `__main__`.
Universe: point-in-time S&P 500 membership, price-only daily closes
(`data/sp500_ohlcv.parquet`), FF3 from `data/french_ff5_daily.parquet`.

## Deviations (all labeled in the strategy file)

- No Korean single-stock panel exists in the repo (data/ caches,
  research/sandbox/data/, and KOSPI/KOSDAQ/KRX/005930 greps all empty;
  only Korea exposure is the EWY country ETF, unusable for a stock
  sort). A Korean portfolio from US data presented as the paper's
  result would be fabrication — hence adaptation, not replication.
- Price-only (no dividends) vs dividend-adjusted FnGuide returns.
- Equal-weight within decile only (no market-cap series for VW).
- RMOM uses monthly-return ranks (paper: daily-return ranks).
- WMOM generalised to a windowed high ratio (paper: 52-week-high ratio).
- IMOM betas by OLS on trailing 252 trading days vs FF3 ending at
  formation (paper: residuals from daily returns over 12 months,
  beta window unstated).
- No financial/fiscal/volatility/micro-cap screens (no fundamentals
  series attached to the panel).
- Gross of costs, as the paper is; monthly-rebalanced deciles, so
  turnover is high by construction.
- Lag convention made explicit: lag k = k-th month back from the
  holding month; R(-12,-2) = lags 2..12.

## Validation

US-PIT results are in the strategy file's WHERE TO FIND RESULTS section
and in `data/echo_uspit_validation.csv` (312 rows). They are NOT comparable
in level to the Korean 2000–2022 figures (different universe, period, and
large-cap attenuation); the valid comparison is the DIRECTION of the
echo pattern per measure (distant-start vs near-start). Headline:
honest NEGATIVE on the US panel — no mode significant (|t| < 0.8 over
128 months, Feb 2016–Sep 2026); 78-combo diagnostic gaps (distant minus
near, pp/month): CMOM −0.02, WMOM +0.17 (distant-less-negative, not
positive), IMOM −0.31 (near better — the paper's direction, from a
negative base), RMOM +0.07; significant combos per measure: 0, 0, 2, 1
of 78. The Korean echo does not reproduce on US large caps in
2016–2026. This is a universe/period negative, NOT a refutation of the
Korean result. See the strategy file for the full table and verdict.
