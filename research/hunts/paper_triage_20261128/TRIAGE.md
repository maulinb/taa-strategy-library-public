# Paper triage, 2026-11-28 (204 papers)

Scope: the 201 'not implemented' papers from the 2026-11-28 upload plus the 3 partial/docs-only ones (5785443, 4374766, 6371558). Basis: full text read at triage depth (pdftotext of the PDF in the repo, abstract + method + data sections + headline results), checked against `data/paper_algorithm_map.csv`, `research/sandbox/REJECTED.md` and the sandbox/root strategy files on public main (ecd2fe4; no commits landed on main during triage). Per-paper machine-readable rows are in `TRIAGE.csv`; rule sheets for A papers are in `rule_sheets/`.

## Classes

| Class | Meaning | Count (files) |
|---|---|---|
| A | Deterministic allocation/timing rule, runnable on bundled public data | 25 (21 unique papers after 4 duplicates) |
| A-ML | Same, but the strategy is ML/RL; deferred until the owner decides on the standing ML gate | 4 |
| B | Tradable or timing rule, but needs data not in the repo | 92 (about 80 unique after duplicates) |
| C | Diagnostic, asset-pricing, theory or survey; no implementable portfolio rule | 83 |
| Total | | 204 |

Honest read: only 21 unique papers have a rule that is both mechanical and runnable on bundled data. Most of today's upload is asset-pricing and cross-sectional work built on CRSP/Compustat/I/B/E/S, options, intraday or text data. So there are fewer, smaller batches than the 4-8 x 5-12 you asked for; group sizes below are 4-8 papers. G6 is a class-B batch that becomes runnable after one shared data-build task.

## Groups (implementation batches)

| Group | Name | Papers (ssrn ids) | Shared data / caches | Reusable helper code |
|---|---|---|---|---|
| G1 | Regime / HMM / VIX-overlay allocation (ETF + VIX) | 5785443, 6823998, 7249698, 7375298, 7608400 (5 unique; * = duplicate) | spy_ohlc_daily.parquet, taa_prices.csv (SPY/TLT/IEF/GLD/QQQ/AGG), vix_cache.csv, vix3m_cache.csv, fred_cache.csv | `regime_models.py` (shared regime engine; Yeh port in `sandbox_strategy_yeh_hmm.py` is deliberately isolated, read `YEH_HMM_PORT_NOTES.md`), `data_loader.py`, `algo.py`, existing `sandbox_strategy_*regime*.py` as patterns; write one `research/sandbox/hmm_common.py` for walk-forward fit + filtered probabilities |
| G2 | Index trend, valuation and calendar timing rules | 3585714, 5618712, 6125726, 6513421, 1568267, 1787554*, 3115846 (6 unique; * = duplicate) | gspc_ohlc_cache.csv, spy_ohlc_daily.parquet, shiller_ie_monthly.parquet, shiller_cape_monthly.csv, fred_cache.csv (GS10, TB3MS), french_mkt_rf_daily.parquet, crypto_spot_cache.csv | `research/sandbox/zakamulin_common_signal_tsmom.py`, `zakamulin_ten_dataset_tsmom.py`, `zakamulin_transaction_cost_trend.py`, `litscan_common.py`, `data_loader.py` |
| G3 | French factor / size timing and volatility management | 7005278, 1951931, 2080404, 2407199 (4 unique; * = duplicate) | french_ff3_monthly.parquet, french_ff5_monthly.parquet, french_mom_monthly/daily.parquet, fred_cache.csv, fredmd_full.csv, vix_cache.csv | `litscan_common.py`, `zakamulin_momentum_risk_timing.py`, `zakamulin_momentum_augmented_volatility.py`, `data/pull_french_*.py` |
| G4 | Portfolio construction on French datasets (1/N vs MV, shrinkage) + static allocation | 6279178, 2786291, 5527080, 6959079, 968223, 4281138, 1099293, 2819254, 3991279* (8 unique; * = duplicate) | french_*_monthly caches (48/30/12-industry, 6port 2x3, FF3/FF5), taa_prices.csv, crypto_spot_cache.csv | `litscan_common.py`, `zakamulin_softmax_sharpe.py` for portfolio-rule scaffolding; write one shared `portfolio_rules.py` (1/N, MV, shrinkage, combination) in research/sandbox |
| G5 | ML/RL timing and selection (DEFERRED: needs owner OK on the ML gate) | 6503320, 7314729, 7595598, 6835039 (4 unique; * = duplicate) | taa_prices.csv, nasdaq100_ohlcv, dow30_ohlcv, sp500_ohlcv.parquet | `regime_models.py`; no ML framework is vendored, check `requirements` before adding any |
| G6 | Equity-premium predictor timing (B: needs one shared predictor-panel data build) | 4995238, 4102419, 5025593, 5497463, 5497858, 6079327*, 6547238*, 1257858, 2188989, 3428095 (8 unique; * = duplicate) | shiller_ie_monthly.parquet (P, D, E, CPI), fred_cache.csv (AAA, BAA, GS10, TB3MS, INDPRO, UNRATE...), fredmd_full.csv, new cache `data/gw_predictors_monthly.csv` (to build) | new `data/pull_gw_predictors.py` registered in `data/ensure_cache.py` BUILDERS; `litscan_common.py` |

## Per-group paper list (A, A-ML and G6)

### G1: Regime / HMM / VIX-overlay allocation (ETF + VIX)

- **5785443** (A) Regime-Based Portfolio Allocation Using Hidden Markov Models and Reinforcement Learning: HMM regime rotation (rule-based part only)
- **6823998** (A) Anchor-Stabilized HMM for Multifactor Portfolios: Anchor-stabilised HMM factor-regime allocation
- **7249698** (A) VIX Term-Structure Markov-Switching GJR-GARCH: Markov-switching GJR-GARCH with VIX term-structure transitions (Liu)
- **7375298** (A) Bayesian Dynamic Asset Allocation: Bayesian sticky-HMM multi-asset allocation
- **7608400** (A) Regime-Aware Nasdaq Allocation: Growth, Drawdowns, and Recovery: Nasdaq-100 / equities / bonds / gold / reserves monthly rule + optimiser

### G2: Index trend, valuation and calendar timing rules

- **3585714** (A) Time Series Momentum in the US Stock Market: Empirical Evidence and Theoretical Analysis: Zakamulin time-series momentum on the S&P Composite (long-only vs long-short)
- **5618712** (A) The Fragility of Optimization: How Estimation Risk Undermines Active Investing with Autore: Trend-following vs optimal AR allocation (French portfolios)
- **6125726** (A) Calendar Anomalies: Real Patterns or Data-Mining Artifacts?: Calendar anomalies with data-mining-adjusted bootstrap (incl. Sell-in-May)
- **6513421** (A) Reassessing the Predictive Power of P/E Ratios and: Valuation and bond-stock yield-gap crash signals
- **1568267** (A) Forecasting the Equity Risk Premium: The Role of Technical Indicators: Neely-Rapach-Tu-Zhou technical indicators for the equity premium (also 1787554, same paper)
- **1787554** (A) Forecasting the Equity Risk Premium: The Role of Technical Indicators Christopher J. Neely: Neely-Rapach-Tu-Zhou technical indicators for the equity premium (also 1787554, same paper) [dup of 1568267]
- **3115846** (A) Learning and Predictability via Technical Analysis: Evidence from Bitcoin and Stocks with : Bitcoin price / moving-average ratio timing (Detzel-Liu-Strauss-Zhou-Zhu)

### G3: French factor / size timing and volatility management

- **7005278** (A) When Simplicity Beats Optimization: Evidence from Factor Timing, Volatility Management, an: Volatility-managed factors vs 1/N vs mean-variance
- **1951931** (A) Forecasting the size premium over diﬀerent time: Size-premium predictability and active alpha (Zakamulin)
- **2080404** (A) Predictable Dynamics in the Small Stock Premium Valeriy Zakamulin∗: SMB predictive model with January effect and prior market returns
- **2407199** (A) Taming Momentum Crashes: A Simple Stop-Loss Strategy Yufeng Han: Han-Zhou-Zhu stop-loss momentum

### G4: Portfolio construction on French datasets (1/N vs MV, shrinkage) + static allocation

- **6279178** (A) Optimal Buy-and-Hold Asset Allocation: A Multi-Horizon Drawdown-Constrained Approach: 40/40/20 growth/gold/Bitcoin static allocation
- **2786291** (A) Superiority of Optimized Portfolios to Naive Diversification: Fact or Fiction?∗: Cautionary note on French datasets in the 1/N debate (replication/diagnostic)
- **5527080** (A) Mean-Variance Strikes Back: Reassessing the Superiority of 1/N Diversification: MV vs 1/N with consistent overall risky exposure
- **6959079** (A) Unified Shrinkage for High-Dimensional Portfolio Choice∗ Jialin Ouyang Han Tong Ming Yuan: Unified shrinkage portfolio rule
- **968223** (A) Incorporating Economic Objectives into Bayesian Priors: Portfolio Choice under Parameter U: Bayesian priors with economic objectives (Tu-Zhou)
- **4281138** (A) Why Naive 1/N Diversification Is Not So Naive,: 1/N combined with estimated rules (also 3991279)
- **1099293** (A) Being Naive about Naive Diversification: Can Investment Theory Be Consistently Useful? Jun: Tu-Zhou combined theory-based rules vs 1/N
- **2819254** (A) Optimal Portfolio Choice with Estimation Risk: No Risk-free Asset Case: Optimal combination with estimation risk, no risk-free asset
- **3991279** (A) Why Naive 1/N Diversification Is Not So Naive,: 1/N combined with estimated rules (also 3991279) [dup of 4281138]

### G5: ML/RL timing and selection (DEFERRED: needs owner OK on the ML gate)

- **6503320** (A-ML) Regime-Aware Allocation for Robust Multi-Asset Portfolio Management: Jump-model regime allocation (SPX/AGG/USD/GLD)
- **7314729** (A-ML) Dynamic Factor Allocation through Risk-Conditioned Strategy Selection: RL selector over factor strategies
- **7595598** (A-ML) From Regimes to Portfolios for Strategic and Tactical Allocation: Gradient-boosting + CVaR / Black-Litterman on 10 ETFs
- **6835039** (A-ML) Daily Market Return Prediction with Transformer∗: Transformer for daily market return prediction

### G6: Equity-premium predictor timing (B: needs one shared predictor-panel data build)

- **4995238** (B) Market Risk Premium: A Single Optimal Predictive Factor: 50 predictors incl. expected GDP growth, fiscal policy uncertainty, payout ratio (FRED-MD subset + non-FRED series not bundled)
- **4102419** (B) Macro Financial Trends and Market Expected: 14 Goyal-style economic/financial predictors and their moving-average trends, plus neural nets (ML)
- **5025593** (B) Market Return Decomposition and Equity Risk Premium Predictability: 41 predictors of Goyal et al. 2024 (only ~10 reconstructable from bundled Shiller/FRED)
- **5497463** (B) Equity Risk Premium Prediction: Return Decomposition and Noise Shrinkage: Goyal-Welch predictor panel (return decomposition + noise shrinkage)
- **5497858** (B) Equity Risk Premium Predictability: Insights from Return Decomposition and Forecast Combin: Goyal-Welch predictor panel (return decomposition + forecast combination)
- **6079327** (B) Market Return Decomposition and Equity Risk Premium Predictability: dup of 5025593 [dup of 5025593]
- **6547238** (B) Market Return Decomposition and Equity Risk Premium Predictability: dup of 5025593 [dup of 5025593]
- **1257858** (B) Out-of-Sample Equity Premium Prediction: Combination Forecasts and Links to the Real Econo: Goyal-Welch 15-predictor panel 1947-2005 (about 8 reconstructable from Shiller P/D/E/CPI + FRED AAA/BAA/GS10/TB3MS; svar, ntis, b/m, ltr missing)
- **2188989** (B) Forecasting Stock Returns in Good and Bad Times: The Role of Market States∗ Dashan Huang F: TMR (12m market return, bundled) plus NBER recession dummy / good-bad state definition (USREC not bundled; trivial FRED series)
- **3428095** (B) Time-Series and Cross-Sectional Stock Return Forecasting: New Machine Learning Methods Dav: Goyal-Welch predictor panel + elastic net (ML)

## Class B papers outside G6: missing data

| ssrn_id | Title | Missing data |
|---|---|---|
| 7170118 | Simple Regime Rules, Not More Factors: A Historical Case Study in Fact | Proprietary U.S. equity research panel (198 factor curves across 11 sectors) |
| 6107187 | A Causal Regime–Risk–Stability Framework for GTAA: A Modular Portfolio | Regional total-return index set: DM equity, Bloomberg US Treasury TR, credit, real assets, FX, commodities (GSCI gold TR); ETF proxies only partial |
| 7459598 | From Regime Forecast Accuracy to Allocation Value | Global equity (MSCI ACWI) / Bloomberg Global Agg / T-bill monthly history before ETF inception (estimation through 2019); plus 7 ML classifiers |
| 7546580 | Multi-Factor Timing： A Dynamic Strategy Selection Framework Based on H | Chinese A-share quarterly data, 242 candidate multi-factor strategies |
| 2675298 | “Short Interest and Aggregate Stock Returns” | dup table of 2474930 (only a results table in the PDF) (dup of 2474930) |
| 3220751 | Iterated Combination Forecast and Treasury Bond Predictability Hai Lin | Treasury bond returns and large macro predictor set (CRSP Treasury, FRED-MD full) |
| 3883760 | Going Supranational: Anomaly-Market Linkages and New Dimensions of Mar | 100 anomalies in 44 non-US countries |
| 5492321 | Commodity Risk Premium: Explaining Commodity Returns and Predicting Eq | Commodity futures term structure (cRP) for equity-premium prediction |
| 5717244 | Interpretable Factors of Firm Characteristics | CRSP/Compustat characteristics panel |
| 6459778 | Words vs. Actions: Credibility on Social Media and Investor Beliefs | Snowball social-media/trading data |
| 6990562 | Hearing and Seeing the Fed: Multimodal Signals Beyond Text | FOMC audio/video + intraday option/ETF data |
| 3108007 | Asymmetry in Variance: Does It Matter to Stock Returns?* Xiaoxiao Tang | Option/stock panel for AVar (CRSP + intraday) |
| 3204753 | Firm Characteristics and Chinese Stocks | Chinese stock characteristics |
| 3282420 | Firm Fundamental Cycles∗ | Firm fundamentals cycles, Compustat/CRSP |
| 3819394 | Does Compensation Matter? Evidence from CD&A Disclosures∗ | Compustat/ExecuComp disclosure text |
| 3950009 | Myopic Expectations and Stock Market Mispricing∗ Yingguang Zhang Guofu | I/B/E/S analyst forecasts |
| 4016154 | Do Labor Flows Matter in the Stock Market? | Employee resume/labor-flow data + CRSP |
| 4019170 | Which Expectation?∗ Juhani T. Linnainmaa Yingguang Zhang Guofu Zhou | I/B/E/S analyst forecasts |
| 4140701 | International Corporate Bond Returns: Uncovering Predictability | International corporate bond panel (Datastream/ICE) |
| 4342267 | Ex-Ante Risk Premia on Earnings Announcements: Evidence from the Optio | Options (OptionMetrics) earnings-announcement premia |
| 4342477 | Hide in the Herd: Uncertainty and Informational | I/B/E/S analyst forecasts + macro uncertainty |
| 4344929 | Narrative Risk and Expected Market Return * Hong Liu | Narrative-risk text index from news |
| 4374766 | Hidden Momentum in Corporate Bonds | Corporate bond cross-section (TRACE); previously logged in REJECTED.md |
| 4495010 | Model Selection via Automated Machine Learning | CRSP/Compustat characteristics + AutoML |
| 4495055 | Model Selection via Automated Machine Learning | dup of 4495010 (dup of 4495010) |
| 4595248 | Interpretable Factors of Firm Characteristics | dup of 5717244 (dup of 5717244) |
| 4674294 | Expected Index Option Return: What Can We Learn From Macro and Anomali | Index option returns (OptionMetrics) |
| 4674858 | Optimal Portfolio Choice with Economic Constraints: A Genetic Programm | Predictor/characteristic panel for genetic-programming portfolio rule |
| 4768908 | Leading Stocks and the Stock Market Expected Returns | Leading-stock identification via ML on CRSP, used to predict market |
| 4991516 | Conditional Asset Pricing in Currency Option Markets∗ | Currency option data |
| 5145529 | Long–Short is Not Enough: Representing | CRSP characteristics panel |
| 1596987 | Volatility Trading: What Is the Role of the Long-Run Volatility Compon | Variance-swap/option term structure for volatility trading |
| 2911120 | Corporate Activities and the Market Risk Premium | Corporate-activity index (Compustat/SDC issuance, repurchases, M&A) 1986-2015 for market-premium timing |
| 3512490 | Link Complexity and Cross Predictability | CRSP stock panel + firm link (customer/supplier) data |
| 3740807 | Predictive Information in Corporate Bond Yields | Corporate bond returns/yields cross-section (WRDS/TRACE) |
| 4011460 | Heterogeneous Responses in Financial Markets | CRSP stock panel + ML Fama-MacBeth |
| 4374753 | Predictive Information in Corporate Bonds for the Equity Premium∗ | Corporate bond term-structure slope (TRACE/ICE bond returns) |
| 4950235 | Fear in the “Fearless” Treasury Market Tianyang Wanga , Yuanzhi Wangb  | Treasury market fear measure (MOVE/option data) and Treasury returns |
| 5340983 | Data-mined Anomalies and the Expected Market Return∗ | Anomaly long-short portfolios (CRSP/Compustat) as predictors of market return |
| 1914227 | Forecasting Government Bond Risk Premia Using Technical Indicators Jer | Treasury bond excess returns (Fama-Bliss/CRSP) with 14 technical indicators on yields |
| 2460540 | Cost Behavior and Stock Returns∗ Dashan Huang Fuwei Jiang | Compustat cost-behavior fundamentals |
| 3205660 | An Information Factor: What Are Skilled Investors Buying and Selling?* | Institutional info factor (13F/holdings) + CRSP |
| 3399746 | The Value of Data: Analyst vs. Machine∗ | I/B/E/S analyst reports (1.3M) + stock panel |
| 3612922 | Employee Sentiment and Stock Returns ∗ | Employee sentiment (Glassdoor text) |
| 3678363 | Extrapolation: Price vs. Value∗ Dashan Huang | Compustat fundamentals, analyst forecasts |
| 3723126 | Seeing Is Believing: Annual Report Visuals and Stock Returns | Annual-report visuals (text/image) + CRSP |
| 4245333 | Principal Portfolios: the Multi-signal Case* Songrun He | Signal panel (CRSP/Compustat) for principal portfolios |
| 4250903 | Employee Sentiment and Stock Returns ∗ | dup of 3612922 (dup of 3612922) |
| 4301015 | Betting Against the Crowd: Option Trading and Market Risk Premium∗ | Aggregate S&P option trading volume/open interest (OptionMetrics/CBOE) |
| 4404190 | A New Option Momentum: The Role of the Systematic Component ∗ | OptionMetrics option panel (momentum) |
| 5018430 | Intraday Option Return Predictability ∗ Zhi Da1 , Ilias Filippou2 , Ru | Intraday option data |
| 5081696 | Intraday Option Reversals: Return Predictability and Market Efficiency | Intraday option data |
| 6276278 | Generative AI for Finance: Embedding Numerical Information into Firm S | Generative-AI firm sequences, CRSP/Compustat |
| 6712298 | Large Language Models for Asset Pricing: Learning | Earnings call text + LLM |
| 2346299 | Forecasting corporate bond returns with a large set of | Corporate bond returns (TRACE/WRDS) and large predictor set |
| 2624650 | Anomalies Enhanced: A Portfolio Rebalancing Approach Yufeng Han | CRSP/Compustat firm characteristics (8 anomalies) |
| 2730304 | Overnight-Intraday Reversal Everywhere1 Chun Liua , Yang Liub , Tianyu | Overnight vs intraday returns across futures, FX and stocks; bundled overnight_ohlc covers ~30 ETFs only |
| 3107612 | Are Bond Returns Predictable with Real-Time Macro Data?∗ | Real-time macro vintages (ALFRED) and Treasury bond returns |
| 3171375 | Expected return, volume, and mispricingI | Volume/valuation, CRSP + I/B/E/S |
| 3185140 | Sentiment Across Asset Markets∗ Dashan Huang | Thomson Reuters MarketPsych sentiment across asset markets |
| 3402038 | Trend Factor in China: The Role of Large Individual Trading∗ Yang Liu | Chinese A-share stock panel with large-trader volume |
| 3455713 | Economic Fundamentals and Short-Run Exchange Rate Prediction: A Machin | FX spot and macro fundamentals panel |
| 3726609 | Maximizing the Sharpe Ratio: A Genetic Programming | CRSP/Compustat characteristics panel (genetic programming) |
| 3795486 | Do Option Characteristics Predict the Underlying Stock Returns in | OptionMetrics stock options |
| 3869272 | ESG and the Stock Market: Is ESG Exposure Systematic? | ESG exposure data (ESG ratings) |
| 4213690 | Commodity Risk Premium: Explaining Commodity Returns and Predicting Eq | dup of 5492321 (dup of 5492321) |
| 4699231 | Unusual Financial Communication | Earnings call text/communication + I/B/E/S |
| 4717935 | Empirical Asset Pricing with Probability Forecasts | CRSP stocks + ML probability forecasts |
| 4729672 | Option Expected Hedging Demand | OptionMetrics hedging-demand panel |
| 1508484 | International Stock Return Predictability: What is the Role of the Uni | International country index returns + predictors (MSCI/Datastream) (dup of 1572946) |
| 1572946 | International Stock Return Predictability What is the Role of the Unit | dup of 1508484 |
| 2311618 | Investor Sentiment Aligned: A Powerful Predictor of Stock Returns Dash | Baker-Wurgler sentiment components (not bundled) |
| 2440866 | Market Intraday Momentum∗ Lei Gao | Intraday SPY returns (30-min/5-min bars); bundled data are daily |
| 2474930 | Short Interest and Aggregate Stock Returns⇤ | Aggregate short interest series 1973-2014 (NYSE/Compustat); bundled FINRA cache is stock-level from 2013 |
| 2552752 | Intraday Momentum: The First Half-Hour Return Predicts the Last Half-H | Intraday SPY/ETF 30-min bars |
| 2662288 | Manager Sentiment and Stock Returns Fuwei Jiang Joshua Lee | Manager sentiment index from text of earnings calls/filings |
| 2894068 | Twin Momentum: Fundamental Trends Matter∗ Dashan Huang | Compustat fundamentals + CRSP |
| 3165284 | Time series momentum: Is it there?I | 55 liquid futures (continuous series) for time-series momentum; ETF proxy only partial |
| 3194387 | Investor Attention and Stock Returns ∗ | Investor attention index (search/news text data) |
| 3562774 | Anomalies and the Expected Market Return XI DONG, YAN LI, DAVID E. RAP | Anomaly long-short portfolios (CRSP/Compustat) as predictors of market return |
| 4062260 | Systematic Momentum: A New Class of Price Patterns∗ | CRSP stock panel (systematic component momentum) |
| 4660148 | ChatGPT and Deepseek: Can They Predict the Stock Market and Macroecono | WSJ text and ChatGPT/DeepSeek outputs |

Suggested B unlock order (largest number of papers per data task): (1) Goyal-Welch-style predictor panel (G6, 10 papers; mostly reconstructable from Shiller+FRED, add NBER USREC); (2) intraday SPY bars (2 papers); (3) OptionMetrics/CBOE option data (about 10 papers); (4) CRSP+Compustat+I/B/E/S panel (about 35 papers; licensed, not available); (5) text/LLM sources (about 12 papers); (6) bond data (TRACE/CRSP Treasury, 9 papers); (7) futures continuous series (3-4 papers).

## Class C papers

See TRIAGE.csv (`triage_class=C`); the reason column gives the category. 83 papers. Includes the REJECTED.md items 6371558 and 5057525 (diagnostics; stay rejected). 2773134 states explicitly that VIX peaks are identifiable only ex post.

## Implementation brief template (applies to every group)

Use this for one agent per group. Paste the group-specific block after it.

1. Work only in a fresh clone of maulinb/taa-strategy-library-public. Create branch `research/papers-<group>-2026-11-28` off current main and open ONE DRAFT PR per group. Commit and push (non-force) about every 3 papers or 15 minutes. Use GH_PUSH_TOKEN only inside the URL/askpass and never print it. Run a secret scan before each push.
2. Read AGENT_PROCEDURES.md (sections 3, 4, 6) and CONTRIBUTING.md first. Sandbox only: new code goes in `research/sandbox/sandbox_strategy_<name>.py` (plus one shared helper module per group). No promotion to root `strategy_*.py`, no edits to run_all_strategies, dashboard, CI or paper map without owner approval.
3. Each strategy: module-level `*REGISTRY`, `from_registry(mode)`, an `Algo` subclass, explicit `MODES = {...}`, `ensure_cache()` at import, seven-section docstring (SOURCE, ALGORITHM INTUITION, WHEN IT WORKS/DOESN'T, PAPER-UNIQUE ITEMS, DRAWDOWN ANATOMY, WHERE TO FIND RESULTS, MAINTENANCE NOTE).
4. Conventions: Convention A (weights decision-date aligned, runner applies one-session lag, do not shift again), last-trading-day month-ends, no look-ahead, NaN warm-up (no zero fill), fail loudly, `TAA_OFFLINE=1` with bundled caches only. No new network pulls; if a cache is needed, add `data/pull_<name>.py` and register in `data/ensure_cache.py` BUILDERS, bundled as a file.
5. No FMP code, FMP keys or any API key anywhere. No tokens in code, logs or PR text.
6. Tests per strategy: import, construct every registry mode, smoke on `data/test_fixtures/`. Goldens only via `tools/generate_goldens.py` and never silently updated; no entries in `tests/known_failures.txt` unless vintage-pinned.
7. Before coding a paper, check REJECTED.md and `data/paper_algorithm_map.csv` for duplicates; read the PDF in full for exact parameters and the rule sheet in `research/hunts/paper_triage_20261128/rule_sheets/<ssrn>.md` (fields marked extract/confirm are open).
8. For every paper: reproduce the paper's sample and compare to the paper's headline numbers in a results table (paper vs. ours, explain gaps). Do NOT retune parameters on 2022-2026; if you show 2022-2026, label it out-of-sample and unchanged. Report negative results honestly; a failed replication is a valid deliverable.
9. PR body: table of papers (implemented / partial / skipped with reason), data caveats, paper-vs-ours numbers, and 'no promotion requested'. Mark draft.

## Group-specific blocks

**G1 Regime / HMM / VIX overlay (5 papers: 7249698, 7375298, 6823998, 7608400, 5785443).** Order: 7249698 (VIX data bundled, simplest), 7608400, 7375298, 6823998, 5785443 (only the HMM rotation baseline, not RL; REJECTED.md entry must be updated in the PR text, not edited without owner OK). Build `hmm_common.py` once: walk-forward fit, filtered (not smoothed) probabilities, label-switching fix. Beware look-ahead from smoothed probabilities and full-sample parameter fits. 6823998 headline (Sharpe 1.33, MaxDD -3.6%) is implausibly good: verify before accepting.

**G2 Index trend / valuation / calendar (6 unique papers: 3585714, 5618712, 1568267 (+1787554), 3115846, 6513421, 6125726).** Reuse the Zakamulin TSMOM helpers. 1568267: implement the price-based indicators only (volume ones from 1999 via SPY, flag); macro half goes to G6. 3115846: BTC from 2014-09 only (paper sample may be longer; say so). 6125726: U.S. part only. 6513421: bundled earnings stop at 2023-09.

**G3 French factor / size timing and vol management (4 papers: 7005278, 2407199, 1951931, 2080404).** 2407199 already has a rule sheet on main (docs/research/zhou_han_zhou_zhu_2016_stoploss_momentum_rule_sheet.md); coordinate and do not duplicate. UMD is a proxy for decile WML; state it. Identify the nine factors in 7005278 and which are bundled.

**G4 Portfolio construction on French datasets (8 unique papers: 5527080, 2786291, 4281138 (+3991279), 1099293, 6959079, 2819254, 968223, 6279178).** Lowest TAA relevance: these are 1/N-vs-MV estimation-risk studies, not timing rules. Build one `portfolio_rules.py` and one multi-mode sandbox strategy; the value is as a benchmark library. 6279178 is a hindsight-optimised static allocation: label it in-sample. 2786291 is a diagnostic (dataset-dependence), treat as a robustness check.

**G5 ML/RL (6503320, 7595598, 7314729, 6835039): DEFERRED.** Do not launch until the owner lifts the ML gate recorded in REJECTED.md. If launched: fixed seeds, walk-forward only, no hyper-parameter search on 2022-2026, declare dependencies before adding any.

**G6 Equity-premium predictors (B, 10 files, 6 unique: 1257858, 2188989, 4102419, 4995238, 3428095, 5025593 (+6079327, 6547238), 5497463, 5497858).** Step 1 (own PR): build and bundle `data/gw_predictors_monthly.csv` from Shiller + FRED (+ NBER USREC), documenting which Goyal-Welch variables are missing (svar, ntis, b/m, ltr, corpr, tbl variants may be absent) and that vintages are current-revision. Step 2: implement mean-variance-timing strategies from the predictors. Several are ML (4102419, 3428095): gate applies.

## Caveats

- Triage depth: classification used abstracts, data sections and headline results from the full text, not line-by-line method review. Rule sheet fields tagged 'extract/confirm' are open and the implementing agent must read the PDF.
- Headline numbers are as read in triage; not verified by replication.
- 2407199 already has a rule sheet (not an implementation) on main; no sandbox implementation exists for it.
- No strategy code was changed; nothing outside this folder was touched; main untouched.
