# Triple RSI: 90% Claimed, 89.9% on SPY. Before 1993: 70.6% and No Gain. | Nullius Research

Captured 2026-11-24 from
https://nulliusresearch.substack.com/p/triple-rsi-90-claimed-899-on-spy
(full text as fetched live; the page's single chart image is noted
in brackets where the text extraction omits the graphic itself).

Two things first, because they matter more than the headline.

On SPY, 1994 to 2026, the rule passed all four of my pre-set checks, against a control group, after costs. But it did that on 89 trades, and I normally want about 100 before I say anything. And on the S&P 500 index from 1950 to January 1993, the same rules won 70.6% of the time and averaged -0.03% per trade, below a random control.

A strategy research website published the Triple RSI strategy in an article, a paid newsletter post, a video and an Instagram post. The rules, as they give them:

```
filter:  close above the
         200-day average
entry:   5-day RSI below 30,
         down 3 days in a row,
         below 60 3 days ago
         buy at the close
exit:    5-day RSI crosses
         above 50, at the close
```

No stop, no target, no costs mentioned. The results, on SPY "since 1993":

| | Article (Feb 2026) | Video (Sep 2026) |
| --- | --- | --- |
| Trades | 103 | 83 |
| Win rate | 90% | ~90% |
| Avg per trade | 1.2% | ~1.4% |
| Profit factor | 4 | - |

The two versions do not match each other: a longer period, with fewer trades. I tested both sets of numbers with the same rules.

The hypothesis documents are on GitHub, in Dutch and English, dated before I opened any data, with what would count as dead.

A rule with no stop on an index that drifts up wins often, even with random entries: wait long enough and an up day comes. Before any real data, I ran the script on 24 fake markets with no edge in them:

```
24 fake markets
Average win rate        67.3%
Average percentile       47.0
Above the 95th        0 of 24
Needed     35-65, at most 3
```

So two out of three winners is what nothing looks like here. The control group decides, not the win rate.

Random entry days, only on days above the 200-day average, as many trades as the rule, one at a time. Each fake trade lasts as long as one of the real trades. Same costs. 10,000 runs. The question: do the three RSI conditions pick better days than any day in the same uptrend, with the same time in the market?

SPY daily closes, without dividends, 2 basis points per round trip. The first 250 days are warm-up.

```
Days above 200-day avg   6,186
RSI below 30               490
Down 3 days in a row       192
Below 60 3 days ago        119
Skipped, trade open         30
Trades                      89
Win rate                 89.9%
  95% range         81.9-94.6%
Avg net per trade       +1.29%
  95% range     +0.89 to +1.66%
Profit factor             6.08
```

Against the control group:

```
Random day, same uptrend,
same holding time
5th-95th      -0.14 to +0.48%
The rule                +1.29%
Percentile               100.0
Needed               above 95
```

[Chart image: equity/return distribution graphic.]

None of the 10,000 random runs reached the rule. A second control with the rule's own exit, instead of the same holding time, also gave percentile 100.0. At 0 and 4 basis points the average was +1.31% and +1.27%. With dividends: 91 trades, 90.1%, +1.38%.

The average trade lasted 4.9 days, the longest 15. The rule was in the market on 433 of 8,256 days, about one day in twenty. The worst trade lost 7.4%; the deepest drop inside a trade was 13.8%. Compounded, 100,000 became 307,364. Buy and hold over the same days, without dividends: +1,499%.

Up to the date of the article, 20 February 2026: 87 trades, 90.8%, +1.34%, profit factor 6.77. Up to the date of the video: 89 trades, 89.9%, +1.29%. My count sits between their 83 and 103, with the same win rate. I cannot tell from the sources why their two counts differ.

| Decade | Trades | Win% | Avg |
| --- | --- | --- | --- |
| 1990s | 18 | 94.4 | +2.01% |
| 2000s | 18 | 94.4 | +1.58% |
| 2010s | 33 | 90.9 | +1.02% |
| 2020s | 20 | 80.0 | +0.81% |

Every decade has far fewer than 100 trades, so this says little. The average got smaller each decade.

The source shows SPY since 1993, so every SPY day is a day the source could see. The years before are not. Same rules, same costs, on the S&P 500 price index:

```
Trades                     143
Win rate                 70.6%
  95% range         62.7-77.5%
Avg net per trade       -0.03%
  95% range     -0.47 to +0.35%
Profit factor             0.97
Percentile vs control      4.2
Worst trade             -19.1%
```

Here the random days in the same uptrend did better than the rule in 95.8% of runs. The win rate is near what the fake markets gave (67.3%). 100,000 became 91,787.

| Decade | Trades | Win% | Avg |
| --- | --- | --- | --- |
| 1950s | 37 | 73.0 | +0.29% |
| 1960s | 31 | 54.8 | -0.70% |
| 1970s | 30 | 63.3 | -0.26% |
| 1980s | 36 | 83.3 | +0.18% |
| 1990-93 | 9 | 88.9 | +0.98% |

By my own pre-set criteria, on SPY 1994 to 2026:

- **90% winners:** not rejected. The range runs to 94.6%.
- **1.2% per trade (almost 1.4% in the video):** not rejected. The range runs to +1.66%.
- **Profit factor 4:** not rejected. Measured 6.08.
- **The RSI conditions pick better days than chance:** not rejected. Percentile 100.0.

Not rejected is not "it works". It held on 89 trades in the period where it was shown. Before that period, the same rules did not beat a random day in the same trend. Why is open. Possibilities include that markets changed, or that a rule found on one period fits that period better than the ones around it. This measurement cannot tell them apart.

89 trades is below the 100 I normally require; read the SPY result with that in mind. The 1950 to 1993 test uses the index, not an ETF, and was supplementary in my hypothesis, so it does not change the verdict above. The RSI type (Wilder), the exact cross rule and skipping signals during an open trade are my translation. Costs are an assumption.

This is a measurement of one rule in two periods. It is not financial advice or a recommendation to trade or not trade any approach. Test it yourself and judge for yourself. This article was drafted with AI and every number was checked against the measurement output.

Because a rule can pass every check in the years it was shown on and still fail in the years before. A positive result is a measurement too, with the same limits. Before you trust a backtest, ask two things. What does a random day in the same trend give? And what happens in a period the author did not show?

The code, the hypothesis documents, the noise check and all trades are on GitHub: github.com/nullius-research/strategy-validation (folders `triple-rsi` and `results/triple-rsi`).

The short video version of this test is on YouTube: youtube.com/shorts/Z6iRjUQraHQ

## Additional Details

- **Description:** On SPY since 1994 the rule held up in every check I set. On the 43 years before SPY existed, the same rule made nothing. 89 trades, below my own threshold of 100.
- **Published:** 2026-11-14T18:53:43+00:00
