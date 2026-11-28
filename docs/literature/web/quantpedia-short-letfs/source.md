# Source: Quantpedia — "Shorting Leveraged ETFs: The Role of Borrowing Costs and Rebalancing in Volatility-Decay Strategies"

- **URL:** https://quantpedia.com/shorting-leveraged-etfs-the-role-of-borrowing-costs-and-rebalancing-in-volatility-decay-strategies/
- **Authors:** David Belobrad (Junior Quant Analyst, Quantpedia), Filip Kalus (QuantConnect Code Builder, Quantpedia)
- **Published:** 2026-10-23. **Captured:** 2026-10-23 (page text via read; no PDF capture available in worker environment).
- **Type:** Practitioner research note (blog), free access. Data: QuantConnect, TQQQ + SQQQ, 2015-07-13 → 2026-08-08, plus observed borrow-cost series for both names.

## Claims (verbatim rules)

- Core rule: "weigth of TQQQ: −50%, weigth of SQQQ: −50%"; "The strategy is rebalanced to maintain the intended 50/50 allocation."
- Benchmark (no fees, daily EOD rebalance): total 53.15% / 3.92% p.a. / 5.1% vol / 0.77 Sharpe.
- With borrowing costs (daily EOD): total 25.67% / 2.09% p.a. / 5.1% vol / 0.41 Sharpe.
- Daily, executed 10 min before close: −13.52% total / −1.3% p.a. / −0.57 Sharpe (execution timing flips the sign).
- Weekly (every 5th day, fees), by start weekday: 0.66%/0.11, 1.74%/0.25, 2.87%/0.49, 0.94%/0.16, 0.71%/0.12.
- Tranche 5-day (20%/day): 1.32%/0.28; tranche 10-day: 2.19%/0.34; tranche 20-day: 2.09%/0.23.
- Authors' conclusion: after costs the return is "not sufficient to provide a persistent source of net profitability across ordinary market conditions"; returns concentrated in COVID, Ukraine-war outbreak, Liberation Day.

## References cited in the article

1. Quantpedia strategy "Arbitraging Levered ETFs" (https://quantpedia.com/strategies/arbitraging-levered-etfs)
2. SSRN 4146736 (related leveraged-ETF arbitrage paper)
3. Quantpedia strategy "Volatility Decay and Arbitrage in Leveraged ETFs" (https://quantpedia.com/strategies/volatility-decay-and-arbitrage-in-leveraged-etfs)
4. SSRN 5421274 (related)
5. Valuelytica Substack "Volatility Decay Capturing" (https://valuelytica.substack.com/p/vdc-qqq) — the frictionless version the authors critique

## Replication note (our finding, 2026-10-23)

Weekly and tranche specifications replicate from real ETF data; the headline
daily benchmark does NOT (ours 0.36%/yr / 1.09% vol vs paper 3.92% / 5.1% —
the paper's vol implies a TQQQ/SQQQ daily correlation near −0.82 vs the
observed −0.9994; likely a paper-side backtest artifact). See
`research/sandbox/sandbox_strategy_shortletfdecay.py` (SOURCE section) and
`docs/specs/sandbox_strategy_shortletfdecay.md` §5.
