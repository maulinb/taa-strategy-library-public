# Algorithm Strat: Low-P/E Trending Value — QuanterLab / Girgin (Oct 2026) (trendingvalue_lowpe)

Source: QuanterLab Research, Serhat Girgin, "O'Shaughnessy's Trending Value Taken Apart: Twenty Years on the S&P 500 as It Stood" (Oct 2026), https://quanterlab.com/research/o-shaughnessy-s-trending-value-taken-apart-twenty-years-on-the-s-p-500-as-it. Underlying rule: O'Shaughnessy, J.P. (2011), *What Works on Wall Street*, 4th ed., Ch. 27 (Trending Value).
Literature: QuanterLab web source (no PDF — practitioner web page; rule verified from the live page Oct 28, 2026).
Build: `research/sandbox/sandbox_strategy_trendingvalue_lowpe.py`.
Status: sandbox only. LABELED RECONSTRUCTION (PIT S&P 500, 2016–2025 windows, price-only; paper is 2006–2025 with dividends), verdict PARTIAL — the mechanism replicates (yearly signs, vol, MaxDD, full-TV cross-check vs root tv_25) but the paper's headline ordering does not replicate on our window: low-P/E trails full TV and the EW benchmark, and trend-only leads all three arms.

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (FMP daily OHLCV, 2015-01-02 → 2026-10-09, 786 tickers; split-adjusted, price-only closes — no dividends).
- `data/membership/sp500.csv` (PIT S&P 500 add/remove dates, FMP change-log).
- `data/fundamentals_pit_q.csv` (PIT statements; NO dividend field — the paper's dividend-yield measure is omitted from the full-TV composite). Panels are built in-memory at the January anchors from `stock_pit.load_symbol_quarters()` + `_quarterly_series` (latest statement with `acceptedDate <= anchor`); the shared `data/stock_pit_panels.pkl` cache is deliberately NOT touched.
- No dividends anywhere: every arm and the benchmark are price-only. This understates returns vs the paper by roughly the picks' dividend yield (~2–3pp/yr for low-P/E names, ~2pp/yr for the index).

## Universe

- Per one-year window, the universe is the S&P 500 **as it stood on the first trading day of January** (PIT membership), fixed for the window — members removed mid-year stay tradeable ("members included whatever became of them later"). A member counts only when the vendor has its prices and the needed fundamentals.
- Coverage in our build: 415 members priced in 2016, rising to 499 in 2025; P/E-eligible 383 → 474. All 25 picks bought every year (paper's vendor could not buy some picks until 2019 — as few as 17/25 for Trending Value, 15/25 for low-P/E).
- Windows: headline 2016–2025 (10 full years). The PIT fundamentals panel starts 2016 and the price panel starts 2015-01-02, so 2016 is the first anchor with 6-month momentum history; 2006–2015 incl. the GFC are NOT covered. 2026 is partial (panel ends 2026-10-09) and excluded.
- Cadence is ANNUAL January, not month-end — the paper's design, not the repo's usual monthly cadence.

## Signals (annual; selection at the anchor close, execution AT the anchor close)

- Market cap at anchor T: PIT diluted shares (latest statement with `acceptedDate <= T`) × close(T).
- Value measures (all PIT, TTM where applicable): P/E = mcap / TTM net income; P/B = mcap / latest equity; P/S = mcap / TTM revenue; EV/EBITDA = (mcap + debt − cash) / TTM EBITDA; FCF yield = TTM (operating cash flow − capex) / mcap.
- Momentum: 6-month price change, LATEST MONTH INCLUDED (J-0): close(T) / close(last trading day ≤ T − 6 calendar months) − 1. (The root `strategy_trending_value.py` instead uses a 1-month skip and monthly rebalancing — a different rule; see cross-check below.)
- Low-P/E arm: lowest P/E decile among members with TTM net income > 0 (loss-makers excluded outright), then top 25 by 6-month momentum.
- Full-TV arm: six-measure composite with FIVE measures (dividend yield unavailable): per-measure cross-sectional z-score, winsorized 1%/99%, equal weight; a negative multiple (loss, negative book, negative EBITDA) ranks as most expensive on that measure; a name needs ≥ 3 valid metrics to enter; cheapest decile, then top 25 by 6-month momentum.
- Trend-only arm: top 25 by 6-month momentum across the whole index, no value screen.
- A name that stops trading mid-year marks flat at its last close and is sold there. Fewer than 10 names would exclude the window (never triggered: 25/25/25 every year).

## Modes (one row per mode; modes are never collapsed)

| Mode | Value screen | Trend leg | Picks/yr |
|---|---|---|---|
| `lowpe_trend` | Lowest P/E decile (loss-makers excluded) | Top 25 by 6m momentum (J-0) | 25 |
| `trend_only` | None (whole index) | Top 25 by 6m momentum (J-0) | 25 |
| `full_tv` | Cheapest decile by 5-of-6-measure z-composite (no dividend yield) | Top 25 by 6m momentum (J-0) | 25 |

## Portfolio construction (the book)

- Equal weight, bought at the anchor close, held to the year's last close. No rebalancing inside the year.
- Costs: 10bp paid on each purchase and each sale (paper's cost; applied as a (1 − 0.001) factor at entry and at exit).
- Yearly returns are self-contained and compound like the paper's; the chained equity compounds the 10 yearly growths.
- Benchmark: equal-weight PIT S&P 500, price-only, no costs, same windows (the paper's yardstick is RSP with dividends — ours is ~2pp/yr lower by construction).
- Cash earns nothing; dividends excluded (price-only, like the whole build).

## Validation (2026-10-28, PIT S&P 500, 2016–2025)

CAGR / pooled Sharpe (pooled over daily returns of all windows, RF = 0) / MaxDD / vol on the chained yearly windows, 10bp/side. Paper figures are 2006–2025 with dividends.

| Mode | Ours | Paper |
|---|---|---|
| lowpe_trend | 8.34% / 0.462 / −53.61% / 23.23% | 11.1% / 0.57 / −54% / 23.3% |
| trend_only | 13.48% / 0.663 / −34.71% / 23.23% | 9.1% / 0.47 / −67% / 25.1% |
| full_tv | 9.24% / 0.512 / −51.37% / 22.09% | 8.8% / 0.49 / −57% / 22.7% |
| EW S&P 500 (price-only, no costs) | 10.16% / 0.627 / −39.12% / 18.12% | RSP with dividends 9.5% / 0.54 / −61% / 20.7% |

- Yearly return signs match the paper in 10/10 years (lowpe), 10/10 (trend-only), 9/10 (full_tv; 2022 only: ours −1.4% vs paper +14.7%). Vol matches within ~1pp in every arm; MaxDD matches within ~6pp for the two value arms.
- Ordering does NOT replicate: paper has low-P/E > trend-only > full TV and low-P/E > EW; ours has trend-only (13.48%) > EW (10.16%) > full TV (9.24%) > low-P/E (8.34%). Low-P/E led full TV in only 5 of 10 windows (mean window gap −0.71pp) vs the paper's 15 of 20 (+2.43pp).
- Largest single-year divergences: 2024 (lowpe −11.7pp, trend-only −11.3pp, full_tv −14.0pp vs paper) and 2025 (lowpe −11.6pp, full_tv −11.9pp) — too large for dividends alone; prime suspect is vendor earnings data driving different 25-name picks. The paper does not republish holdings, so this cannot be verified, only flagged. Picks were sanity-checked (2024: banks/energy/homebuilders; 2025: autos/airlines/insurers — plausibly cheap + trending names).
- Cross-check vs root `tv_25` (9.18% / 0.49 / −55.85%, monthly, next-open, 2bps, skip-1m momentum, Aug 2016–Oct 2026): full_tv 9.24% / 0.512 / −51.37% — CAGR within 0.06pp, Sharpe within 0.02, MaxDD within 4.5pp. ROUGH MATCH; differences are cadence/window, not a coding error.

## Drawdowns (ours, 2016–2025 chained windows)

- lowpe_trend worst: peak 2018-01-26 → trough 2020-03-23, −53.61%, recovery 2021-02-23 (2018 value grind + COVID crash leg). Second: 2024-11-25 → 2025-04-08, −23.44%, recovery 2025-12-11 (tariff shock V). Third: 2022-03-25 → 2022-09-26, −22.80%, recovery 2023-12-14.
- trend_only worst: peak 2020-01-23 → trough 2020-03-23, −34.71%, recovery 2020-07-22. Second: 2021-11-08 → 2022-10-14, −29.16%, recovery 2024-03-28 (momentum-crash shape, ~17 months).
- full_tv worst: peak 2019-12-26 → trough 2020-03-23, −51.37%, recovery 2021-02-08.
- The value arms' MaxDDs land close to the paper's despite excluding the GFC (2018 grind + COVID ≈ the paper's 2008 fall in depth); trend-only's much shallower MaxDD is a window artefact (the paper's −67% is the 2008 momentum crash).

## Verdict and promotion

- Verdict: PARTIAL — mechanism replicates, headline ordering does not on our window.
- Promotion: HOLD in sandbox. The full-TV arm is a near-duplicate of root `strategy_trending_value.py` (already in the library as monthly `tv_25`/`tv_50`), and the headline low-P/E arm underperforms both the EW benchmark and trend-only in 2016–2025. No REJECTED.md row: this is a partial replication, not a failed build — the rule is implemented faithfully and the full-TV arm cross-validates against the root. Revisit if a dividend-inclusive price series becomes available (the missing ~2–3pp/yr of value-name dividends is the largest known confound) or if Maulin wants the low-P/E arm kept as a documented variant.
