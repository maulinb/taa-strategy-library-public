# Carrier

- **URL:** https://dualmomentumsystems.com/strategies/carrier
- **Authors:** Dual Momentum Systems
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_dmscarrier.py

## What the source claims

- Paper/site: Dual Momentum Systems (2026), "DMS Carrier" - URL: https://dualmomentumsystems.com/strategies/carrier - Status: verified replication - What we implemented: Risk-off when HY OAS >= 6.5% and not fallen >= 2pp from 6m high; risk-on 50% IWB/20% QQQ/15% DBMF/15% CLSE else 100% IEF; rebalance on regime change/January/10pp drift - Our deviations: HY OAS history merged from Farinelli GitHub (1996-2026) + FRED; real-ticker window constrained by DBMF/CLSE - Validation: Ours: 16.01% CAGR / 1.10 Sharpe / -17.19% MaxDD (2022-03-01 to 2026-10-09, no risk-off months in window) vs DMS 13.7% / -16.1% (1997-2026, proxy histories); signal validated: 16.2% risk-off months vs DMS ~16% Created on Oct 9 2026 @author: maulin DMS CARRIER — Randy Harris / Dual Momentum Systems ------------------------
