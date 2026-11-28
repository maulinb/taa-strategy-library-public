# AlphaPilot — Mega-Cap Risk-On

- **URL:** https://dev.alphapilot.tech/playbooks/mega-cap-risk-on-off-three-trend-votes-190-in-backtest-f15641
- **Captured:** 2026-11-24 (page fetched live; full text in `page-text.md`; full-page PDF in `paper-page.pdf`, rendered from the fetched text)
- **Author:** an AlphaPilot user (practitioner strategy page)
- **Published:** 2026-11-18T11:34:13Z
- **Note on the host:** the page lives on the `dev.alphapilot.tech` staging subdomain — no canonical `www.alphapilot.tech` copy of this playbook was found at capture time. The rule below is transcribed from the dev page, including its formula.

## The rule (exact, as published)

Seven Mag7 stocks (AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA), traded as USDC-settled perpetuals; daily bars Jan 2021–Nov 2026.

1. **Build the basket.** Average the seven daily returns each day and compound them into one index level: `L_t = prod(1 + (1/7) * sum_i r_{i,s})`.
2. **Vote.** Compare today's L with its own 20-, 50- and 100-day averages. Each average L sits above counts as one vote.
3. **Size.** Exposure = votes/3 (100% / 66.7% / 33.3% / 0%), split equally across the seven stocks; the rest stays in cash. Long only, no leverage.
4. **Repeat daily.** Positions reset to target weights each day; never short.

Warmup: the page says the strategy "needs 105 days of history before its first vote, so it held no positions for the first few months of 2021" and "2021 counts from April, when trading began".

## Published results (Jan 2021 → Nov 17, 2026, $10,000 start)

| | |
|---|---|
| Total return | +191.65% ($10k → ~$29,170) |
| Annual return | +19.99% |
| Sharpe | 1.15 |
| Max drawdown | −23.71% (2022 tech bear market) |
| Average exposure | 61% |
| Benchmark (eq-weight Mag7 B&H) | +256.6% (~24%/yr) |
| Costs | 6,381 trades at 0.03% friction; fees took 7.0% of starting capital |
| Funding | none recorded on the perps |

Calendar years: 2023 +82% (best year); 2022 −19.7% (only losing year); best month Jan 2023 +19.0%; only one month lost more than 5% (Jun 2022, −7.3%); Mar 2026 ended exactly 0.0% (fully in cash after a −5.6% start to the year).

## Library build

`sandbox_strategy_megacapriskon.py` (2026-11-24 sweep). Ours, repo panel, stocks on adjusted closes, next-close execution, 0.03% turnover friction: +204.8% / 20.96%/yr / Sharpe 1.18 / MaxDD −27.00% vs published +191.65% / 19.99% / 1.15 / −23.71%. Benchmark eq-weight Mag7 B&H +261.8% vs +256.6%. Verdict VALIDATED, HOLD. Open gap (documented, not tuned): Jan 2023 ours +11.5% vs page +19.0%. See the strategy file's SOURCE section for the labeled deviations (execution convention unstated on the page; stocks not perps; warmup reconciliation).
