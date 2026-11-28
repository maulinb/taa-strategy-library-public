# Page copy — "This Blog is Systematic", December 2020 archive

URL: https://qoppac.blogspot.com/2020/12/
Captured 2026-11-24 (page text as rendered). This post specifies the
Starter System from *Leveraged Trading* ch. 6 in prose and in
published pysystemtrade code. Blog chrome/images omitted; post text
and code preserved.

---

As most of you know I have a regular(ish) gig talking on the Top
Traders Unplugged systematic investor podcast... [intro: debate with
Moritz Seibert about dynamic stop losses and dynamic vol control]

## Discrete and continuous trading systems

Before we start, I need to make one thing clear. There is one
significant characteristic of all trading systems: they are either
discrete or continuous. A discrete trading system works like this:

1. Something happens ('entry rule')
2. We open a trade
3. (Optionally) we make adjustments to the trade
4. Something else happens ('exit rule'). A common exit rule is a
   stop loss.
5. We close the trade

That's probably 99.9% of retail trading systems right there. Most
of you will recognise this as the 'Starter System' from my third
book, 'Leveraged Trading'.

What I actually use is a continuous system:

1. We calculate an optimal position that we want to take
2. We compare it to the position we currently have
3. We adjust to get to our optimal position by trading

There are no 'trades' here, just positions that vary in size. This
is the system described in part four of 'Leveraged Trading', and
it's also the 'Staunch Systems Trader' from my first book,
'Systematic Trading'.

... for a like for like comparison, we're going to have to use a
discrete benchmark system, and it won't be an astonishing surprise
to hear I will be using the **starter system** from 'Leveraged
Trading'. Briefly, the starter system uses a 16,64 moving average
to open positions, and a 0.5x annual standard deviation stop loss
to close them. So it doesn't do dynamic vol control (not because
that's optimal, but because it's simpler and the starter system has
to be as simple as possible), but it also has fixed stops: no
dynamic stop loss either.

If you are too cheap to buy my books, then I describe the important
elements of that system in the series of posts that begins here.

We can consider four variations of the Starter System:

- No dynamic vol control, no dynamic stop loss: Simple starter
  system as presented in the book Leveraged Trading
- Dynamic vol control, no dynamic stop loss: My preference
- No dynamic vol control, dynamic stop loss ('position breathing'):
  'purest' form of trend following
- Dynamic vol control, dynamic stop loss: 'double dynamic'

## Code for the starter system

To implement the starter system (all code can be found in this
gist) using pysystemtrade we do the following:

- use a single MAV rule with a binary forecast
- replace the positionSize stage with something that:
  - calculates a 'preliminary position' which is just the binary
    position scaled for vol
  - adjusts this preliminary position using the function stoploss
    to create discrete trades

```python
def stoploss(price, vol, raw_position, dynamic_vol=False, dynamic_SL=False):
    """
    assert all(vol.index == price.index)
    assert all(price.index == raw_position.index)
    # assume all lined up
    simple_system_position = simpleSysystemPosition(
        dynamic_vol=dynamic_vol, dynamic_SL=dynamic_SL)
    new_position_list = []
    for iday in range(len(price)):
        current_price = price[iday]
        current_vol = vol[iday]
        if simple_system_position.no_current_position:
            # no position, check for signal
            original_position_now = raw_position[iday]
            new_position = simple_system_position.no_position_check_for_trade(
                original_position_now, current_price, current_vol)
        else:
            new_position = simple_system_position.position_on_check_for_close(
                current_price, current_vol)
            new_position_list.append(new_position)
    new_position_df = pd.DataFrame(new_position_list, raw_position.index)
    return new_position_df
```

'raw_position' is the position we'd have if we were trading
continuously. It's the position that will be taken when a new trade
is opened.

Let's have a look at the workhorse class simpleSysystemPosition.
If we haven't got a trade, we run this logic. Remember
'original position_now' is the unfiltered position; basically the
sign of the forecast multiplied by a precalculated position size:

```python
def no_position_check_for_trade(self, original_position_now, current_price, current_vol):
    assert self.no_current_position
    if np.isnan(original_position_now):
        # no signal
        return 0.0
    if original_position_now == 0.0:
        return 0.0
    # potentially going long / short
    # check last position to avoid whipsaw
    if self.previous_position != 0.0:
         # same way round avoid whipsaw
        if sign(original_position_now) == sign(self.previous_position):
            return 0.0
    self.initialise_trade(original_position_now, current_price, current_vol)
    return original_position_now
```

The only point of interest is that we don't put a trade on if our
previous trade was in the same direction. This is discussed in
Leveraged Trading.

What if we have a position on already?

```python
def position_on_check_for_close(self, current_price, current_vol):
    assert not self.no_current_position
    self.update_price_series(current_price)
    new_position = self.vol_adjusted_position(current_vol)
    time_to_close_trade = self.check_if_hit_stoploss(current_vol)
    if time_to_close_trade:
        self.close_trade()
    return new_position
```

```python
def check_if_hit_stoploss(self, current_vol):
    stoploss_gap = self.stoploss_gap(current_vol)
    sign_position = sign(self.current_position)
    if sign_position == 1:
        # long
        time_to_close_trade = self.check_if_long_stop_hit(stoploss_gap)
    else:
        # short
        time_to_close_trade = self.check_if_short_stop_hit(stoploss_gap)
    return time_to_close_trade

def check_if_long_stop_hit(self, stoploss_gap):
    threshold = self.hwm - stoploss_gap
    time_to_close_trade = self.current_price < threshold
    return time_to_close_trade

def check_if_short_stop_hit(self, stoploss_gap):
    threshold = self.hwm + stoploss_gap
    time_to_close_trade = self.current_price > threshold
    return time_to_close_trade
```

## Dynamic vol control

So what is 'dynamic vol control'? Basically it's adjusting open
positions as vol changes. (I'm assuming that we always set our
initial position according to the vol when the trade is opened...)

Note, and this is **really important**, if you're going to adjust
your vol you **must** also adjust your stop loss. Since I set stop
loss initially at 0.5x annual standard deviation, if vol doubles
then the stop loss gap will double (get wider), if it halves then
the gap will also half (get tighter).

```python
def vol_adjusted_position(self, current_vol):
    initial_position = self.initial_position
    if self.dynamic_vol:
        vol_adjusted_position = (self.initial_vol / current_vol) * initial_position
        return vol_adjusted_position
    else:
        return initial_position

def stoploss_gap(self, current_vol):
    xfactor = self.Xfactor
    if self.dynamic_vol:
        vol = current_vol
    else:
        vol = self.initial_vol
    stoploss_gap = vol * xfactor
    return stoploss_gap
```

*Xfactor* will be 8 here, because we use a 0.5x annual standard
deviation stop loss to close positions and vol here is daily, so
the multiple becomes 16 (square root of 256 ~ approx # of trading
days per year) multiplied by 0.5 = 8.

## Dynamically adjusting stop loss for p&l

[Dynamic-SL variant: X-factor rises from a minimum of 2 at entry /
when losing to a maximum of 8 as vol-normalised trade profit rises
to 8 units; Carver notes he has not fitted this. The simple starter
system uses the fixed X-factor of 8. Code for `dynamic_xfactor`
with MINIMUM_XFACTOR = 2.0, MAXIMUM_XFACTOR = 8.0,
PANDL_UPPER_CUTOFF = 8.0, PANDL_LOWER_CUTOFF = 0.0 omitted here —
not used in the simple system.]

## Evaluating the results / Results / Summary

[Post evaluates Sharpe and skew of the four variants on futures
data, gross of costs, statistics averaged across instruments with
equal weights. Headline: dynamic vol control adds Sharpe to the
starter system (instrument SR: neither 0.19, dynamic vol 0.25,
dynamic SL 0.05, both 0.07); dynamic stop loss increases trade-p&l
skew but drastically reduces SR. Full tables in the original post.]
