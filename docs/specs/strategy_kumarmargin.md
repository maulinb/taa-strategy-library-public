# Deuskar–Kumar–Poland Margin Credit — strategy spec

File: `strategy_kumarmargin.py` (library root). Promoted 2026-11-23 from the validated sandbox build on Maulin's order (branch promote/kumarmargin); verdict unchanged.
Verdict: **PARTIAL — HOLD**. The paper's headline statistics replicate
to within rounding on the paper's own window (in-sample R², OOS R² at
H=1, both strategy tables, every Table 5 split); the residual gaps are
the H>1 estimator difference and the NYSE data vintage, both
documented in the file's docstring and the build report
(`kumarmargin_build_2026-11-23.md`). No parameter was tuned: every
number below is the paper's.

Source: Prachi Deuskar, Nitin Kumar, and Jeramia Allan Poland,
"Margin Credit and Stock Return Predictability", working paper,
September 1, 2016 (Indian School of Business). Open-access PDF at NYU
Stern (`DKP_Margin_Credit_20160901.pdf`); local copy
`docs/literature/deuskar_kumar_poland_margin_credit_2016.pdf`. (The
build brief named the third author "R. Matthew Poland"; the paper
itself says Jeramia Allan Poland — the paper wins.)

## The predictors (paper Sections 3–4)

Two predictors, same construction, differing only in the margin series:

- **MC (margin credit)** = free credit balances in customers'
  securities margin accounts. Identified empirically: the NYSE Facts
  & Figures column "Credit balances in margin accounts" reproduces
  the paper's Table 1 MC minimum ($1,670M) and maximum ($385,850M)
  exactly. It is NOT the cash-accounts column and NOT the two combined.
- **MD (margin debt)** = debit balances in customers' securities
  margin accounts (NYSE member-firm data in the paper; Table 1 maximum
  $465,720M matches the NYSE series exactly).

Construction, per predictor:

1. Ratio = margin series / nominal GDP × 100 (percent). GDP is
   quarterly SAAR ($B), so the monthly ratio uses level / (GDP_SAAR ×
   1000) × 100. GDP source: Philadelphia Fed Real-Time Data Set,
   NOUTPUT vintages — the paper's own source.
2. Detrend: OLS of the ratio on a linear time trend (the
   Rapach–Ringgenberg–Zhou method); the residual, standardized to
   mean 0 / sd 1 over the detrending span, is the predictor.
3. **Reporting lag (the crux)**: margin statistics are published with
   a two-month delay. The predictor read at the end of month t uses
   margin data dated **t−2** ("we use the June 1995 numbers for
   August 1995"). Predictor at t forecasts the return of month t+1.
   Sample anchor (paper fn. 9): x(Dec 1983) ← margin(Oct 1983); the
   first forecast return is Jan 1984. The first ratio month is
   Oct 1983; detrending history starts there (373 ratio months for
   the full sample).

Returns predicted: the log excess return of the S&P 500 (total
return incl. dividends) over the 1-month T-bill rate. Sample:
Jan 1984–Dec 2014 (372 return months). Margin statistics exist from
Jan 1959, but the June 1983 Reg T revision makes pre-1984 margin
credit incomparable (paper fn. 8), so nothing before Oct 1983 enters
any ratio.

## In-sample evaluation (Table 3)

Predictive regression of the average monthly log excess return over
months m+3 … m+2+H on the predictor at margin month m, H = 1/3/6/12,
with in-sample GDP = the NOUTPUT15Q4 vintage (Q4 2015 announcement)
and the full-sample detrend. The paper estimates H>1 with the
Britten-Jones–Neuberger–Nolte transformed regression and reports
wild-bootstrap p-values; this build uses the direct overlapping OLS
and plain t-statistics, and grades β and R² only (known discrepancy:
H=12 R² ~1.1–1.3pp off; all other β/R² within ~1.3pp, most within
0.2pp).

## Out-of-sample design (Tables 4–5) — the "vintage-x" recursion

Training Jan 1984–Dec 1993; first forecast for Jan 1994; expanding
window; benchmark = expanding historical mean; R²_OS per
Campbell–Thompson. The predictor at each origin t is computed the
paper's real-time way, which this build verified is load-bearing:

- Rebuild the ENTIRE ratio history from the GDP vintage available at
  t (the RTDSM vintage of t's quarter), with GDP beyond that vintage's
  last announced quarter carried at the latest announced value.
- Re-fit the trend on that history (ratio months Oct 1983 … t−2).
- Fit the predictive regression on THAT vintage's predictor history:
  pairs (predictor at prediction month s → return s+1) for s < t,
  where the predictor at s is read off the same vintage's detrended
  history at margin month s−2.
- Forecast = α̂ + β̂ · (endpoint predictor at margin month t−2).

A point-in-time alternative (each past predictor value frozen at its
own origin's vintage) scores R²_OS ≈ 2.4% instead of the paper's
7.447% (ours 6.77% on the paper-exact 252 months) — it is not the
paper's design and is not used. OOS at H>1 uses the direct H-horizon
version of the same recursion (known discrepancy: runs above the
paper; see the docstring ledger).

Recession/expansion splits use NBER peak/trough months: a return
month m is a contraction month iff peak < m ≤ trough for (Mar 2001,
Nov 2001) or (Dec 2007, Jun 2009) within the evaluation window.

## The allocation rules (paper Section 5)

Forecasts are the one-month-ahead OOS forecasts of the log excess
return. No transaction costs (the paper reports none).

- **Long-only** (Table 8): w = 1 if the forecast > 0, else 0.
- **Mean-variance** (Table 7): w = forecast / (γ · σ̂²), γ = 3, σ̂² =
  variance of the trailing 120 monthly simple excess returns, clipped
  to [−0.5, 1.5].

Statistics are computed on simple returns: annualized excess return
and SD of the portfolio's simple excess return, Sharpe = their ratio,
and certainty-equivalent utility at γ = 3 on total returns. CER gains:
mean-variance vs the historical-mean mean-variance strategy;
long-only vs buy-and-hold (the paper's Table 8 benchmark, whose
long-only row is buy-and-hold itself).

## Modes (each its own row; never collapsed)

| Mode | Predictor | Rule | Span | Positions |
|---|---|---|---|---|
| `dkp_mc_longonly` | MC (NYSE) | long-only | paper | Jan 1994 – Dec 2014 |
| `dkp_mc_meanvar` | MC (NYSE) | mean-variance | paper | Jan 1994 – Dec 2014 |
| `dkp_md_longonly` | MD (NYSE) | long-only | paper | Jan 1994 – Dec 2014 |
| `dkp_md_meanvar` | MD (NYSE) | mean-variance | paper | Jan 1994 – Dec 2014 |
| `dkp_mc_longonly_ext` | MC (spliced) | long-only | EXTENSION | Jan 1994 – Nov 2026 |
| `dkp_mc_meanvar_ext` | MC (spliced) | mean-variance | EXTENSION | Jan 1994 – Nov 2026 |

Paper-span modes are THE grading target. Extension modes are labeled
EXTENSION everywhere: same rules, margin series spliced NYSE→FINRA at
Dec 2017 (below), origins through Oct 2026. Extension finding (not a
paper claim): MC R²_OS 2015–2026 = −7.18%; the paper-window relation
does not survive on 2015–2026 data.

### Runner representation (Algo)

`KumarMargin.run_daily_direct` maps the monthly paper rule onto the
daily panel: the weight decided at a month-end origin is the position
for every session of the following month. Panel contract:
SELF_LOADING — the strategy ignores the runner's panel and loads its
own five caches (the runner's panel has no DTB3 column and none of
the monthly margin/GDP-vintage inputs the predictors are built from). Held leg SPY (total return,
Yahoo auto-adjusted); cash leg a synthetic T-bill price accrued from
the panel's DTB3 column (weights {SPY: w, DTB3: 1−w}, valid for
w ∈ [−0.5, 1.5]). `B` is dated on the decision close and is NOT
shifted inside the file — the runner's one lag is the only execution
lag, a one-session representation lag against the monthly replication
in `main()`, which is the grading artifact. Weights are NaN outside
the mode's position span; nothing is zero-filled through warmup.

## Data

All caches under `data/` (gitignored), all five this strategy's
own, built by its `fetch_data()` and registered in
`data/ensure_cache.py` via `data/build_kumarmargin_caches.py` (fail
loud naming the manual step if a source is unreachable). The sandbox
build read the price/FRED/Shiller legs from the sibling timing /
sibling timing sandbox caches; the promotion made them
kumarmargin_* caches with identical content.

- `data/kumarmargin_margin.csv` — monthly ($M), Jan 1959–Oct 2026:
  raw NYSE columns (`nyse_debit`, `nyse_credit`, `nyse_credit_cash`
  where published), raw FINRA columns (`finra_debit`, `finra_credit`),
  and NYSE-basis spliced continuations (`debit_spliced`,
  `credit_spliced`). NYSE source: Facts & Figures "Securities market
  credit" tables, Wayback capture 20180816232725 (the same capture
  the sibling timing build used), parsed multi-column by header text
  (the table gained a cash-accounts column in 2003; the 2004–05
  header misspells it "acounts"). FINRA source: FINRA margin
  statistics workbook, sheet "Customer Margin Balances"; the
  margin-accounts credit column exists only from Feb 2010.
  Splice: NYSE months verbatim through Nov 2017; FINRA months after
  that scaled down by the mean FINRA/NYSE ratio over the last 36
  overlap months (Dec 2014–Nov 2017): debit factor 1.0845, credit
  factor 1.2206. Within-segment percentage moves are always the
  published moves of their source segment.
- `data/kumarmargin_gdp_vintages.csv` — NOUTPUT quarterly vintages,
  wide (quarters × 245 vintage columns, $B SAAR), from the
  Philadelphia Fed RTDSM workbook. The served workbook's
  docProps/core.xml carries a malformed datetime that the system
  openpyxl rejects; `fetch_data()` replaces the core properties with
  a minimal valid document in memory (data sheets untouched).
- Returns leg: month-end ^GSPC (`data/kumarmargin_prices.csv`) plus
  Shiller dividends scaled to the index level,
  div_cash = (D/12)·(^GSPC/P) with D, P from
  `data/kumarmargin_shiller.csv`, through Jun 2023 (the Shiller
  cache's end); SPY total return spliced in from Jul 2023. Do NOT use
  Shiller P for price returns (it is a monthly average; it inflates
  in-sample R² to ~9.8%). Risk-free: DTB3 monthly mean / 12
  (`data/kumarmargin_fred.csv`) — the paper's 1-month bill proxied by
  the 3-month bill rate, as in Goyal–Welch.

### Substitutions and vintage notes (known discrepancies)

- The paper's MD is NYSE member-firm data; the FINRA-based spliced
  margin-debt series used by the sibling timing sandbox build is NOT
  used — this strategy parses the NYSE table itself. The
  paper-window grading uses the pure NYSE series.
- The surviving NYSE capture (Aug 2018) carries small revisions vs
  the authors' 2015 download: level means run ~1–1.5% high (MD mean
  $155,414M vs $153,079M); both maxima and the MC minimum match to
  the dollar. The paper's text puts the MC/GDP peak in Oct 2008; the
  surviving table's ratio peaks Aug 2008 (2.60%).
- The HIST MEAN mean-variance benchmark row does not replicate
  (ours 4.46% / SD 12.14 / Sharpe 0.367 vs paper 8.109 / 18.465 /
  0.439); cause unidentified. CER gains against our own benchmark
  still land on the paper's (MC MV 9.50% vs 9.546%).
- The long-only contraction-split Sharpe (ours 0.511 vs paper 0.180)
  turns on two near-zero origin forecasts (Dec 2008 −0.0013,
  Jan 2009 +0.0005) — a data-vintage sensitivity of the binary rule,
  not a rule difference.

## Validation

- `main()` prints the full replication (Tables 1/3/4/5/7/8 ours vs
  published, the extension summary, and per-mode runner stats).
  Runtime ~90 s.
- `tests/test_kumarmargin.py`: registry, parser (multi-column NYSE
  incl. the misspelled header; FINRA), splice, detrend, vintage/lag
  discipline (Aug 1995 origin → Jun 1995 margin month), paper-window
  long-only weights (252 months, binary), mean-variance clipping,
  daily-panel smoke. Prints ALL TESTS PASSED.
- `ruff check` + `ruff format --check` clean on both files.
