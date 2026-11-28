# Mutual-Fund Proxies for ETF Tickers

Standing resource for extending strategy histories before an ETF existed.
When an ETF's history is too short for a strategy's warmup, substitute the
proxy for the pre-ETF period (splice: proxy before ETF inception, ETF after).

**All "earliest" dates below were VERIFIED by downloading actual daily data**
via the repo's own Yahoo path (`data_loader._yf_close`) on 2026-10-18 —
they are the first date with real data, NOT the fund's advertised inception.

## PAA's 14 tickers (priority)

| ETF | Proxy | Earliest verified | Note |
|-----|-------|-------------------|------|
| SPY | VFINX (Vanguard 500 Index) | 1980-01-02 | S&P 500 — near-identical |
| QQQ | VIGRX (Vanguard Growth Index) | 1992-10-30 | Large-cap growth; closest old Vanguard fund (QQQ is Nasdaq-100) |
| IWM | NAESX (Vanguard Small-Cap Index) | 1980-01-02 | Small-cap blend |
| VGK | VEURX (Vanguard European Stock Index) | 1990-06-18 | Europe; VGK tracks FTSE Europe |
| EWJ | PRJPX (T. Rowe Price Japan) | 1991-12-27 | Japan; **active** fund, not an index tracker |
| EEM | VEIEX (Vanguard Emerging Markets Stock Index) | 1994-05-04 | Emerging markets |
| VNQ | VGSIX (Vanguard REIT Index) | 1996-05-13 | US REITs |
| DBC | PCRIX (PIMCO CommodityRealReturn Strategy) | 2002-07-01 | Same DJ-UBS commodity index family; TIPS-collateralized total return (not spot) |
| GLD | *no mutual fund exists* | — | FRED GOLDAMO **retired** (404 on all gold fixing IDs, verified 2026-10-18). Fallbacks: Yahoo `GC=F` (verified back to 2000-08-30, but 3 month-end prints missing 2002–2004 — fill or avoid); World Gold Council daily LBMA series (1978+, manual download) |
| HYG | VWEHX (Vanguard High-Yield Corporate) | 1980-01-02 | High-yield corporate |
| LQD | VWESX (Vanguard Long-Term Investment-Grade) | 1980-01-02 | **Duration mismatch**: VWESX ~13y vs LQD ~8y (7–10y bucket) |
| TLT | VUSTX (Vanguard Long-Term Treasury) | 1986-05-19 | Long-term Treasury |
| IEF | VFITX (Vanguard Intermediate-Term Treasury) | 1991-10-28 | 7–10y Treasury |
| BIL | VFISX (Vanguard Short-Term Treasury) | 1991-10-28 | **Duration mismatch**: VFISX 1–5y vs BIL 1–3mo bills; already the codebase's `SAFE_ASSET` |

## PAA: how far back with proxies

Derived 2026-10-18 by running `PAABreadth._compute_monthly_weights`
(the strategy's own code, not a reimplementation) on the proxy panel:

- **Binding constraint: PCRIX (→ DBC), first data 2002-07-01.** Every other
  PAA ticker has an older proxy.
- First all-valid risk month-end: **2002-07-31**.
- PAA's 13-month SMA needs 13 consecutive valid month-ends →
  **first live month-end: 2003-07-31**.
- Today (ETFs only): first live **2008-04-30**. Proxies buy
  **~4 years 9 months** of extra history.
- Caveat: with Yahoo `GC=F` used as-is for gold, its 3 missing month-end
  prints (2002-11, 2003-11, 2004-12) push first-live to 2006-01-31. With
  clean gold data (WGC daily), it's 2003-07-31.
- The legacy 8-ticker `PAA_UNIVERSE` class (VTI/EFA/VEIEX/VNQ/DBC/GLD/TLT/IEF):
  same PCRIX binding → same ~2003-07-31 first-live (EFA's own ETF starts
  2001-08-27, earlier than PCRIX, so no EFA proxy is needed to reach this).

## Other verified proxies (non-PAA)

| ETF | Proxy | Earliest verified | Note |
|-----|-------|-------------------|------|
| VTI | VTSMX (Vanguard Total Stock Market Index) | 1992-04-27 | Total US market — near-identical |

## Maintenance

Re-verify with `data_loader._yf_close` if a proxy is ever swapped.
Record the download date alongside any new entry. Ticker symbols of
dead funds can disappear from Yahoo without notice — a failed download
means find a new proxy, never silently splice.
