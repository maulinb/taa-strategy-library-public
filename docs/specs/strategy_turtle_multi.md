# Implementation Spec — Diversified multi-ETF Turtle (Faith/Covel)

**File:** `strategy_turtle_multi.py` (class `TurtleMulti`)
**Source:** Faith, C. (2007). "Way of the Turtle." McGraw-Hill; Covel,
M. W. (2007). "The Complete TurtleTrader." HarperCollins. (The Turtle
rules were disclosed by former Turtles; no academic paper publishes
them.)
**Replication status:** LABELED ADAPTATION. The Turtle system was
specified for futures with margin; this file adapts it to a 6-ETF
cross-asset basket with NO leverage (gross exposure capped at 100%,
remainder in RF). Rule parameters (20/55/10/20, 2N stops, 0.5N adds,
4-unit cap) are the books'. There is no published backtest of the
books' rules to validate against (the books report anecdotes, e.g.
~80%+ compounded for some Turtles 1984–1988); validation is mechanical
(positions bounded, gross ≤ 100%, sane turnover) plus our own
CAGR/Sharpe/MaxDD.
**Spec scope:** the `TurtleMulti` class and all four registry modes.

## 1. Modes

| Mode | System | Direction | Entry / Exit N |
|---|---|---|---|
| `turtle_multi_s2` | 2 | long-only | 55 / 20 |
| `turtle_multi_s2_ls` | 2 | long/short | 55 / 20 |
| `turtle_multi_s1` | 1 | long-only | 20 / 10 |
| `turtle_multi_s1_ls` | 1 | long/short | 20 / 10 |

All modes share the basket, sizing, stops, and pyramiding; they differ
only in entry/exit lookbacks and whether shorts are allowed.

## 2. Universe (exact tickers and roles)

- `basket` = **SPY, EFA, TLT, GLD, USO, VNQ** (in this order; order is
  cosmetic — each ETF runs an independent state machine).
- `cash` = **"RF"** — Ken French daily 1-month T-bill rate
  (percent→decimal), loaded from `data/french_rf_daily.parquet`.
- Signal OHLC: `data/turtle_etf_ohlc.parquet` ((ticker, field)
  MultiIndex; built by `data/pull_turtle_etf_ohlc.py`), via
  `ensure_cache`.
- Basket availability is data-driven: ETFs enter as their data starts
  (EFA 2001, TLT 2002, GLD/VNQ 2004, USO 2006); before 2001 the book is
  effectively SPY-only. An ETF takes no position while its OHLC is NaN
  — no lookahead.

## 3. Data inputs and point-in-time timing

- **Indicators (per ETF, per day i):**
  - `ATR` = 20-day EMA (`ewm(span=20, adjust=False)`) of true range
    `max(H−L, |H−C_{i−1}|, |L−C_{i−1}|)` — the books' N.
  - `entry_hi/lo` = max/min of High/Low over the prior `entry_n`
    days **excluding day i** (`hi.shift(1).rolling(entry_n)`).
  - `exit_hi/lo` = same with `exit_n`, excluding day i.
  - All bands exclude day i — no lookahead. Signals evaluated at
    close i are recorded in B at i and, under Convention A
    (`B.shift(1)`), held from i+1. The in-code comment states this
    explicitly and it is correct as coded.
- **Pyramiding / stops** use the entry bar's close and ATR
  (`last_entry`, `N` frozen at entry, `last_entry` updated on each
  add — the book's trailing-stop behavior, §4).
- **Position sizing:** one unit =
  `UNIT_RISK / (ATR_i / Close_i)` with `UNIT_RISK = 0.0025` (0.25%;
  the books' 1% scaled to 6 ETFs). Units are floats, not integer
  share counts — sizing is by portfolio weight.

## 4. Signal computation (per ETF, per day i)

State: `state ∈ {0, +1, −1}`, `units`, `last_entry`, `N`.
Skip the day (`w[i] = 0`) if ATR or the entry band is NaN.

- **Flat → entry:** if `Close_i > entry_hi_i` → long, `units = 1`,
  `last_entry = Close_i`, `N = ATR_i`. If `long_short` and
  `Close_i < entry_lo_i` → short (mirror). Strict comparisons;
  a close exactly on the band does not trigger.
- **Long held:** `stop = last_entry − 2.0·N`.
  - Exit (→ flat) if `Close_i < exit_lo_i` **or** `Close_i <= stop`.
  - Else if `Close_i >= last_entry + 0.5·N` and `units < 4`:
    `units += 1`, `last_entry = Close_i` (stop trails to 2N below the
    newest entry, per the books).
- **Short held:** mirror (`stop = last_entry + 2.0·N`; exit if
  `Close_i > exit_hi_i` or `Close_i >= stop`; add if
  `Close_i <= last_entry − 0.5·N`).
- **Weight:** if in position and `N > 0`:
  `w_i = sign(state) · units · 0.0025 / (ATR_i / Close_i)`.

**Omitted book rule (documented):** the System-1 "skip a signal if
the last S1 trade was a winner" filter is NOT implemented (it mainly
affects S1 chop).

## 5. Portfolio construction

- Raw per-ETF weights W (signed) from §4.
- **No-leverage adaptation:** `gross = Σ|W|`; if `gross > 1`,
  scale all ETF weights by `1/gross` (proportional scale-down).
  Gross exposure is therefore always ≤ 100%.
- Cash: `B[RF] = 1.0 − Σ(signed W)`. The cash leg funds the signed
  net exposure; with the gross cap, cash ∈ [0, 2] (e.g. net −0.5
  short book → cash 1.5).
- `X_d[ETF] = Close.pct_change() + 1.0` (reindexed to the weight
  index); `X_d[RF] = 1.0 + rf` (French daily, /100; reindexed to the
  weight index with missing values filled at 0.0 — no forward-fill,
  so the cash leg earns 0% where RF data is absent).
- B columns = 6 basket ETFs + RF; weights sum to 1.0 by construction
  (cash is the residual).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Entry/exit band touch | Strict `>` / `<`; touching the band = no signal |
| Stop touch | `Close <= stop` exits (long); `>=` exits (short) — touching the stop exits |
| Add touch | `Close >= last_entry + 0.5N` adds (long) |
| Max units | 4 per ETF (no 5th add even if the 0.5N condition recurs) |
| Gross cap | Proportional scale-down, never a hard clip of one leg |
| NaN ATR/band | Flat for that ETF that day |

## 7. Warmup, validity, and start of track record

- Warmup is data-driven: ATR needs 20 valid days; entry bands need
  `entry_n` (20/55) valid prior days. After the state machine, the
  frame is trimmed to the first day with any nonzero weight
  (`W.abs().sum(axis=1).gt(1e-12).idxmax()` — "no weights before data
  available"). In practice the track record starts once SPY alone can
  generate a signal (1993+).
- **Panel contract:** no `prepare_panel` override — the runner's
  default panel contract applies. **Quirk:** `run(S)` forwards S to
  `run_daily_direct` **only if** S has MultiIndex columns (i.e. is an
  OHLC panel); otherwise S is ignored and the strategy self-loads
  `turtle_etf_ohlc.parquet` + `french_rf_daily.parquet` via
  `ensure_cache`. The runner's plain close-price panel never drives
  the signals.
- `res.avg_gross` records the mean post-cap gross exposure (mean of |B| after the 1/gross scale-down; diagnostic).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** daily — each ETF's state machine is
  evaluated every bar; trades occur only on entries, adds, exits.
- **Signal → execution:** signal at close i recorded in B at i;
  Convention A (`B.shift(1)`) → held from i+1. Correct as coded and
  as commented ("signals at close t are held from t+1").

## 9. Worked example

System 2, SPY: 2020-02-19 close = 338.3, prior-55-day high =
337.9 → `Close > entry_hi` → long 1 unit. Suppose ATR = 4.0 →
unit weight = 0.0025 / (4.0/338.3) ≈ 0.211 (21.1% of portfolio).
SPY rallies: at close 340.3 (≥ 338.3 + 0.5·4.0) → add 2nd unit,
`last_entry` = 340.3, stop trails to 340.3 − 8.0 = 332.3. On
2020-02-27 close = 297.5 < stop → flat. If the six-ETF gross that day
were 1.3, all weights scale by 1/1.3 before the RF residual is
computed.

## 10. Reference results (for validation, not for fitting)

From the docstring (2007–2026; drawdown anatomy 1993–2026):

- `turtle_multi_s2`: **5.43% CAGR / 0.58 Sharpe / −17.10% MaxDD**
  (peak 2013-05-21 → trough 2016-12-01; "the keeper of the family").
- `turtle_multi_s1_ls`: worst episode peak 2009-06-11 → trough
  2018-06-13, **−42.74% MaxDD, not recovered by 2026-10** — the fast
  System 1 long/short whipsawed through the 2009–2018 bull market
  (documented laggard).

Lesson in the docstring: diversifying across 6 assets roughly halves
the drawdown of a single-market Turtle but caps the upside; the
book's futures-margin leverage (deliberately absent) is what made the
original returns spectacular.

## 11. Known deviations from the books

1. ETFs instead of futures; no leverage — gross capped at 100%, rest
   in RF (books assume margin).
2. Breakouts evaluated on daily closes vs the Donchian band (books:
   intraday touch).
3. System-1 skip-filter omitted (documented; affects S1 chop).
4. Unit risk 0.25% vs the books' 1% (6 ETFs × 4 units at 1% ⇒ 24%
   portfolio heat; 0.25% keeps per-ETF risk comparable to the
   single-market Turtle).
5. Stops evaluated on closes (books: intraday).

## 12. Pseudocode

```
INPUT: daily OHLC per basket ETF (turtle_etf_ohlc.parquet); French daily RF
PARAMS: entry_n, exit_n per system (20/10 S1, 55/20 S2); ATR 20-EMA; unit_risk 0.0025
for each ETF t in [SPY, EFA, TLT, GLD, USO, VNQ]:
    ATR = EMA20(TR);  eHi/eLo = rolling max/min of H/L over entry_n days excl. today
    xHi/xLo = same over exit_n days excl. today
    state=0, units=0
    for each day i:
        if NaN(ATR_i) or NaN(eHi_i): w=0; continue
        if state==0:
            if C_i > eHi_i: state=1; units=1; last_entry=C_i; N=ATR_i
            elif LS and C_i < eLo_i: state=-1; units=1; last_entry=C_i; N=ATR_i
        elif state==1:
            if C_i < xLo_i or C_i <= last_entry - 2N: state=0
            elif C_i >= last_entry + 0.5N and units<4: units+=1; last_entry=C_i
        else:  # short: mirror
        if state!=0 and N>0: w_i = sign(state)*units*0.0025/(ATR_i/C_i)
W = per-ETF weights; if row gross > 1: scale row by 1/gross
B[ETFs] = W (Convention A: signal at close i held from i+1)
B[RF] = 1 - row signed sum
X: ETF close relatives; RF: 1 + french daily
daily return: r(d) = B.shift(1)(d) . (X(d) - 1)
```
