# HAA SmartLeverage 1.5x

- **Signal base:** BestFolio-style HAA Standard G9/T4: SPY, QQQ, IWM, VEA, VWO, VNQ, DBC, IEF, TLT; TIP canary; defensive BIL/IEF.
- **Execution overlay:** 1.5x requested exposure, fully funded with ETF capital weights totaling 100%.
- **Priority:** use available 2x funds first, largest target exposure first; use 3x funds only after 2x capacity is exhausted. A partially upgraded position is split between its 1x and leveraged ETF.
- **Cash:** BIL is never leveraged. If a portfolio is too cash-heavy or has too few leverable holdings, the requested dial is capped at the maximum fully fundable exposure.
- **Mappings:** SPY/SSO/UPRO; QQQ/QLD/TQQQ; IWM/UWM/TNA; VEA/EFO; VWO/EET; VNQ/URE; IEF/UST; TLT/UBT/TMF. DBC and BIL remain 1x.
- **Timing:** HAA month-end signal and following-session execution follow the parent Algo convention. This module does not introduce an extra shift.
- **History:** real ETF prices only; no synthetic pre-inception leverage chain. Because the execution panel includes leveraged products, its usable history starts later than the signal-only HAA base.
- **Status:** implementation added; CI and return-series validation pending. Do not compare its CAGR to BestFolio until the same data window, daily drawdown basis, and costs are aligned.

## Methodology source

BestFolio describes SmartLeverage as a fractional 1x–3x overlay that multiplies each base weight by the leverage dial, upgrades the largest positions to 2x first, and escalates to 3x only when necessary. Cash remains in 1x funds. See https://bestfolio.app/methodology#variants-smartleverage.
