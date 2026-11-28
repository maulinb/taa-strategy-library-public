# Algorithm Strat — Reversal5 (reversal5)

**Source:** Cenk Ufuk Yildiran, "Reversal5," 28 October 2026.
URL: https://cenk-yildiran.com/writing/post-5/
SSRN 7636019 was not downloaded. The note is HTML. Read 2026-11-08.
**Code:** `research/sandbox/sandbox_strategy_reversal5.py`
**Status:** sandbox only. The author-style ledger destroys the account
on S&P 500 point-in-time names. Logged in REJECTED.md. Not promoted.

## 1. The bet

Buy last week's losers that are still in an uptrend. Hold at most two
names. Exit on an ATR stop, a trail, or the close of the fifth session.
The author's frozen mid-cap list compounds. This repo has no S&P 400
file, so the universe is the S&P 500 point-in-time membership.

## 2. Universe

Benchmark: MDY, from the mode registry (`benchmark`). Members:
`members_on("sp500", signal_date)`. OHLCV from
`data/litscan_sp500_ohlcv.parquet`. The same missing-name list as
trended momentum: `docs/notes/litscan_sp500_yahoo_missing.txt`.
A supplied `prices_daily` must be the long OHLCV panel and must include
ticker MDY. Otherwise the method raises. It will not invent highs.

## 3. Why this is not strategy_streversal.py

`strategy_streversal.py` is Jegadeesh (1990) and Lehmann (1990): a
weekly or monthly decile long-short, dollar-neutral, next open, 2bp.
The shared piece is a 5-day loser sort on point-in-time S&P 500 names.
Reversal5 adds a rising 200-day average, an ATR stop clipped to 4–8%,
a two-name cash ledger, whole shares, a $125 risk budget, a $1
commission, and a five-session clock. Those are not parameter variants
of the decile book. Not folded.

## 4. Signal and fills

Signal date: last MDY session of each ISO week. Eligibility: close at
least 10, 20-day dollar volume at least 5e6, close above SMA200, SMA200
higher than 20 sessions ago, 5-day return negative, ATR14/close at most
10%. ATR14 is the simple mean of true range. Rank eligible names by
5-day return minus MDY's 5-day return. Take the bottom decile,
`K = max(1, ceil(0.1 N))`. Enter the next session at `open * (1 + 5bp)`.
Stop percent is `clip(1.5 * ATR / close, 0.04, 0.08)`. At most two
positions and two new orders a day. Each name is capped at $2,500 and
at $125 of planned risk. Whole shares. Commission $1 a side. A 5% trail
arms after a +7.5% high and never moves down. A stop raised today is
not applied to today's low. A gap through the stop exits at the open.
Time exit at the close of session 5, counting the entry session.
Missing closes are carried at the last close for the mark. They are
not treated as a sale.

## 5. Modes

| Mode | Universe | Capital | Role |
|---|---|---:|---|
| `sp500_pit_ledger` | point-in-time S&P 500, MDY benchmark | $5,000 | The only mode. An adaptation, not the author's 399-name list. |

## 6. Two results, on purpose

The author's accounting is the cash ledger: next-open entries, intraday
stops, commissions. The runner's accounting is
`B.shift(1) * (X - 1)` on end-of-day market-value weights. The runner
cannot see an open fill or a stop that trades through the day's low.
Both numbers are reported. Neither is hidden.

| Accounting | CAGR | Sharpe | Max DD |
|---|---:|---:|---:|
| Ledger, 1996-01-03 to 2026-11-06 | -18.36% | -0.73 | -99.88% |
| Runner close-to-close of EOD weights | 2.20% | 0.10 | -76.92% |
| Author's mid-cap ledger | 11.2874% | not published | -18.1064% |

The ledger ends near $9.61 from $5,000. Verdict: mismatch. The S&P 500
adaptation lost the account. The runner column is not a rescue of that
fact. It is a different object.

## 7. Panel contract

`None` loads the parquet and the registry benchmark (MDY) through
`ensure_cache`. A supplied long panel is accepted only when it contains
open, high, low, close, volume, and a `ticker` column. Both paths
read the benchmark from `self.tickers["benchmark"]` (MDY in the only
mode). `DATA_SOURCES["yahoo"]` is that same registry value. B is the end-of-day
market-value mix after that session's opens, stops, and time exits. The runner's
one shift applies that mix to the next session's close-to-close
return. That is not the author's next-open fill. There is no second
shift. FMP fills, if a future pull succeeds, show up in `fmp_report()`
because the builder writes `data_loader.LAST_FMP_FILLED`. A partial
pull does not write unless `LITSCAN_ALLOW_PARTIAL=1`.

Ties in the 5-day score break by the raw 5-day return, then by ticker.
The note does not state a tie break. The time exit is the close of
session 5 counting the entry session: the position is born with
`sessions=1` and leaves when that counter is already 5 at the start
of the session.

Author-style ledger: CAGR -18.36%, Sharpe -0.73, MaxDD -99.88%. Runner close-to-close of the end-of-day weights: CAGR 2.20%, Sharpe 0.10, MaxDD -76.92%. Those differ because the runner does not see next-open entries or intraday stops. Not folded into `strategy_streversal.py`. Logged in REJECTED.md. HTML note; SSRN 7636019 verified 2026-11-09, PDF not yet downloaded (SSRN 403 to direct download, needs a browser download).
## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against
`docs/literature/yildiran_2026_reversal5/source.md` (HTML note; the
SSRN PDF was not downloaded) and
`research/sandbox/sandbox_strategy_reversal5.py`.

Verdict: **PASS.** Ledger mismatch on the S&P 500 point-in-time
adaptation. Distinct from `strategy_streversal.py`. Not promoted.

Findings:

1. Signal date, eligibility (close >= 10, 20-day dollar ADV >= 5e6,
   close above a rising SMA200, negative 5-day return, ATR14/close
   <= 10%), bottom decile versus MDY, next-open fill at 5bp, stop
   `clip(1.5 * ATR/close, 4%, 8%)`, two-name and two-order caps,
   $2,500 and $125 risk, whole shares, $1 commission, 5% trail armed
   at +7.5% and not applied the same day, and the session-5 time exit
   all match the note and the code. Confirmed by reading
   `_signals` and `compute_equity`.
2. The time-exit counter starts at 1 on the entry session and exits
   when it is already 5 at the start of the session. That is five
   sessions including entry. The spec now says so.
3. Tie-break is raw 5-day return, then ticker. The note is silent.
   Disclosed. Not a bug.
4. The supplied-panel branch used to compare the literal `MDY`. It
   now reads `self.tickers["benchmark"]`, and `DATA_SOURCES["yahoo"]`
   is that registry value. The only remaining `MDY` string is the
   mode config. On the synthetic OHLCV panel used for the check, the
   ledger equity and the runner book matched the previous curve with
   max abs diff 0.0, inside 1e-9.
5. B is the end-of-day market-value mix. The runner cannot see the
   open fill or the intraday stop. The spec's two-column result table
   is the right reading. Confirmed.
## Implementation map

| Piece | Where |
|---|---|
| Registry | `REVERSAL5_MODE_REGISTRY` (one mode) |
| Ledger | `compute_equity` |
| EOD weights | `eq.attrs["eod_weights"]` |
| Entry | `Reversal5.run_daily_direct` |
| Benchmark | `self.tickers["benchmark"]` (registry value MDY) |

`main()` prints both the ledger stats and the runner stats. Quoting
only the runner CAGR of 2.20% as "the strategy made money" would hide
the ledger. The spec forbids that reading.
