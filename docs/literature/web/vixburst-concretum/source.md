# You Can Trade Almost Like Mulvaney

- **URL:** https://concretumgroup.substack.com/p/you-can-trade-almost-like-mulvaney
- **Authors:** Concretum Group
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_vixburst.py

## What the source claims

- Paper/site: Concretum Group (Substack), "You Can Trade (Almost) Like Mulvaney" (2026-05-02). - URL: https://concretumgroup.substack.com/p/you-can-trade-almost-like-mulvaney - Status: LABELED RECONSTRUCTION (NOT "verified replication"). The article's body is paywalled; only the framework is visible in the fetched text: (1) a VIX-based signal identifies volatility bursts, (2) position sizing exploits prolonged weakness, (3) exit criteria capture rebounds. Reported: 10.8% CAGR net of fees 2007-2026, active only 14% of days. No thresholds are published. - What we implemented: burst signal = VIX close above its trailing 252-day 90th percentile. Position sizing: 50% VIXY when VIX is between its 90th and 95th percentile, 100% VIXY above the 95th ("scale into prolonged weakness"). Exit: VIX belo

**Note:** Article is paywalled; PDF captures only the publicly visible excerpt.
