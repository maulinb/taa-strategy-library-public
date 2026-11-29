# HAA Top 3 of 6 (research-only)

BestFolio tested, but did not ship, a variant that selects the three strongest of QQQ, IWM, VEA, VWO, GLD and DBC using HAA's 13612U momentum and TIP canary. The defensive sleeve is the better of BIL/IEF; negative momentum among selected risk assets is redirected to defense by the parent HAA engine.

Two modes are retained:

- **haa_top3_of6:** unlevered 1x.
- **haa_top3_of6_2x:** uses real 2x products where available (QQQ→QLD, IWM→UWM, VEA→EFO, VWO→EET, GLD→UGL). DBC remains 1x because no suitable 2x broad-commodity ETF is available. Defensive BIL/IEF remain unleveraged. This is explicitly a partial-2x implementation, not a synthetic full-2x recreation.

Both modes are research-only. BestFolio's rejection log says the 1x version trailed its live HAA standard and the 2x version failed its comparison with listed HAA 2x and lacked a buyable 2x commodity leg. No performance claims are made for this repository implementation.

Source: BestFolio HAA rejection log, “HAA picking the best 3 of 6 assets, at 1x and 2x”.
