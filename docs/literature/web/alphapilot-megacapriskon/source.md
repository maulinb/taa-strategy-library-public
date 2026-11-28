# AlphaPilot Mega-Cap Risk-On — source record

- **Page:** https://dev.alphapilot.tech/playbooks/mega-cap-risk-on-off-three-trend-votes-190-in-backtest-f15641
- **Title:** "Mega-Cap Risk-On: A Three-Vote Trend Filter on the Magnificent 7"
- **Published:** 2026-11-18 (page metadata: 2026-11-18T11:34:13Z)
- **Captured:** 2026-11-24 (full page text fetched live on promotion day;
  page copy in `page-text.md` in this folder; no PDF — practitioner web
  source). NOTE: the page lives on the dev.alphapilot.tech staging
  subdomain — no canonical www.alphapilot.tech copy of this playbook
  was found at sweep time.
- **Author:** AlphaPilot user-contributed playbook (practitioner source,
  labeled reconstruction)

## Rules as published (frozen)

- Universe (7 stocks): AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA.
  Long-only, daily bars, 1x leverage. The page trades USDC-settled
  perpetual contracts on the seven stocks; our build trades the
  underlying stocks on adjusted closes (funding recorded as zero on
  the page, so no funding term is modelled).
- Every daily close, four steps:
  1. Build the basket index L = compounded mean daily return of the
     seven stocks: L_t = prod(1 + (1/7) * sum_i r_{i,s}) over s <= t.
  2. Vote: compare today's L with its own 20-, 50- and 100-day
     averages. Each average L sits above counts as one vote.
  3. Size: exposure = votes/3 (100% / 66.7% / 33.3% / 0%), split
     equally across the seven stocks; remainder cash.
  4. Repeat daily: each day the strategy resets positions to their
     target weights. It never goes short.
- Warmup: the page says the strategy "needs 105 days of history
  before its first vote, so it held no positions for the first few
  months of 2021" and "2021 counts from April, when trading began".

## Published numbers (author's backtest, Jan 2021 → Nov 17, 2026)

- $10,000 → ~$29,170 (+191.65% total, +19.99%/yr)
- Sharpe 1.15; MaxDD −23.71% (2022 tech bear)
- Average exposure 61%
- Benchmark (equal-weight Mag7 buy-and-hold) +256.6% (~24%/yr)
- Costs: 6,381 trades at 0.03% friction each; fees took 7.0% of
  starting capital
- Calendar years all positive except 2022 (strategy −19.7% in 2022;
  2023 +82%). Best month Jan 2023 +19.0%; only one month lost more
  than 5% (Jun 2022, −7.3%); Mar 2026 ended exactly 0.0% (fully in
  cash after a −5.6% start to the year).

## Author's own caveats (quoted in the dossier)

- Lag: moving averages react late; Jan–Mar 2025 lost 9.6% in total;
  Jul 2022 bear-market rally (+10.6%) pulled the votes back in before
  the next leg down.
- Missed upside: being out of the market part of the time cost about
  65 points of total return against the buy-and-hold benchmark.
- Turnover: resetting all seven positions to equal weight every day
  produced 6,381 trades and a 7% fee drag — "the easiest problem to
  fix."
- Funding: the backtest recorded no funding payments on the perps. A
  live account could pay or receive funding.

## Our replication (root file, 2026-11-24; see strategy_megacapriskon.py)

- Published window Jan 2021 → Nov 17, 2026 (next-close execution,
  0.03% turnover friction via declared res.fee): +215.0% total /
  21.64%/yr / Sharpe 1.21 / MaxDD −26.18%; avg exposure 63.5%;
  benchmark +261.8% / 24.55%/yr. Yearly: 2022 −20.2% vs −19.7%;
  2023 +70.6% vs +82%; 2024 +45.4%; 2025 +20.5%; 2026 +3.1%.
- KNOWN DISCREPANCIES (annotated in the docstring, spec, and
  paper-map row): MaxDD −26.18% vs −23.71% (drawdown spans the 2022
  bear plus the slow one-vote re-entry); Jan 2023 +11.5% vs +19.0%
  (re-entry speed — engine detail unrecoverable from the page);
  2023 +70.6% vs +82% (same cause); total/CAGR run HIGHER than
  published (+215.0% vs +191.65%; the page's 7.0% cost model cannot
  be reconciled from its text alone); trails its own benchmark by
  design (cash at 0% yield); no drawdown control beyond the vote
  filter.
- SANDBOX FRICTION BUG (promotion finding): the sandbox's quoted
  +204.8% / 20.96% / 1.18 / −27.00% rested on a turnover
  normalization that charged phantom (1 − exposure) turnover on
  every partial-exposure day (6.16% friction vs 2.80% true). The
  root file's corrected figures above supersede it; no tuning was
  done (the correction moves the total further from published).
- Same-day execution sensitivity HELD in the sandbox (NOT promoted):
  67.81%/yr / Sharpe 3.08 — an impossible number proving the page
  does not use same-day execution.
