# Algorithm Strat — Tax Day Trade (taxday)

**Source:** Moffitt, Steven (2017), "The Tax Day Trade: An Efficient
Market Anomaly" (SSRN), via Quantpedia.
**Implementation:** `research/sandbox/sandbox_strategy_taxday.py`
(sandbox-only; NOT promoted, NOT in the paper map).
**Verdict:** PARTIAL — headline mean replicates (+0.44% vs ~+0.5%);
published figures are secondary summaries (Quantpedia page gated);
edge dead post-2017.

## 1. The bet

Buy the S&P 500 at the close on Tax Day (the federal income-tax
filing deadline) and sell at the close of the next trading day — one
trade a year. Taxpayers rush IRA contributions to the last day;
brokers place many of them the next day, bidding the market up.
The edge exists only since 1980 (ERISA 1974 + Kemp-Roth 1981 made
IRAs broadly available).

## 2. Paper findings (Moffitt 2017, via secondary summaries)

| Fact | Value |
|---|---|
| Average gain per trade, since 1980 | ~+0.5% |
| Wyatt (2017) avg daily gain | +0.66% (20y), +0.30% (10y), +0.23% (5y) |
| Wyatt win probability | 70% (20y), 70% (10y), 80% (5y) |
| April 14–16 window | Also bullish (buy close before, sell close after) |

## 3. Implementation (this build)

- **Universe:** S&P 500 index (^GSPC, `data/GSPC_daily.csv`); SPY
  mode (`data/taa_prices.csv`) as the tradable proxy.
- **Tax Day (federal deadline), computed by rule:** Apr 15, shifted
  for weekends and D.C. Emancipation Day (Apr 16, observed since
  2005): Apr 15 Mon–Thu → Apr 15; Sun → Tue Apr 17; Fri → Mon Apr 18;
  Sat → Tue Apr 18. Pre-2005: weekend Apr 15 → next Monday.
  Exceptions: 2005 → Apr 15 (IRS forgot the Emancipation shift);
  2020 → Jul 15, 2021 → May 17 (COVID extensions).
- **Trade:** held day = first trading day strictly after Tax Day;
  buy at Tax Day's close, sell at the next trading close.
- **Modes:**

| Mode | Series | Trades |
|---|---|---|
| `taxday` | ^GSPC (headline) | 47 (1980–2026) |
| `taxday_spy` | SPY | 34 (1993–2026) |

- **Costs:** none modelled (one round trip a year).

## 4. Validation (paper window 1980–2017; ours vs published)

| Mode | Per-trade mean (ours / paper) | Win (ours / Wyatt) | Ann. mean | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `taxday` | +0.44% / ~+0.5% | 65.8% / 70% | 0.44% | 0.41 | −1.61% |
| `taxday_spy` | +0.40% / ~+0.5% | 60.0% / 70% | 0.37% | 0.31 | −2.01% |

Wyatt splits (headline, ours vs Wyatt): 20y +0.52% vs +0.66%;
10y +0.45% vs +0.30%; 5y +0.36% vs +0.23% (n = 21/11/6 — noise).
Post-2017: mean −0.18%/trade, win 44.4% (n = 9) — the edge is gone.
Full window: mean +0.32%/trade.

## 5. Drawdowns (observed, full window)

- `taxday`: MaxDD −2.45%, peak 2022-04-19 → trough 2025-04-16,
  not yet recovered (three consecutive losing Tax Days
  2023/2024/2025; worst trade 2025-04-16, −2.24%).
- Paper-window MaxDD −1.61% (worst trade 2010-04-16).

## 6. Risks and limits

- One trade a year at ~0.4%: not a strategy, a curiosity for a
  calendar composite. The composite article says its annual
  contribution is "frequently close to zero".
- Edge decayed to negative post-2017; COVID broke the calendar
  itself in 2020–2021.
- Published figures are secondary summaries — Moffitt's paper and
  the Quantpedia page were not directly readable (gated).

## 7. How to run

```bash
python3 research/sandbox/sandbox_strategy_taxday.py
```

Prints the computed Tax Day calendar (spot-check), per-mode
daily-series stats and per-trade stats for the paper window and
the full window, plus Wyatt's 20y/10y/5y splits. Data:
`data/GSPC_daily.csv`, `data/taa_prices.csv`.
