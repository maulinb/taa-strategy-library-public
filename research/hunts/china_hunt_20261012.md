# China TAA Hunt — Oct 12, 2026

Target: Chinese academic papers, SSRN working papers by Chinese authors,
Chinese quant-fund / brokerage (券商金工) research, and Chinese
practitioner books/blogs with systematic TAA or timing rules — plus
DAILY-trading algorithms from these sources.

Baseline: 351 strategy files. Cross-checked
research/new_algo_hunt/covered_algorithms.txt + covered_strategy_files.txt
before building (Neely-Rapach-Tu-Zhou technical timing and Xu-Li-Singh-Park
I-XTSM were already built in prior hunts — skipped as duplicates).

Method: OpenAlex (China-affiliated author filter), Semantic Scholar API
(rate-limited, abandoned), SSRN full-text PDFs, Huatai Securities research
portal (crm.htsc.com.cn), Chinese-language web search (券商研报, 择时模型).

## BUILT (3 files, 8 modes — all smoke-tested, runner-discovered)

### 1. strategy_huatai_sync.py — Huatai Global Synchronized Timing (BROKERAGE)
- Source: 林晓明 (Lin Xiaoming) & 刘志成, 华泰证券研究所,
  《全球多市场择时配置初探》("A Preliminary Study on Global Multi-Market
  Timing Allocation"), 华泰周期择时研究系列, 2017-06-13.
  https://crm.htsc.com.cn/doc/2017/10750101/128dcb8e-5319-4986-9f38-39e2e25b1f08.pdf
- Rules (public, exact, report p.24/p.29): per-index log-YoY timing —
  A_n = ln(P_n/P_{n-12}) bullish iff A_n > mean(A_{n-1},A_{n-2},A_{n-3});
  count bullish across the universe; >=5 bullish -> equal-weight all
  indexes, else cash. No relative timing between indexes.
- Adaptations (documented): 10 US-ETF proxies (FXI,EWH,SPY,DIA,QQQ,EWJ,
  EWU,EWQ,EWG,EWA) — 深证成指 has no US-listed ETF, omitted, threshold
  kept at the paper's absolute >=5; monthly bars; BIL cash.
- Modes: huatai_sync (10-ETF sync), huatai_sync_spy (unified signal -> SPY/BIL).
- Ours (2007-05-30→2026-10-12): sync 6.78%/0.55/−26.86% (risk-on 56%);
  spy 8.75%/0.78/−20.56%. EW10 benchmark same window: 7.00%/0.33/−58.36%.
- Validation vs report (1996–2017, 11 price indexes): 7.32%/0.8359/−26.62%
  vs EW 4.73%/0.3428/−54.27%. Mechanism signature holds on our window:
  same CAGR as equal weight, Sharpe 0.55 vs 0.33, MaxDD −26.9% vs −58.4%.
  Breadth is strongly bimodal (47 months at 0/10 AND 47 at 10/10).
- Worst episodes: Dec 2013–Jun 2016 −26.9% (divergent-markets grind,
  breadth whipsawed around threshold); Jul 2023–Apr 2025 −20.6% (2025
  tariff V-shock, YoY signal late).

### 2. strategy_cjtu_downside.py — Chen-Jiang-Tu downside-risk timing (ACADEMIC)
- Source: Jian Chen (陈建, Xiamen), Fuwei Jiang (姜富伟, SMU), Jun Tu
  (涂俊, SMU), "Dynamic Asset Allocation in Chinese Stock Market", Jan
  2014. http://www.mysmu.edu/faculty/tujun/PortfolioChina2014Jan13.pdf
- Rules (public, exact, eq.1/App.A-B): recursive OLS R̂_{t+1}=α̂+β̂X_t on
  downside-risk predictor (95% EVT-VaR from 5y daily via GPD eq. B.1) or
  5y realized vol; w=(1/γ)R̂/σ̂², γ=5, w∈[0,1.5], rest T-bills.
- Adaptation: US SPY/BIL geography transfer (paper: CSMAR A-shares);
  threshold u=95th pct of 5y losses (paper unstated); 60m rolling
  variance; 36m initial window per paper.
- Modes: cjtu_downside (EVT-VaR), cjtu_rvol (realized vol).
- Ours (SPY/BIL, OOS 2001-01→2026-09): downside R²_OS −0.85%, CER
  +0.16%/yr, 4.28%/0.51/−23.99%; rvol R²_OS −1.23%, CER +0.34%/yr,
  4.81%/0.49/−27.69%.
- Honest verdict: mechanism transfers directionally (recursive β>0 at all
  checkpoints; corr(X_t,r_{t+1})≈+0.07) but OOS MSFE does NOT beat the
  historical mean on US data — paper's +5.99% R²_OS / +594bp CER on
  A-shares 2005–2012 does not replicate in MSFE terms. Small positive CER
  (+16–34bp) remains. Labeled geography-transfer, negative result stated.
- Worst episodes: Oct 2007–2008 −24.0%/−27.7% (VaR spike misread as high
  expected return into the GFC); Jan–Oct 2022 −12% (slow OLS adaptation).

### 3. strategy_tango_fundtiming.py — "It Takes Two to Tango" (ACADEMIC, DAILY)
- Source: Fuwei Jiang, Xinlin Qi, Guohao Tang, Nan Huang (Central Univ. of
  Finance & Economics / ICBC / Hunan Univ. / Harvest Fund), "It Takes Two
  to Tango: Fundamental Timing in Stock Market", SSRN 3252887 (2018).
  https://ssrn.com/abstract=3252887
- Rules (public, exact, eq.5-8): June deciles on BM/EP/GP/ROA (D10 long,
  D1 short, value-weighted, Jul–Jun); MA(20) on each leg's OWN index
  level — long leg in iff P>MA20, short leg short iff P<MA20, else T-bills;
  DIF = Long_MA − Short_MA (zero-cost timed spread).
- Adaptations: PIT S&P 500 (paper: all A-shares; paper also tests US
  market); library PIT TTM fundamentals (2016+); financials not excluded;
  decile index chained across years (paper rebases each July).
- Modes: tango_bm, tango_ep, tango_gp, tango_roa.
- Ours (2017-07-03→2026-10-09) vs untimed B&H spread:
  BM timed 0.45%/0.02/−42.70% vs untimed −8.84%/−0.39/−66.71%
  EP timed −2.61%/−0.12/−53.68% vs untimed −12.91%/−0.59/−74.30%
  GP timed 6.07%/0.27/−43.81% vs untimed 2.57%/0.12/−53.64%
  ROA timed 6.80%/0.32/−45.79% vs untimed 4.61%/0.26/−42.80%
- Verdict: MECHANISM replicates — timing adds +2.2pp (ROA) to +10.3pp
  (EP) CAGR and cuts MaxDD 10–24pp on all four. LEVELS don't transfer:
  S&P 500 value spreads were flat-to-negative 2017–2026 (growth's decade),
  so BM/EP sit near zero — the paper's own US caveat ("profitable but
  less than China") plus large-cap-only and short window.
- Worst episodes: all four worst DDs start Mar 2020 (COVID V-whipsaw:
  sleeves fled to T-bills at the bottom, re-entered late).

## REJECTED / SKIPPED (with reasons)

- Neely-Rapach-Tu-Zhou (2010/2014) technical-indicator timing — already
  built (strategy_nrtz.py). SKIPPED (duplicate).
- Xu-Li-Singh-Park I-XTSM (2025) — already built (strategy_ixtsm.py).
  SKIPPED (duplicate).
- He-Li-Li "Optimal Time Series Momentum" (UTS QFRC RP353, 2015) —
  optimal rule requires estimating their continuous-time SDDE model's
  parameters; no discrete implementable rule with confidence. Model-free
  takeaway (TSM + fundamentals + vol sizing) duplicates ixtsm/tsmom/
  zakamulin_opt. REJECT (not determinable).
- Gao-Han-Li-Zhou "Intraday Momentum" (JFE 2018) — needs intraday
  (first/last half-hour) data; repo has daily bars only. REJECT (data).
- Huang-Jiang-Tu-Zhou "Investor Sentiment Aligned" (2015) — needs 6
  Baker-Wurgler proxies for the PLS index; sentiment timing already
  covered (sentiment_canary). REJECT (data lift + overlap).
- Deng "Momentum in China" (SSRN 3853288) — momentum+value on CSI300;
  overlaps library's value/momentum combos. REJECT (overlap).
- Tu (2010) regime-switching portfolio — mechanism overlaps
  strategy_verma_hmm.py (HMM market timing). REJECT (overlap).
- Cunha Oliveira et al. "TAA with Macroeconomic Regime Detection"
  (2026) — Oxford/UCLA authors, not a Chinese source; regime TAA
  overlaps existing HMM work. SKIPPED (out of scope).
- 荀玉根 (Xun Yugen, Haitong/国泰海通) strategy framework — 牛熊周期/
  盈利/估值/情绪 is a discretionary analyst framework, no fixed
  systematic rule. REJECT (views-only).
- 华泰 "再论A股择时：多维度融合" (2025) — 4-dimension system but no
  exact combination rule in the public summary; the 2017 report used
  instead (exact rule). SKIPPED (rule not specified).
- ETF拯救世界 (EarlETF) 《指数基金投资指南》 — valuation-based DCA
  (定投) system, no tactical rotation/timing rule. REJECT (not TAA).
- 银行螺丝钉 《指数基金投资从入门到精通》 — valuation DCA +
  盈利收益率, no timing rule. REJECT (not TAA).
- 西西定投 — DCA blogger, no systematic rule. REJECT (not TAA).
- 明汯/九坤/幻方/灵均 (quant funds) — no public systematic timing
  rules found; research notes are proprietary. REJECT (proprietary).
- Chuan Shi (CUHK-Shenzhen) factor-timing lecture notes (SSRN 5264439)
  — educational survey; headline finding is that equal-weighted factors
  beat timing attempts. No implementable rule. REJECT (no rule).

## Validation summary

| file | modes | window | CAGR/Sharpe/MaxDD | vs published |
|---|---|---|---|---|
| strategy_huatai_sync.py | huatai_sync / huatai_sync_spy | 2007-05-30→2026-10-12 | 6.78/0.55/−26.86 (sync) | report 7.32/0.84/−26.62 ✓ mechanism (MaxDD match, ~half EW bench) |
| strategy_cjtu_downside.py | cjtu_downside / cjtu_rvol | 2001-01→2026-09 | 4.28/0.51/−23.99 (DR) | paper +594bp CER on A-shares; ours CER +16bp, R²_OS −0.85% — honest negative MSFE transfer |
| strategy_tango_fundtiming.py | tango_bm/ep/gp/roa | 2017-07-03→2026-10-09 | 6.80/0.32/−45.79 (roa) | paper 34–41%/1.26–1.35 on A-shares; mechanism ✓ (+2–10pp over untimed on all four), levels ✗ (US large-cap value decade) |

All 8 modes: import + from_registry + run smoke-tested. Weights sane
(huatai/cjtu rows sum to 0/1; tango constant +1/−1/0 on synthetic timed
legs per the paper's DIF construction). No lookahead (month-end/June
signals, PIT fundamentals, ≥6m accounting lag, single-shift execution).
No crypto. Real tickers/ETFs only.

## Docs updated
- research/new_algo_hunt/covered_algorithms.txt (+3)
- research/new_algo_hunt/covered_strategy_files.txt (+3 slugs)
- data/paper_algorithm_map.csv (+3 rows, appended surgically)
- This log: research/china_hunt_20261012.md

---

## RE-DISPATCH (Oct 12, 2026, ~12:00 PDT) — second sweep + first-attempt repair

The first attempt had committed 3 strategies but left integration bugs and an
unverified rule transcription. This pass repaired, verified, and extended.
(Coordination note: a concurrent agent's stash/checkout reverted parts of this
work mid-session; all sections below were re-applied and re-verified before
commit. The two new strategy files were unaffected.)

### REPAIRED

**strategy_huatai_sync.py** — two crash bugs fixed:
1. `huatai_sync_spy` KeyError in the canonical runner: `_breadth()` needs all
   10 ETFs but the spy mode declared only `[SPY, BIL]`, so the runner passed a
   2-ticker panel. Fix: both modes declare the full 10-ETF signal universe in
   `self.tickers` (spy mode still trades only SPY/BIL).
2. `compute_valid_start_date` IndexError (both huatai modes + cjtu modes):
   `prices_daily[self.tickers].dropna()` emptied the frame on rows where BIL
   (inception 2007) is NaN. Fix: `ffill().dropna()` + explicit ValueError.
3. `main()` still read the deleted `/tmp/taa_prices_frozen.csv`; now reads
   `data/taa_prices.csv` repo-relative.

**Rule transcription VERIFIED against the actual report.** Fetched the full
PDF text (GitHub mirror of the Huatai report). Report p.24 states exactly:
"假设An为一个指数的对数同比序列 ... 当An > mean(An−1, An−2, An−3)时开仓，
反之平仓" — the implementation matches verbatim. Report claims (1996-2017):
sync 7.32%/0.8359/−26.62% vs EW 4.73%/0.3428/−54.27%; unified SPX 6.61%.

**Data caveat found during verification:** the library's `data/taa_prices.csv`
had EWH/EWU/EWQ/EWA/DIA truncated at 2001-01-17 (bad Yahoo merge while
`run_all_strategies.py` refreshed the cache mid-day Oct 12). With those dead,
breadth never reaches 5 and the strategy degenerates to 100% BIL. Re-ran on a
fresh direct Yahoo pull (Oct 12 2026, /tmp/huatai_etf.csv):
- huatai_sync: 5.75% / 0.50 / −22.13% (risk-on 131/250 months, breadth 0-10)
- huatai_sync_spy: 7.36% / 0.71 / −17.00%
- EW10 same window: 8.74% / 0.43 / −58.36%
Mechanism signature holds (Sharpe 0.50 vs 0.43, MaxDD −22.1% vs −58.4%).
Worst episodes (clean data): Apr 2015–Jan 2016 −22.1% (divergence grind);
Jul 2023–Sep 2024 −14.1% (US-led divergence). Docstring updated with these
numbers + the data caveat; paper map row updated.

**strategy_cjtu_downside.py** — crash fix as above. Re-tested runner-style:
cjtu_downside 4.27%/0.51/−23.99%, cjtu_rvol 4.81%/0.49/−27.69% — matches the
first attempt's numbers (SPY+BIL only; unaffected by the ETF truncation).

**strategy_tango_fundtiming.py** — no changes needed; re-tested OK
(BM 0.45%, EP −2.61%, GP 6.07%, ROA 6.80%, matching first-attempt numbers).

### BUILT (2 files, 6 modes — Chinese retail-quant-community intraday classics)

Neither was in the library (grep: no dualthrust/rbreaker) nor in the first
attempt's rejected list (it never swept the 文华/TB intraday-CTA community).

### 4. strategy_dualthrust.py — Dual Thrust (Chalek; TB/文华 canonical)
- Source: Michael Chalek; canonical Chinese implementation N=4, Ks=Kx=0.5,
  Range=max(HHV(H,4)−LLV(C,4),HHV(C,4)−LLV(L,4)), BuyLine=Open+0.5·Range,
  SellLine=Open−0.5·Range. Popularized in China via 交易开拓者/文华财经
  formula stock and 丁鹏《量化投资—策略与技术》.
- Adaptation (documented): daily-bar close-vs-line trigger at close t
  (proxy for the intraday breakout), position from open t+1 held until the
  opposite trigger (reversal system, no stop — matches the classic's
  character), forward open-to-open returns, OHLC dividend-adjusted.
- LOOKAHEAD BUG CAUGHT PRE-COMMIT: first version used backward
  open-to-open (O_t/O_{t-1}) for the holding day, crediting the pre-entry
  overnight gap — printed Sharpe 3–7. Fixed to forward (O_{t+1}/O_t).
- Modes: dualthrust_spy (LS), dualthrust_spy_lf (long/flat),
  dualthrust_6etf (EW 6-ETF sleeve).
- Ours (1993→2026): LS −6.48%/−0.35/−90.0%; LF +4.30%/0.38/−38.2%;
  6-ETF −1.65%/−0.15/−51.6%.
- Verdict: HONEST NEGATIVE. The long-breakout leg alone has modest positive
  expectancy (+4.30%), but the symmetric short leg bleeds against the equity
  risk premium and the daily-bar proxy fires on noise the intraday classic
  would never enter. The intraday edge does not survive daily-bar transfer.

### 5. strategy_rbreaker.py — R-Breaker six-level trend+reversal
- Source: classic 6-level formulation (pivot=(H+L+C)/3;
  Bbreak=H+2(pivot−L); Ssetup=pivot+(H−L); Senter=2·pivot−L;
  Benter=2·pivot−H; Bsetup=pivot−(H−L); Sbreak=L−2(H−pivot)); Chinese
  futures-community standard (文华财经/海通期货）; formulas verified vs
  community spec. Trend + failed-breakout reversal ("backhand") overlay.
- Adaptation (documented): levels from day t−1, day-t H/L/C tested at
  close t, position from open t+1; reversal evaluated after trend;
  forward open-to-open returns; OHLC dividend-adjusted.
- Modes: rbreaker_spy (full), rbreaker_spy_trend (breakout-only),
  rbreaker_6etf (EW 6-ETF sleeve).
- Ours (1993→2026): full −5.84%/−0.32/−88.4%; trend-only −2.99%/−0.16/−70.0%;
  6-ETF −2.24%/−0.19/−59.5%.
- Verdict: HONEST NEGATIVE. The reversal overlay — the system's signature
  feature — subtracts value at daily scale (trend-only beats full): the
  daily bar cannot distinguish a clean intraday breakout from a trap.

### Validation summary (re-dispatch)

| file | modes | window | CAGR/Sharpe/MaxDD | vs source |
|---|---|---|---|---|
| strategy_huatai_sync.py | huatai_sync / huatai_sync_spy | 2007-05-30→2026-10-12 (fresh Yahoo) | 5.75/0.50/−22.13 (sync) | report 7.32/0.84/−26.62 ✓ mechanism (MaxDD quartered, Sharpe up); rule transcription verified vs report p.24 |
| strategy_dualthrust.py | spy / spy_lf / 6etf | 1993-01-29→2026-10-12 | −6.48/−0.35/−90.0 (LS) | no published figure; honest negative (lookahead bug caught pre-commit) |
| strategy_rbreaker.py | spy / spy_trend / 6etf | 1993-01-29→2026-10-12 | −5.84/−0.32/−88.4 (full) | no published figure; honest negative |

All 14 modes across the 5 files: import + from_registry + run smoke-tested
runner-style. No lookahead (month-end/June/close signals,
single-shift/next-open execution). No crypto. Real tickers/ETFs only.

### Docs updated (re-dispatch)
- research/new_algo_hunt/covered_algorithms.txt (+2)
- research/new_algo_hunt/covered_strategy_files.txt (+2 slugs)
- data/paper_algorithm_map.csv (+2 rows appended; huatai results_comparison
  updated surgically — no csv round-trip)
- docs/PAPER_ALGORITHM_MAP.md (regenerated via data/generate_paper_map_md.py)
- This log: research/china_hunt_20261012.md

### Open data issue (flagged, not fixed — concurrent writers active)
- `data/taa_prices.csv` was mutated repeatedly during this session by the
  concurrently running `run_all_strategies.py`: at one point it contained
  2,375 year-"7676" garbage rows + duplicate 2026-10-12 rows (string index,
  breaking `.to_period()` calls); EWH/EWU/EWQ/EWA/DIA were truncated at
  2001-01-17. Any strategy needing those ETFs on recent data (huatai_sync!)
  silently degenerates. Recommend a clean rebuild of the price cache once
  the runner finishes. A concurrent agent also stashed/reverted parts of
  this work mid-session (stash@{0}); everything was re-applied and
  re-verified before commit — parent should coordinate the shared tree.
