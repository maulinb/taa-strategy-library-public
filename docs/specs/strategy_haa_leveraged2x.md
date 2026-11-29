# HAA Leveraged 2x

- **Signal base:** BestFolio-style HAA Standard G9/T4, unchanged: TIP 13612U canary; top four of SPY, QQQ, IWM, VEA, VWO, VNQ, DBC, IEF and TLT; defensive BIL/IEF.
- **Execution:** replace each eligible 1x holding with its real 2x daily-reset ETF at the same portfolio capital weight.
- **Mappings:** SPY→SSO, QQQ→QLD, IWM→UWM, VEA→EFO, VWO→EET, VNQ→URE, IEF→UST, TLT→UBT. DBC and BIL remain 1x.
- **No synthetic leverage:** use a mapped 2x ETF only when its actual price exists on the decision date; before its inception or when its column is absent, keep that sleeve in the underlying 1x asset. The common start is therefore driven by the underlying HAA signal history, not every leveraged ETF's inception.
- **Timing:** month-end HAA signals; parent Algo execution convention handles the single next-session lag.
- **Status:** code and tests cover both substitutions and fallback when an optional leveraged-price column is absent; CI and performance validation pending. This is not a reproduction of BestFolio's long synthetic history until proxy chains and transaction costs are reconciled.

Source context: BestFolio's HAA page lists the 2x variant and its standard HAA signal rules; its rejection log reports the listed HAA Leveraged (2x) results and notes that the unlevered signal is unchanged. https://bestfolio.app/strategies/haa
