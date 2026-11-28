# Page copy — "This Blog is Systematic", June 2022 archive

URL: https://qoppac.blogspot.com/2022/06/
Captured 2026-11-24 (page text as rendered). Post: vol targeting vs
"pure" trend following. Systems-definition section preserved in
full; the later leverage/Kelly analysis and result tables are
summarised in brackets. Blog chrome/images omitted.

---

[Intro: vol targeting = adjusting the size of a trade if volatility
changes while holding it. "But we agree that the initial position
should be sized according to the risk when the trade is entered
into."]

** EDIT 29th June - added 3 slower strategies and turnover
statistics **

## The systems

What I'm trying to do here is to isolate the effect of vol
targeting by making the trading systems as close as possible to
each other.

Each of the alternatives will use a single kind of moving average
crossover trading rule(s), but the way they are used will be rather
different:

1. **1E1S 'One entry, one stop'** (binary, no vol targeting). We
   enter a trade with a full sized fixed position when the
   crossover goes long or short, and we exit when we hit a trailing
   stop loss. We reenter the trade when the crossover has changed
   signs. The size of the stop loss is calibrated to match the
   turnover of the entry rule. The stop loss gap remains fixed
   throughout the life of the trade, as does the position size.
   This is basically the *starter system* in chapter six of
   *Leveraged Trading.*

2. **1E1E 'One entry, one exit'** (binary, no vol targeting). We
   enter a trade with a full sized fixed position when the
   crossover goes long or short, and we exit when the crossover has
   changed signs, immediately opening a new position in the
   opposite direction. The position size remains unchanged. This is
   the system in chapter nine of *Leveraged Trading.*

3. **BV 'Binary with vol targeting'** (binary, vol targeting). We
   enter a trade with a full sized position when the crossover goes
   long or short, and we exit when the crossover has changed signs.
   Whilst holding the trade we adjust our positions according to
   changes in volatility, using a buffer to reduce trading costs.

4. **FV 'Forecasts and vol targeting'** (continuous, vol
   targeting). We hold a position that is proportional to a
   forecast of risk adjusted returns (the size of the crossover
   divided by volatility), and is adjusted for current volatility,
   using a buffer to reduce changing costs. This is my standard
   trading model, which is in the final part of *Leveraged Trading*
   and also in *Systematic Trading*.

[Position plots for S&P 500 under each method, all based on the
EWMAC64,256 opening rule. Note: "in October 2021 the 1E1E goes
short because the forecast switches sign, but the 1E1S remains long
as the stop hasn't been hit" — confirming the starter system exits
ONLY on its stop, not on a signal flip.]

I will do this exercise for the following EWMAC trading rules:
EWMAC8,32; EWMAC16,64; EWMAC32,128; EWMAC64,256. I'm excluding the
fastest two rules I trade, since they can't be traded by a lot of
instruments due to excessive costs... If I refer to EWMAC*N*, that's
my shorthand for the rule EWMACN,4N.

I will also look at the joint performance of an equally weighted
system with all of the above (EWMACX). In the case of the joint
performance, I equally weight the individual forecasts, before
forming a combined forecast and then follow the rules above.

For my set of instruments, I will use the *Jumbo portfolio*...
a set of 100 futures markets... For instrument weights, I use the
handcrafted weights for my own trading system...

I ran all these systems with a 20% standard deviation target.
However, because that kind of target only makes sense with the 'FV'
type of strategy (which ends up slightly overshooting, as it
happens), the others are a bit all over the shop.

[Result tables (futures, Jumbo portfolio, 20% vol target):
realised SD — FV ~23%, BV ~17%, 1E1S ~13-14%, 1E1E varies.
Sharpe — ewmacx: FV 1.18, BV 1.15, 1E1S 0.88, 1E1E 0.88.
Costs (%/yr) — ewmacx: FV -1.1, BV -1.0, 1E1S -0.4, 1E1E -0.9.
CAGR at 20% target — ewmacx: FV 25.8, BV 19.7, 1E1S 11.3, 1E1E 19.3.
Conclusion: FV best, BV next, both non-vol-targeted variants worse
on nearly every statistic except costs and skew. Remainder of the
post: leverage/Kelly analysis of optimal vol targets.]
