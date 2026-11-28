# RAA Proxy Extension Analysis

**Priority request from Maulin:** Extend RAA (Robust Asset Allocation) further back.

**RAA tickers:** QQQ, IWN, IEF, TLT, GLD (risky) + VWO, BND (canaries)

## Current Binding Constraints

| Ticker | Role | ETF Inception | Binding? |
|--------|------|---------------|----------|
| BND | Canary | 2007-04-03 | 🔴 **Most binding** |
| VWO | Canary | 2005-03-04 | 🟡 2nd |
| GLD | Risky | 2004-11-18 | 🟡 3rd |
| IEF | Risky | 2002-07-22 | — |
| TLT | Risky | 2002-07-26 | — |
| IWN | Risky | 2000-07-24 | — |
| QQQ | Risky | 1999-03-10 | — |

RAA currently starts ~2007 (BND inception).

## Proxy Mapping for RAA

| ETF | ETF Start | Proxy | Proxy Start | Years Gained | Monthly Corr | Status |
|-----|-----------|-------|-------------|--------------|--------------|--------|
| BND | 2007 | VBMFX (Vanguard Total Bond) | 1986-12-11 | **+20** | 0.9842 | ✅ |
| VWO | 2005 | EEM* (iShares MSCI EM) | 2003-04-07 | **+2** | n/a | ⚠️ Minimal |
| GLD | 2004 | — (FRED gold discontinued) | — | 0 | — | ❌ Blocked |
| IEF | 2002 | VBMFX | 1986-12-11 | **+16** | 0.8810 | ✅ |
| TLT | 2002 | VUSTX (Vanguard LT Treasury) | 1986-05-19 | **+16** | 0.9735 | ✅ |
| IWN | 2000 | ^RUT (Russell 2000 index) | 1987-09-10 | **+13** | 0.9850 | ✅ |
| QQQ | 1999 | ^IXIC (Nasdaq Composite) | 1985-01-02 | **+14** | 0.9829 | ✅ |

*EEM itself only goes to 2003. No older EM proxy found on FMP. MSCI EM index data would need another source.

## Key Finding: GLD is the New Binding Constraint

After proxying everything else:
- BND → 1986 ✅
- VWO → 2003 ⚠️ (only +2 years via EEM)
- IEF/TLT → 1986 ✅
- IWN → 1987 ✅
- QQQ → 1985 ✅
- **GLD → 2004 ❌** (no proxy available)

**FRED discontinued both London gold fix series** (GOLDAMGBD228NLBM and GOLDPMGBD228NLBM return HTTP 404 as of 2025-2026). Multiple quant projects have confirmed this. There is no clean FRED spot-gold series anymore.

### Gold proxy alternatives (not yet tested)
1. **World Gold Council** — publishes historical gold prices, but API access unclear
2. **COMEX futures (GC)** — not on FMP
3. **GLD itself from 2004** — accept the constraint
4. **Philadelphia Gold/Silver index (XAU)** — equity proxy, not spot gold

## Maximum Achievable Extension for RAA

| Scenario | Start Date | Years Gained | New Crises Covered |
|----------|------------|--------------|-------------------|
| Current (no proxies) | 2007 | — | GFC, COVID, 2022 |
| With all proxies except GLD | **2004** (GLD binding) | **+3** | Same + a bit more GFC run-up |
| If gold proxy found | **1986** (VBMFX/VUSTX binding) | **+21** | 1987 crash, 1990-91, 1994, 1998, 2000-02 |

## Recommendation

**The gold proxy is the critical path.** Without it, RAA only extends 3 years (2007→2004).

Options for Maulin:
1. **Accept 2004 start** — proxy everything except GLD. Modest gain.
2. **Find gold data elsewhere** — World Gold Council, Quandl/Nasdaq Data Link, or Stooq (stooq.com has free gold spot CSV back to 1968).
3. **Substitute GLD's role** — RAA uses GLD as a "risky" diversifier. Could test whether the strategy works with 4 risky assets (dropping GLD pre-2004), but this changes the strategy.

**Suggested next step:** Try Stooq for free daily gold spot prices (XAUUSD). If that works back to 1968, RAA extends to 1986 — gaining the 1987 crash as a test.
