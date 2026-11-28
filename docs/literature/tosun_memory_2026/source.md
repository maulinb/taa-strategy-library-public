# Memory and the cross-section of stock returns — Tosun (2026)

- Author: Aynur Dilan Tosun (2026), International Review of Financial Analysis, DOI 10.1016/j.irfa.2026.105256; SSRN 5487988 (61 pp., open access).
- Full text obtained 2026-10-27 (SSRN PDF, cookie-jar Delivery.cfm fetch): `tosun_memory_2026.pdf`. Rule and headlines verified from the full text.
- Definitions (verified, §2): experience vector e = (monthly ret, monthly sd of daily returns, monthly abnormal volume = monthly volume / mean of prior 12 months); cue κ_t = current month's values; similarity S = exp(−Euclidean distance) over the prior 180 months; weight w = S/ΣS; MEM = Σ w × ret_{t−τ+1}. MEM1 (ret only), MEM2 (sdret), MEM3 (abvol), MEM4 (all three, each normalized to mean 0 / sd 1 within each 180-month window). Decile sorts; hypothesis: high-MEM stocks are overvalued and earn lower next-month returns.

## Headlines (paper, CRSP Jul 1963–Dec 2024, EW deciles, Table 3)

- MEM1 H−L: −0.54%/mo (t=−4.15), FF6 alpha −0.53% (t=−4.71). MEM2: −0.56% (t=−4.27), FF6 alpha −0.57%. MEM3: −0.44% (t=−3.77). MEM4: −0.28% (t=−2.41). (Long low-MEM / short high-MEM earns the mirror image, +0.54%/mo for MEM1.) VW weaker; effect concentrated in small caps.

## Status: NOT BUILT — DATA-BLOCKED (2026-10-27, Scout C)

- The measure is DEFINED on a 180-month (15-year) lookback with per-180-month normalization. The repo's S&P 500 panel starts Jan 2015 (~129 months) — the first faithful MEM month would be Jan 2030. A shortened lookback (e.g. 60 months) would change the construct materially (memory depth is the point of the paper) and would not test the paper's claim. Revisit only if a CRSP-length (15y+) PIT panel is vendored. PDF kept here for that future build.
