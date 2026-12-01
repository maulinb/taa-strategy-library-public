# Paper Backlog — Interesting Papers Needing Data, Validation, or Extra Rules

Papers found during research sweeps that are worth building but blocked on data,
rule specificity, or engine fit. Updated as new candidates surface.

## BUILT (moved off the blocked list)

### Brodt (2025), "Macro Regime-Based Factor Timing" (SSRN 5131498)
- **Status:** BUILT 2026-10-11 as `strategy_brodt_regime.py` (3 modes:
  `brodt_top3_ew`, `brodt_proportional`, `brodt_longshort`).
- **Data pipeline built:** `data/pull_brodt_factors.py` (French FF5/Mom/STR +
  AQR BAB/QMJ/TSMOM -> `brodt_factors.parquet`) and `data/pull_brodt_macro.py`
  (FRED CPI/ICSA -> `brodt_macro.parquet`); both registered in
  `data/ensure_cache.py`.
- **Key deviation:** paper's run.py used ISM PMI>50 for the growth leg, but
  FRED retired NAPM (404s), so we built the claims-based variant the repo
  README describes (Initial Claims 3m change x CPI YoY 3m change).
- **Validation (claims leg, 1968-2026, net 30bps):** top3_ew 7.31%/1.01/-17.5%
  (paper ISM leg: 6.9%/0.99/13.0%); proportional 6.47%/1.15/-10.5% (paper:
  5.8%/1.09/10.3%); longshort 2.77%/0.28/-40.2% honest negative (paper:
  2.3%/0.24/30.8%). Regime-factor dispersion check passed almost exactly.
- **Honest note:** paper's equal-weight factor benchmark Sharpe (1.41)
  exceeds the timing rules' — timing adds raw return, not Sharpe.

### Richman (2026), "Beyond Binary: A Ternary Regime Framework for Tactical Asset Allocation" (SSRN 6683618) — IMPLEMENTED IN SANDBOX

- **Status:** Rule verified against the full paper; implementation and author's replication code agree on our panel. Dedicated regression tests added, but execution/sign-off remains outstanding.
- **Code:** `research/sandbox/sandbox_strategy_richmanternary.py`; specification: `docs/specs/strategy_richmanternary.md`.
- **Replication caveat:** Our EMA-13 run is 10.64% CAGR / -24.18% MaxDD vs paper 11.21% / -14.15%. The author's code gives 10.77% / -24.18% on our panel. October 1987 exposure under the stated next-month rule makes the paper's -14.15% MaxDD inconsistent with the described method.
- **Decision:** Do not reimplement or tune to force the published figures. Keep in sandbox pending regression-test execution and review. If promoted, label it explicitly as a paper-rule implementation with an unresolved published-performance discrepancy.

## BLOCKED ON DATA

### Novy-Marx & Medhat (2025, NBER WP 33601), "Profitability Retrospective"
- **Finding:** (GP+R&D)/Assets dominates plain GP/Assets.
- **Status:** ATTEMPTED 2026-10-11 as `strategy_profitability.py` — R&D field
  backfilled (99.3% match), but PIT annual cache covers only 58/505 S&P 500
  members per year (11%). Cross-sectional quintile sorts on 58 stocks are
  statistically meaningless. File kept as documented data-blocker; do not
  use results (-2.94% to -4.94% CAGR are artifacts of tiny sample, not
  strategy failure).
- **Blocker:** PIT annual fundamentals coverage. Needs the quarterly PIT
  system (stock_pit.py) extended with R&D, or a full annual re-pull.

## BLOCKED ON ENGINE FIT

### Nathan-Suominen-Tasa (2026, Alpha Architect), "Intramonth Momentum Cycle"
- **Finding:** Momentum profits concentrate in a 6-trading-day "PreTOM" window ending 4 days pre-month-end. Short-side/loser phenomenon (-7.2bps/day incremental). $1 -> $18.78 in-window vs $2.37 rest-of-month (1980-2025). T+1 reform (May 2024) shifted window exactly 1 day — causal ID.
- **Blocker:** Daily cadence + short side. Doesn't fit the monthly long-only engine.

## BLOCKED ON RULE SPECIFICITY

### Yang (2026, SSRN 6823998), "Anchor-Stabilized HMM for Multifactor Portfolios"
- **Published:** Sharpe 1.33 / -3.64% MaxDD (2013-2023).
- **Blocker:** Too many unpublished degrees of freedom (state count, regime->return mapping, gamma, lambda). Would be invention, not replication.

### Fujita/Dong/Cucuringu (2026, Quant. Finance), "TAA with Macroeconomic Regime Detection"
- **Contribution:** Novel modified-k-means regime classifier on FRED-MD.
- **Blocker:** The classifier itself is the paper's ML contribution, not a fixed rule.

## BLOCKED ON DATA (IMPLIED VOL)

### Eksi & Roy (2025), VRP spread
- **Blocker:** Needs implied-vol data.

## QUEUED TO BUILD — PRIORITY 1

### Braga, Riso & Zoia (2026), "The theoretical properties of novel risk-based asset allocation strategies using portfolio volatility and kurtosis"

- **Status:** IMPLEMENTED IN RESEARCH / VALIDATION PENDING. Optimizer primitives, standard PGP (equation 20), modified risk-parity PGP (equation 21), and the monthly/weekly research-only Algo adapter are committed on public `main`. Not registered for production; no paper replication or performance claim.
- **Publication:** International Review of Financial Analysis, vol. 109 (January 2026), article 104728. DOI: 10.1016/j.irfa.2025.104728.
- **Foundational method:** Braga, Nava & Zoia (2023), "Kurtosis-based risk parity: methodology and portfolio effects", Quantitative Finance, 23(3), 453–469. DOI: 10.1080/14697688.2022.2145988.
- **Implemented methods:** Minimum fourth-moment risk; kurtosis risk parity; minimum mixed risk; mixed-risk parity; volatility-only minimum-risk and risk-parity controls; standard PGP; modified PGP; monthly 60-return/3-month and weekly 52-return/4-week walk-forward schedules. The adapter estimates from completed trailing observations and uses `AlgoResult` Convention A for next-period execution. Transaction costs default to zero; explicit fee sensitivity is supported.
- **Modified PGP source audit:** Equation 21 is now implemented. First obtain target Euler-contribution vectors from separate volatility-risk-parity and fourth-root-moment-risk-parity solutions. Then minimize the weighted Minkowski sum of normalized Euclidean distances from those two target vectors, with the paper's volatility-preference coefficient \\(\\lambda\\). This is distinct from standard PGP's ideal-risk-level targets in equation 20. Added tests cover feasibility for \\(\\lambda\\in\\{0.25,0.50,0.75\\}\\) and endpoint recovery of the component risk-parity solutions.
- **Standard PGP audit still open:** Equation 20's notation appears to mix portfolio volatility \\(\\sigma_p\\) with variance \\(w'\\Sigma w\\). The current implementation uses volatility; resolve this notation against the paper's equations/empirical exhibits before calling it an exact replication.
- **Paper design:** Seven MSCI total-return equity indices in EUR — MSCI EMU, UK, USA, Canada, Japan, Pacific ex-Japan, and Emerging Markets — July 2002–June 2022. Barclays 3-month Euribor Cash Index is the risk-free/MAR reference. Monthly tests use 60-month windows and 3-month rebalances; weekly tests use 52-week windows and 4-week rebalances. The mixed-risk family tests volatility weights \\(\\lambda=0.75,0.50,0.25\\), plus pure-volatility and pure-fourth-moment endpoints. The paper reports the kurtosis hierarchy Minimum Kurtosis, then Kurtosis Risk Parity, then Equal Weight, and warns that stronger kurtosis emphasis makes weights more erratic and minimum-risk portfolios more polarized.
- **Data blocker:** The licensed seven-index EUR total-return panel is not in the repository. A pure, tested EUR conversion and resampling helper now exists at `research/sandbox/braga_riso_zoia_proxy_data.py`. It expects dividend-adjusted USD price levels and EURUSD=X (USD per EUR), divides USD prices by FX before calculating returns, and preserves missing observations rather than forward-filling. A reproducible Yahoo Finance downloader now exists at `data/pull_braga_riso_zoia_proxy.py` and writes raw adjusted USD prices, EURUSD, and monthly/weekly EUR return panels. The actual data download and panel review still need to be run. EEM inception truncates the common sample; proxy tracking differences mean this is exploratory only, never an exact replication.
- **Validation still required:** Optimizer, modified-PGP endpoint, and walk-forward timing tests are present; latest CI run still needs confirmation. Inspect solver failures and equal-contribution errors; verify fee application and next-period timing in the full AlgoResult path; run and audit the seven-proxy USD adjusted-price downloader plus EURUSD=X; inspect monthly and weekly EUR proxy returns; compare all methods against equal weight, minimum variance, volatility risk parity, and paper tables/figures where comparable. Report CAGR, volatility, Sharpe, Sortino, Calmar, MaxDD, realized fourth moment/kurtosis, turnover, concentration, and solver failures. No exact MSCI dataset is present. No performance backtest has yet been completed.
- **Transaction costs:** Zero-cost baseline by default; cost sensitivity remains explicit and separate.
- **Key commits:** Optimizer `beca35f`; adapter `e36f262`; modified-PGP tests `603b807`; specification `cb36bdf`.
- **Source:** [2026 article](https://doi.org/10.1016/j.irfa.2025.104728); [2023 kurtosis risk-parity paper](https://doi.org/10.1080/14697688.2022.2145988); [2023 empirical comparison](https://doi.org/10.1016/j.frl.2023.103797).

### Tsang, Sit & Wong (2025), "Adaptive Robust Online Portfolio Selection" — ALREADY IN SANDBOX

- **Publication:** European Journal of Operational Research, 321(1), 214–230 (16 February 2025). DOI: 10.1016/j.ejor.2024.09.002. The 2025 journal article is based on the authors' arXiv:2206.01064 preprint.
- **Existing implementations:** Production strategy_olps_relp.py; detailed paper-settings reconstruction in research/sandbox/sandbox_strategy_adaptrobustolps.py. The sandbox file explicitly identifies itself as a validation duplicate of the production implementation, not a new strategy family.
- **Distinct contribution:** Sequential robust optimization for online portfolio selection, with an adaptive scheme that selects model parameters over time. The paper explicitly models transaction costs.
- **Decision:** Do NOT create another implementation. Treat the sandbox as a fidelity/validation exercise against the production implementation and the paper's SP500-21 test bed. Review its documented journal-vs-preprint and execution/cost-accounting deviations before considering promotion or replacement.
- **Status:** EXISTING — duplicate check resolved; validation/reconciliation only.

### Shi & Palomar (2024), "SAOFTRL: A Novel Adaptive Algorithmic Framework for Enhancing Online Portfolio Selection"

- **Publication:** IEEE Transactions on Signal Processing, vol. 72, 5291–5305 (published 11 November 2024). DOI: 10.1109/TSP.2024.3495696.
- **Distinct contribution:** Strongly Adaptive Optimistic Follow-the-Regularized-Leader combines interval-based strongly adaptive meta-learning with optimistic FTRL; the paper also develops an SCA implementation and a mean-variance interpretation with shrinkage estimators and adaptive rolling windows.
- **Candidate implementation:** Treat the full SAOFTRL algorithm as the primary target, with the paper's MVP/shrinkage/adaptive-window interpretation as a separately validated formulation only if the equations establish a reproducible equivalence. Preserve the online, sequential update cadence; do not approximate it with a monthly batch optimizer.
- **Research requirements:** Extract the active-interval construction, CBCE weighting/update equations, prediction term, feasible set, regularization, SCA solver details, and all hyperparameters. Verify portfolio weights at time t use only information available through t-1 before applying them to t returns.
- **Validation:** Reproduce the paper's datasets and regret metrics as well as portfolio metrics (CAGR, volatility, Sharpe, MaxDD, turnover); include equal-weight, FTRL, OFTRL and other paper benchmarks. Test computational scaling and solver convergence.
- **Duplicate audit:** Not yet complete. Search existing OLPS/FTRL/ONS/online-universal-portfolio implementations and registries; avoid duplicating a mathematically equivalent existing mode.
- **Status:** QUEUED — full-method extraction and duplicate audit required.

## QUEUED TO BUILD (machinery ready)

### Grobys (2011), "The less likely the better" (JAFB) — BUILT
- **Status:** BUILT 2026-10-11 as `grobys_spy_0075` and `grobys_spy_0050` modes in `strategy_bulla_ms.py` (P(high-vol)>0.925 / >0.95).
- **Validation (1998-2026):** grobys_spy_0075 6.13%/0.50/-43.23%; grobys_spy_0050 6.73%/0.53/-41.38%. Better than Bulla's 4.30%/0.46/-43.97% but still honest negatives vs SPY buy-and-hold. The low-threshold insight helps but doesn't fix the late-in/late-out whipsaw.

---
*Maintained by the research sweep. Last updated: 2026-11-30.*

## BLOCKED ON DATA (OPTIONS SENTIMENT)

### Scheler (2022), "The Put/Call Ratio as a Contrarian Market Timing Indicator" (Amadeus Capital)
- **Rules:** Fully specified. CBOE equity put/call ratio: "Fear" = P/C > 1.0 (extreme pessimism, ~2.5% of days) -> subsequent 7/15/30-day S&P 500 returns elevated; "Greed" = P/C < 0.4 -> subsequent returns negative. 2000-2022.
- **Published:** Mean/median returns following Fear days exceed normal days at 7/15/30d; S&P dropped 5% on average in the 7 days BEFORE Fear events.
- **Blocker:** PARTIALLY UNBLOCKED 2026-10-11 — free CBOE CDN CSVs verified (no login):
  equity series now in repo at `data/pcr_equity.csv` (4,018 rows, 2003-10-17 → 2019-10-04),
  total series at `data/pcr.csv` (6,044 rows, 1995-09-27 → 2019-10-04); builder `data/pull_pcr.py`
  re-downloads/stitches automatically. Yahoo does NOT carry ^CPC (chart API "Not Found", verified).
  REMAINING GAP: no free post-2019-10-04 history (CBOE DataShop is paid) and no free
  2000–2003 equity series — the paper's 2000–2022 window (incl. the COVID fear cluster)
  cannot be fully replicated free. Validation on 2003–2019 is now possible.
  Caveats: 2012-06-11 equity definition change (excludes ETPs after); Fear>1.0 occurs on
  0.82% of days in 2003–2019 vs the paper's ~2.5% over 2000–2022.
- **Priority:** HIGH — directly addresses the reentry problem (fear = buy signal), specific thresholds, practitioner-validated.

### Houlihan & Creamer (2018), "Leveraging a call-put ratio as a trading signal" (Quant. Finance 19(5))
- **Rules:** Participant-level put-call ratio predicts directional moves; long-short portfolios show abnormal returns net of Carhart 4-factor + costs. 2005-2012.
- **Blocker:** Requires proprietary participant-level options volume data (not CBOE aggregate). Cannot replicate with public data.
