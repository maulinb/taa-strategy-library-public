# Cooper, Gutierrez & Hameed (2004) — "Market States and Momentum"

- Authors: Michael J. Cooper, Roberto C. Gutierrez Jr., Allaudeen Hameed
- Venue: Journal of Finance 59(3), June 2004, 1345–1365. DOI 10.1111/j.1540-6261.2004.00665.x
- Access (2026-10-22, deep paper hunt — backward citation lane; cited by Sepp 2026):
  JF version PAYWALLED. Academia.edu hosts a full-text copy
  (academia.edu/10521566/Market_States_and_Momentum) but serves a login
  wall to programmatic fetch (HTML returned, no PDF). Abstract below is
  the published JF abstract, retrieved verbatim from the academia.edu
  record on 2026-10-22. A qualitative replication report also exists
  (dmurav.com replication series, paper-7df135fca548) confirming the
  Table I signs/significance: UP +1.02%/mo (t=8.23) vs paper +0.93%
  (t=8.41); DOWN −0.18%/mo (t=−0.31) vs paper −0.37% (t=−0.65).
- Rule (verbatim substance): market state at formation month t = UP if
  the CRSP value-weighted market's cumulative return over the prior 36
  months is positive, DOWN if negative. Momentum = Jegadeesh–Titman
  decile sort on past 6-month returns, 6-month holding, overlapping.
- Published headline (1929–1995): mean monthly momentum profit +0.93%
  following UP states vs −0.37% following DOWN states; up-market
  momentum reverses long-run; robust to macro-factor conditioning.

## Abstract (published, verbatim)
"We test overreaction theories of short-run momentum and long-run
reversal in the cross section of stock returns. Momentum profits
depend on the state of the market, as predicted. From 1929 to 1995,
the mean monthly momentum profit following positive market returns is
0.93%, whereas the mean profit following negative market returns is
−0.37%. The up-market momentum reverses in the long-run. Our results
are robust to the conditioning information in macroeconomic factors.
Moreover, we find that macroeconomic factors are unable to explain
momentum profits after simple methodological adjustments to take
account of microstructure concerns."

## Build
research/sandbox/sandbox_strategy_cghstates.py — labeled factor-level
form (French UMD book, FF market, 36-month state gate).
