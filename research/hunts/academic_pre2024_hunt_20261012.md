# Pre-2024 Academic TAA Hunt — Oct 12, 2026

Lane: older academic papers (pre-2024) with implementable TAA rules missed by
the library. Prior sweep covered 2024-2026 thoroughly
(research/new_algo_hunt/academic_2024_2026_log.md; research/academic_hunt_20261012.md).
Daily-frequency academic strategies explicitly in scope.

Starting point: 332 strategy files, ~177 papers mapped
(research/new_algo_hunt/covered_algorithms.txt).

## Method

1. Read covered_algorithms.txt + `ls strategy_*.py` + grepped
   data/paper_algorithm_map.csv for candidate author names.
2. Web-searched for open full-text versions (arXiv, Fed working papers,
   university repositories). Paywalled with no open version -> logged, skipped.
3. Implemented only papers with (a) fully specified rules in the open text,
   (b) published numbers to validate against.

## BUILT (3 files, 9 modes)

### 1. strategy_nrtz.py — Neely, Rapach, Tu & Zhou (2010/2014)
- *Out-of-Sample Equity Premium Prediction: Fundamental vs. Technical
  Analysis* (FRB St. Louis WP 2010-008A, open text) / published as
  *Forecasting the Equity Risk Premium: The Role of Technical Indicators*,
  Management Science 60(7), 2014.
- 12 binary monthly technical signals (MA(1,3/6/9/12), MOM(3/6/9/12),
  VOL(1,3/6/9/12) on on-balance volume) -> recursive OLS 1m-ahead
  excess-return forecasts with Campbell-Thompson restrictions ->
  POOL-TECH simple average -> gamma=5 mean-variance weight in [0,150%].
- Modes: pooltech_mv (paper spec), pooltech_longonly ([0,100%]),
  ma112_mv (best single rule), pooltech_2014menu (published indicator
  menu, labeled).
- Validation (OOS 2004-01 -> 2026-09, SPY/SPY-volume/BIL-from-2007/FF-RF):
  - POOL-TECH R2_OS +0.78% (paper 2010 WP: positive full-period, n.s.;
    2.02% in recessions). MA(1,12) R2_OS +1.11%.
  - CER gain (gamma=5, x1200): pooltech_mv +0.04%, ma112_mv +0.91%
    (paper: MA(1,12) 3.07% on 1960-2008 -- same sign, smaller; the
    paper's gains concentrate in recessions and our window has two).
  - Mechanism check (the paper's core claim): avg equity weight 0.52
    full-period but 0.07 during GFC, 0.18 during COVID, 0.78 in
    2012-2019 -- technical forecasts collapse in breakdowns exactly
    as the paper describes.
  - GFC-slice R2_OS slightly negative (-0.4%, 19 months) -- the
    recession-concentration does not reproduce on this short window;
    reported honestly.
- Status: **verified replication** (2010 spec).

### 2. strategy_lemperiere.py — Lempérière, Deremble, Seager, Potters &
    Bouchaud (2014)
- *Two Centuries of Trend Following*, J. Investment Strategies 3(3)
  (open: arXiv:1404.3274).
- Paper Eq.(1)-(2): s_n = (p - EMA_n)/sigma_n (EMA excludes latest
  price, decay n months); position +/-sigma_n^{-1} x sign(s_n).
  Returns-based translation: w_i = sign(s_i)/vol_i / sum(1/vol_j).
- Universe: 7 ETFs (SPY/EFA/TLT/IEF/GLD/DBC/UUP) vs paper's 27 futures.
- Modes: lemp5_ls (paper n=5), lemp5_longonly, lemp10_ls.
- Validation (2008-06 -> 2026-10):
  - lemp5_ls: 2.93% / 0.44 / -13.46%, t-stat ~1.9. Paper: Sharpe 0.8,
    t-stat 5.9 (debiased 5.0), futures 1960-2011. Positive, lower
    magnitude -- expected: ETF window covers the post-2009 trend
    winter the paper itself flags; 7 vs 27 instruments.
  - lemp5_longonly: 7.00% / 0.96 / -12.90% (equity-beta-driven variant).
  - lemp10_ls: 3.03% / 0.49 (paper n=10: SR 0.76).
- Status: **labeled reconstruction** (futures -> ETFs).

### 3. strategy_weekend.py — French, Kenneth R. (1980)
- *Stock Returns and the Weekend Effect*, JFE 8(1) (paywalled; rule
  fully specified in text/tables and literature summaries).
- Daily: weekend_avoid holds SPY except exits to BIL at pre-weekend
  close (>=3d gap to next trading day: Fri, or Thu before Fri holiday);
  weekend_hold is the diagnostic anomaly leg (SPY only over weekends).
- Validation: SPY 1993-2026 mean Monday return **+0.058%** vs paper's
  **-0.168%** (1953-1977) -- the anomaly has decayed/reversed, as the
  literature documents. weekend_avoid 9.84%/0.58 vs SPY 10.76%/0.55
  (2007-2026): roughly neutral. weekend_hold 2.25%/0.23.
- Status: **rule replication; documented post-publication decay**
  (same honesty standard as strategy_turnmonth.py).

## REJECTS (with reasons)

1. Bollerslev, Tauchen & Zhou (2009) VRP timing -- ALREADY COVERED
   (strategy_vrp.py).
2. Barroso & Santa-Clara (2015) vol-managed momentum -- ALREADY COVERED
   (strategy_riskmanagedmom.py).
3. Hurst, Ooi & Pedersen (2017) TSMOM factor -- ALREADY COVERED
   (strategy_tsmom_factor.py).
4. Jegadeesh (1990) / Lehmann (1990) short-term reversal -- ALREADY
   COVERED (strategy_streversal.py).
5. Sahm (2019) rule timing -- substantially covered via
   strategy_gonzalez.py (Michaillat-Saez composite) and
   strategy_consensus_canary.py; a pure-Sahm variant adds nothing.
6. Lou, Polk & Skouras (2019) overnight/intraday tug-of-war --
   ALREADY COVERED (strategy_overnight.py, incl. the fade leg that was
   omitted after the 2026-10-09 evidence screen).
7. Haghani et al. overnight drift -- ALREADY COVERED
   (strategy_nightmom.py, strategy_overnight.py haghani_overnight).
8. Blitz & Van Vliet (2008) GTAA -- committed today by sibling lane
   (strategy_blitzvv.py).
9. Gao, Han, Li & Zhou (2018) intraday momentum -- needs intraday
   (half-hour) bars; library has only daily OHLC. Skipped on data.
10. Heston, Korajczyk & Sadka (2010) intraday patterns -- same, needs
    intraday data. Skipped on data.
11. Fleming, Kirby & Ostdiek (2003) volatility timing -- strong paper,
    implementable (w = (mu/gamma)/sigma2); NOT built this pass to keep
    the batch to validated builds. Top of the next-hunt list.
12. Ferreira & Santa-Clara (2011) sum-of-the-parts -- needs Shiller
    (P/D/E/CAPE) monthly panel; implementable but needs a new data
    pull. Next-hunt candidate.
13. Driesprong, Jacobsen & Maat (2008) oil->stocks -- implementable
    with WTI/USO; next-hunt candidate.
14. Danielsson, Valenzuela & Zer (2016) low-vol->crisis -- contrarian
    de-risk rule; next-hunt candidate.
15. Rapach, Strauss & Zhou (2010) combination forecasts -- needs
    Goyal-Welch macro panel (public xlsx); next-hunt candidate.
16. Kirby & Ostdiek (2012) "It's All in the Timing" -- reward-to-risk
    timing; next-hunt candidate.
17. Garg et al. (2021) Breaking Bad Trends -- overlaps vol-managed
    trend already covered; marginal value low.
18. Baltas & Kosowski volatility-targeted TSMOM -- overlaps
    riskmanagedmom/tsmom_factor; marginal value low.
19. Iwanaga & Sakemoto (2025), Butt et al. (2024) -- paywalled, no open
    version (logged in research/academic_hunt_20261012.md by the
    earlier hunt today).

## Execution notes

- Convention A (library standard as of 2026-10-12): B_d[t] = target
  weights decided at close t (last tradable day of month for monthly);
  the runner applies the single execution shift. (Task said
  "next-day-open"; library-wide Convention A was standardized today
  across all 332 files -- deviating would double-shift under the
  runner. Noted here instead.)
- Data: used /tmp/taa_prices_frozen.csv (frozen copy; full-library
  re-run may rewrite data/taa_prices.csv concurrently) +
  data/spy_ohlc_daily.parquet (volume) + data/french_rf_daily.parquet
  (T-bill rate). No changes to shared data files.
- 7-section docstrings on all three files; MODE_REGISTRY +
  from_registry; real tickers; PIT; no lookahead (signals use data
  through signal date only; Lempérière EMA/sigma shifted to exclude
  latest price per the paper).
- paper_algorithm_map.csv: 9 rows appended surgically (no round-trip).
- covered_algorithms.txt / covered_strategy_files.txt updated.

## Validation summary

| Strategy | Mode | Ours | Paper | Status |
|---|---|---|---|---|
| NRTZ | pooltech_mv | R2_OS +0.78%, CER +0.04% | R2_OS >0, CER + (MA112 3.07%) | verified |
| NRTZ | ma112_mv | R2_OS +1.11%, CER +0.91% | MA(1,12) CER 3.07% | verified |
| Lempérière | lemp5_ls | 2.93%/0.44/-13.46% | SR 0.8, t 5.9 | labeled recon. |
| Lempérière | lemp5_longonly | 7.00%/0.96/-12.90% | n/a (our variant) | labeled recon. |
| Weekend | weekend_avoid | 9.84%/0.58/-42.98% vs SPY 10.76%/0.55 | Mon -0.168% | decay documented |
| Weekend | weekend_hold | 2.25%/0.23/-33.92% | (anomaly leg) | decay documented |
