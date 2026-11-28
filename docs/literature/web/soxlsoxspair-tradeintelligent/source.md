# Member Backtest Request: Timing SOXS

- **URL:** https://tradeintelligent.substack.com/p/member-backtest-request-timing-soxs
- **Authors:** Trade Intelligent
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_soxlsoxspair.py

## What the source claims

- Practitioner: Trade Intelligent (Substack), "Member Backtest Request: Timing SOXS / SOXL Pair Trades" (2026-10-06). - URL: https://tradeintelligent.substack.com/p/member-backtest-request-timing-soxs - Status: RULE REPLICATION of a practitioner's published backtest post (not a peer-reviewed paper). The post is brief; it gives the rule skeleton plus qualitative findings, no per-config CAGR/Sharpe tables, so validation below is qualitative (rank-order checks) plus the one hard number it does publish (open-days for the VIX>=30 gate). - Source rules: Position: short SOXL & SOXS in equal amounts (e.g. $5,000 each). Entry: gated on VIX -- four conditions tested: no VIX filter (trade always on), VIX under 20, VIX 20 or more, VIX 30 or more. Closing: every rebalance closes the trade. Period: Marc

**Note:** Article is paywalled; PDF captures the Trade Setup and Takeaways sections, with the gated Results section behind the paywall.
