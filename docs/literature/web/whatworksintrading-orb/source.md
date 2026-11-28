# Source: What Works in Trading (Ney Torres) — "A Bot Seller Showed Me a 106% Equity Curve. I Rebuilt It on Six Years of Real Futures."

- URL: https://whatworksintrading.substack.com/p/a-bot-seller-showed-me-a-106-equity
- Published: 2026-10-24T11:02:25Z
- Captured: 2026-10-24 (text fetch; full-page PDF not capturable from this
  environment)

## Rule as published (incomplete)

Opening range breakout on Nasdaq futures, rules fixed on 2011–2019 data:

1. Mark the high and low of the first five minutes of the session.
2. Trade in the direction of that first five-minute candle when price breaks the
   range, but only if it happens before 9:45.
3. Size every trade so a stop-out costs 1% of the account.
4. Adjust the stop and target to how wide the opening range is vs the normal daily
   range: quiet opens → stop at the other side of the range, target 5x risk;
   normal opens → tighter stop, hold to the close; violent opens → half-size,
   quick target.
5. Flat every night.

NOT disclosed: the quiet/normal/violent width thresholds, the "tighter stop"
value, the "quick target" value.

## Published numbers (author's rebuild, net of commissions + 1 tick slippage/side)

- Seller's advertised window (Aug 2023–May 2026): rebuild 516 trades, 44.77%
  winners, profit factor 1.122 vs bot's 45.16% / 1.177 — "nothing in the
  screenshot suggests a secret ingredient."
- Fill assumptions alone move returns by 12.8pp/yr (generous vs harsh stop fills).
- 166 sessions: Sharpe 2.064; ~1,500 sessions (May 2020–Jun 2026 micro Nasdaq
  futures): "far less" (no headline Sharpe given for the full run).
- 15 years of QQQ: Sharpe 0.772, 11.60%/yr; removing the "violent-open" trades
  lowers OOS Sharpe 0.772 → 0.707 and return 11.60% → 10.32%.

## Disposition

REJECTED 2026-10-24 (practitioner lane): rules incomplete + needs 5-minute bars
(repo has no intraday cache) + the author's own verdict is a debunk, not a
winning strategy. See research/sandbox/REJECTED.md.
