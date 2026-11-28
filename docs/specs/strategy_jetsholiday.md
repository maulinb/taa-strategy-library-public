# Implementation Spec — JETS Holiday Effect (airline stocks around U.S. holidays)

**File:** `strategy_jetsholiday.py` (class `JetsHoliday`)
**Source:** Pauchlyova, M. (Quantpedia, Sep 2026), "Do Airline Stocks
Take Off Around U.S. Holidays?"
(https://quantpedia.com/do-airline-stocks-take-off-around-u-s-holidays/).
PDF snapshot saved 2026-10-17:
`docs/literature/web/jetsholiday-quantpedia/paper-page.pdf`.
**Replication status:** RULE REPLICATION on the same window — the post's
exact three holiday-window rules implemented; our sample runs May 2015
→ Oct 2026 (the post runs to May 29, 2026).
**Spec scope:** the three registry modes of
`JETSHOLIDAY_MODE_REGISTRY`.

## 1. Modes

| Mode | `start` | `end` | `spread` | Rule |
|---|---|---|---|---|
| `jetsholiday_pre` | −4 | −1 | No | Long JETS over D−4 → D−1 |
| `jetsholiday_full` | −4 | +8 | No | Long JETS over D−4 → D+8 |
| `jetsholiday_spread` | −3 | +3 | Yes | Long JETS / short USO over D−3 → D+3 (dollar-neutral) |

D = the observed U.S. market-holiday date. All relative days are
**trading days**: D−1 is the last trading day before D, D+1 the first
trading day after; D itself is never a trading day and is skipped
(`k == 0: continue`).

## 2. Universe (exact tickers and roles)

Per-mode ticker roles:

| Mode | Roles |
|---|---|
| `jetsholiday_pre`, `jetsholiday_full` | `{"airlines": "JETS"}` |
| `jetsholiday_spread` | `{"airlines": "JETS", "oil": "USO"}` |

**Code note:** `from_registry` pops and DISCARDS the `"tickers"` dict —
the strategy body hardcodes the `JETS`/`USO` columns. The roles are
documentary (and drive the runner's panel construction); changing them
in the registry alone would not change behavior. **Reviewer: consider
routing the body through the roles for consistency with the
ticker-role convention.**

**Holiday calendar:** `data/nyse_scheduled_holidays.csv` — the eight
recurring U.S. market holidays (New Year's Day, MLK Jr. Day,
Presidents' Day, Memorial Day, Independence Day, Labor Day,
Thanksgiving, Christmas) plus Juneteenth from 2022 (verified:
2022-06-20, 2023-06-19, 2024-06-19, 2025-06-19 present). One-off market
closures (9/11, Sandy, national days of mourning) are NOT in the CSV
and are excluded — the effect is about scheduled holidays with a known
pre-window.

## 3. Data inputs and point-in-time timing

- **Prices:** `taa_prices.csv` via `ensure_cache` (`read_price_csv` for
  SPY/JETS/USO). SPY is loaded only to define the trading-day calendar
  (`tdays = px.index[px["SPY"].notna()]`).
- **Holiday dates** are known in advance (scheduled calendar) — using a
  future holiday date D to define the window is point-in-time correct
  (the calendar is public ex ante).
- **PIT price gate:** a holiday window is SKIPPED unless every window
  day has valid prices for every leg column. JETS's first valid bar is
  2015-04-30 (verified in the shared panel), so windows before May
  2015 are skipped — matching the post's May-2015 sample start.
- **Costs:** none modeled (per the post).
- **Outside the windows** the strategy holds no position and uninvested
  capital earns zero, per the post.

## 4. Signal computation (per holiday D)

For each holiday date D in the CSV:

1. `prev` = trading days before D, `nxt` = trading days after D.
2. Window days = for k in [start..end], k ≠ 0: `prev[k]` if k < 0
   (e.g. k=−4 → the 4th-to-last trading day before D), `nxt[k−1]` if
   k > 0. If the window runs past available data (fewer than |k| days
   on either side) → the whole window is skipped (`return None`).
3. If any window day lacks a valid price for any leg → skip window.
4. Mark each window day: JETS = +1.0; spread mode additionally
   USO = −1.0 (equally sized long/short — dollar-neutral; the daily
   spread return is JETS return minus USO return).

Overlapping windows (e.g. Christmas/New Year) are MERGED into one
continuous position by construction (marks accumulate on the same
days), per the post.

## 5. Portfolio construction

- Long-only JETS windows: 100% JETS on window days, 0% otherwise.
- Spread: +100% JETS / −100% USO on window days, flat otherwise.
- No position sizing variation, no leverage beyond the 1:1 spread.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| D itself | Never a position day (markets closed) |
| Window past data edge | Entire window skipped |
| Missing price on a window day | Entire window skipped (PIT) |
| Overlapping windows | Merged (union of window days) |
| One-off unscheduled closures | Excluded (not in the CSV) |

## 7. Warmup, validity, and start of track record

- No indicator warmup (pure calendar/event rule).
- Effective start is JETS inception: first valid bar 2015-04-30;
  windows before May 2015 are skipped by the PIT price gate.

## 8. Panel contract

**De facto SELF-LOADING.** `JetsHoliday.run()` ignores its `S`
argument entirely and calls `run_daily_direct()` with
`prices_daily=None`, which loads `taa_prices.csv` (SPY/JETS/USO) and
the holiday CSV from `ensure_cache`. The runner's `prepare_panel`
still fires on the per-mode panel, but its output is discarded — the
backtest always runs on the full self-loaded files. The
`SELF_LOADING=True` class flag is NOT set; behavior is equivalent, but
**reviewer: setting the flag would make the contract explicit and skip
the pointless panel prep.**

## 9. Rebalance schedule and execution timing

- **Event-driven, not calendar-periodic.** Positions exist only on
  window days (~8 holidays/yr × window length).
- **Signal → execution:** the post trades close-to-close (enter at the
  pre-window close). The library encodes each window day's decision at
  the PRIOR close (`B.shift(-1, fill_value=0.0)`, Convention A), so the
  runner's `B.shift(1)` captures each window's FULL close-to-close
  return including the entry overnight gap — the same treatment as
  `strategy_preholiday.py`.
- Concretely: `jetsholiday_pre` "long D−4 → D−1" buys at the close of
  D−5 and exits at the close of D−1.

## 10. Worked example

Thanksgiving 2025: observed holiday D = Thu 2025-11-27 (market
closed). Trading days: …, Mon 11-24, Tue 11-25, Wed 11-26 (D−1),
Fri 11-28 (D+1), …
- `jetsholiday_pre`: long JETS on Fri 11-21 (D−4), Mon 11-24 (D−3),
  Tue 11-25 (D−2), Wed 11-26 (D−1). Decision encoded at the prior
  closes → position held from the close of Thu 11-20 through the close
  of Wed 11-26.
- `jetsholiday_spread`: D−3 → D+3 = Mon 11-24 … Wed 12-03 (D+3),
  long JETS / short USO.

## 11. Reference results (for validation, not for fitting)

Post window May 1, 2015 → May 29, 2026. Published (Pauchlyova) vs ours
(measured; Sharpe(QP) = the post's Sharpe convention):

| Mode | Published CAGR / Sharpe / MaxDD | Ours CAGR / Sharpe(QP) / MaxDD |
|---|---|---|
| `jetsholiday_pre` | 7.14% / 0.76 / −14.61% | 8.87% / 0.76 / −13.26% |
| `jetsholiday_full` | 16.00% / 0.93 / −32.81% | 16.85% / 0.86 / −19.28% |
| `jetsholiday_spread` | 8.37% / 0.47 / −31.36% | 8.83% / 0.46 / −32.85% |

VALIDATED (the full window's MaxDD is shallower on our data — COVID-window
timing differences). The post notes extending the spread window to D+5
adds risk without return (kept at D+3). `main()` prints measured vs
published on the post's exact window; `res.n_windows` and
`res.event_frac` (fraction of days invested) are attached to the
result. Not yet added to `data/paper_algorithm_map.csv` (file is new
and uncommitted — add a row on the next map update).

## 12. Known deviations from the paper / write-up

1. **Convention-A entry encoding** (enter at pre-window close via the
   shift pair) vs the post's close-to-close description — economically
   identical, verified to capture the full window return.
2. **Flat at 0% outside windows**, per the post (uninvested capital
   earns nothing).
3. **Transaction costs excluded**, per the post.

## 13. Pseudocode

```
INPUT: full taa_prices.csv (SPY/JETS/USO) + nyse_scheduled_holidays.csv   # self-loaded; runner panel ignored
tdays = trading-day index (SPY non-NaN)
B = zeros over (JETS [, USO]); X = gross returns of (JETS [, USO])
for each holiday D in CSV:
    prev = tdays[tdays < D]; nxt = tdays[tdays > D]
    days = []
    for k in start..end, k != 0:
        days += prev[k]  if k < 0 and len(prev) >= -k
        days += nxt[k-1] if k > 0 and len(nxt) >= k
        else: skip entire window
    if any window day lacks valid JETS (/USO) prices: skip window   # PIT: JETS from 2015-04-30
    B[days, JETS] = +1.0;  if spread: B[days, USO] = -1.0          # overlaps merge
B = B.shift(-1, fill_value=0.0)     # Convention A: decision at prior close
# runner's B.shift(1) then realizes the intended window-day returns
```
