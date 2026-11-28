# Implementation Spec — Dual Thrust Intraday Range-Breakout (Chalek), Daily-Bar Adaptation

**File:** `strategy_dualthrust.py` (class `DualThrust`)
**Source:** Michael Chalek, Dual Thrust (1990s, via Futures Truth);
Chinese popularization as the standard built-in formula on 交易开拓者
(TradeBlazer) and 文华财经 (Wenhua Finance); 丁鹏《量化投资—策略与技术》
(Quantitative Investment: Strategies and Techniques) with MATLAB
backtest code; FMZ Quant community implementations.
**Replication status:** LABELED RECONSTRUCTION + DAILY-BAR ADAPTATION.
The published rule (Range, trigger lines) is implemented verbatim; the
intraday trigger is proxied by the daily close and the classic
flat-at-close day-trade is adapted into a reversal system — see §12.
**Spec scope:** the `DualThrust` implementation and its 3 registry modes.

## 1. Modes

| Mode | ETFs | Direction | Weighting |
|---|---|---|---|
| `dualthrust_spy` | SPY | Long/short reversal system | ±100% SPY (position ±1), remainder cash |
| `dualthrust_spy_lf` | SPY | Long/flat (short trigger → flat) | +100% or 0% SPY |
| `dualthrust_6etf` | SPY, EFA, GLD, TLT, USO, VNQ | Long/short reversal system | Each ETF ±1/6, remainder cash |

All modes share N=4, Ks=Kx=0.5, the Range construction, and the
open-to-open return accounting. Mode → constructor mapping:

| Mode | `self._etfs` | `self.tickers` | `long_short` |
|---|---|---|---|
| `dualthrust_spy` | ["SPY"] | ["SPY", "CASH"] | True |
| `dualthrust_spy_lf` | ["SPY"] | ["SPY", "CASH"] | False |
| `dualthrust_6etf` | ["SPY","EFA","GLD","TLT","USO","VNQ"] | ETF6 + ["CASH"] | True |

## 2. Universe (exact tickers and roles)

**Traded:** `SPY` (single-ETF modes) or the 6-ETF set
`SPY, EFA, GLD, TLT, USO, VNQ` (the OHLC parquet's coverage).
**Cash leg:** `"CASH"` — the French daily risk-free rate
(`data/french_rf_daily.parquet`), NOT a T-bill ETF. OHLC comes from
`data/turtle_etf_ohlc.parquet` (columns `(ticker, "Open"/"High"/"Low"/
"Close"/"Adj Close")`). The strategy ignores the runner's panel
(`run(S)` → `run_daily_direct()` with no panel argument).

## 3. Data inputs and point-in-time timing

- **OHLC:** `turtle_etf_ohlc.parquet`, self-loaded (cached in-process).
- **Dividend adjustment:** each field is scaled by the
  `AdjClose/Close` factor (ffilled, NaN→1.0): raw opens would silently
  drop dividends, so all price relatives are total-return consistent.
- **Risk-free:** `french_rf_daily.parquet` via `taa_common.loaders.
  read_french_rf`, reindexed to the trading calendar, NaN→0.
- **Calendar:** the intersection of the ETFs' valid closes
  (`_adj_ohlc(o, t).dropna()` per ETF, intersected, sorted).
- **Signal calendar:** daily. At close t the lines are built from
  `Open_t` and the N-day Range through t; the trigger compares
  `Close_t`. No lookahead: the position for day t+1 is decided at close
  t and entered at open t+1.

## 4. Signal computation (per ETF, per day t)

Canonical parameters: `N = 4`, `Ks = 0.5`, `Kx = 0.5`.

**Step 1 — Range** (window t−N+1 … t):

Range_t = max( HHV(High, N)_t − LLV(Close, N)_t,
               HHV(Close, N)_t − LLV(Low, N)_t )

the "dual thrust": the max of the two close-anchored one-sided ranges.

**Step 2 — trigger lines** (anchored to the OPEN, not the prior close):

BuyLine_t  = Open_t + Ks × Range_t
SellLine_t = Open_t − Kx × Range_t

**Step 3 — trigger at close t:**

trig_long(t)  = Close_t > BuyLine_t
trig_short(t) = Close_t < SellLine_t

**Step 4 — reversal-system position:** iterate signal days; the position
HELD during day d+1 is set at close d:

- if trig_long(d) → cur = +1.0
- elif trig_short(d) → cur = −1.0 (long/short modes) or 0.0 (LF mode)
- else → hold prior cur (reversal system: no separate stop-loss; the
  opposite trigger is the exit)

The loop runs `for i in range(len(cl) − 1)` and writes `pos.iloc[i+1] =
cur` — the last day never becomes a signal day (its position would apply
to a nonexistent next day).

## 5. Portfolio construction (per day d, Convention A)

- **Position indexing (2026-10-13 audit fix):** `_dual_thrust_position`
  returns `pos` indexed by HOLDING day (pos[d] = position held during day
  d, decided at close d−1). The runner-facing frame is `B_d[d] =
  pos[d+1]` (`.shift(-1)`): **B_d[d] = the position decided at close d**.
  The runner computes `ret[d] = B_d[d−1] × (X_d[d] − 1) = pos[d] ×
  (O_{d+1}/O_d − 1)` — the position held during day d earns day d's
  open-to-open return. Pre-fix, the holding-day-indexed B_d was
  misaligned by the runner's shift and each position was credited with
  the NEXT day's return.
- **Forward open-to-open relatives:** `X_d[t] = Open_{t+1} / Open_t`
  (`.shift(-1)`; last bar → 1.0). The backward ratio O_d/O_{d−1} would
  credit the pre-entry overnight gap — a one-day lookahead (caught
  Oct 12, 2026: it printed Sharpe > 3).
- **Weights:** each ETF's weight = `pos / n` (n = 1 or 6); `B_d[CASH] =
  1 − Σ|w_etf|` (the uninvested remainder earns the French daily rf:
  `X_d[CASH] = 1 + rf_d`).
- Positions are entered at the open — returns are exact for next-open
  execution.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Long trigger | Strict `Close >` BuyLine (equality = no trigger) |
| Short trigger | Strict `Close <` SellLine (equality = no trigger) |
| Both triggers same day | Long wins (`if/elif`: long checked first) |
| No trigger | Hold prior position (reversal system) |
| Range NaN (warmup) | Triggers are False (`fillna(False)`) — flat until 4 valid days |

## 7. Dividend adjustment and the cash leg

- OHLC fields are multiplied by the `AdjClose/Close` factor so the
  Range, lines, and open-to-open relatives are total-return consistent;
  the factor is ffilled and NaN→1.0.
- The cash leg is the French daily risk-free rate (a rate series, not a
  traded ETF): `X[CASH] = 1 + rf_d`. There is no T-bill ETF in this file.

## 8. Warmup, validity, and start of track record

- **Warmup is data-relative:** the N=4 rolling windows need 4 valid days;
  triggers are False before that. The calendar is the intersection of
  the ETFs' valid dividend-adjusted closes (SPY from 1993-01; the 6-ETF
  mode starts when USO/VNQ history begins — 2006-04-10 in the reference
  run).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The strategy **ignores the runner's panel entirely**
  (self-loads `turtle_etf_ohlc.parquet` and the French rf series) and
  computes signals on its own full data, so the runner's pre-trim cannot
  touch its track record. Not a pre-trim candidate (pretrim_analysis.md
  bucket (a): self-loading).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. The position flips whenever the close
  crosses a trigger line; otherwise the prior position is held (no
  scheduled rebalance, no time-based exit — the opposite trigger is the
  exit).
- **Signal → execution:** decided at close t, entered at open t+1; the
  held day's return is open-to-open (exact for next-open execution). No
  lookahead.
- **Costs:** none modeled (no commissions/slippage; the classic is a
  high-turnover day-trade system — the daily-bar adaptation trades far
  less).

## 10. Worked example

SPY, N=4 window through day t: HHV(High,4) = $655, LLV(Close,4) = $640,
HHV(Close,4) = $652, LLV(Low,4) = $638.

Range_t = max(655 − 640, 652 − 638) = max(15, 14) = $15.
Open_t = $648 → BuyLine = 648 + 0.5×15 = $655.50; SellLine = 648 − 7.50
= $640.50.

- Close_t = $657 > $655.50 → long trigger: position +1.0 for day t+1
  (entered at open t+1), weight +100% SPY (single-ETF mode), 0% CASH.
- If instead Close_t = $639 < $640.50 → short trigger: −100% (LS mode)
  or 0% (LF mode).
- Day t+1's P&L = ±(Open_{t+2}/Open_{t+1} − 1) on the SPY leg.

## 11. Reference results (for validation, not for fitting)

From the Oct 17, 2026 full-library run (`data/final_summary_report.csv`;
runner path with the Oct-13 B/X alignment fix):

- `dualthrust_spy`: **−6.46% CAGR / −0.35 Sharpe / −90.03% MaxDD**
  (1993-01-29 → 2026-10-16).
- `dualthrust_spy_lf`: **4.30% CAGR / 0.38 Sharpe / −38.19% MaxDD**
  (1993-01-29 → 2026-10-16).
- `dualthrust_6etf`: **−1.62% CAGR / −0.15 Sharpe / −51.62% MaxDD**
  (2006-04-10 → 2026-10-16).

**Documented negative:** the long/short reversal adaptation does not
preserve the intraday classic's edge — the short leg fights the equity
risk premium (short 54.7% of days over a 33-year bull market), and the
daily-bar close proxy fires on noise days the intraday system would
never enter. The long/flat leg alone (+4.30%/0.38/−38.2%) carries modest
positive expectancy; adding the symmetric short destroys it. Kept
because the mechanism (volatility-scaled range breakout) is absent from
the library and the negative transfer result is itself informative. No
published return figure is replicated (community strategy).

## 12. Known deviations from the classic

1. **Daily-bar close proxy:** the intraday breakout is proxied by the
   daily close (standard 日线级别 backtest approximation); the close
   crossing the line is the trigger.
2. **Reversal system instead of flat-at-close:** the classic exits flat
   at each day's close, which is not executable from daily bars — the
   position is held until the opposite trigger flips it; no separate
   stop-loss (matches the classic's "reverse system" character).
3. **Dividend adjustment** of OHLC via AdjClose/Close (raw opens would
   drop dividends).
4. **Canonical parameters** N=4, Ks=Kx=0.5 (Chinese TB/文华 defaults;
   0.6 is the alternate canonical value — 0.5 is used here).

## 13. Pseudocode

```
INPUT: OHLC parquet ((ticker, field)), French daily rf series
for each ETF t: adj[t] = OHLC[t] × (AdjClose/Close ffilled)   # total-return
idx = ∩ valid closes, sorted
for each ETF t:
    hh = High.rolling(4).max(); hc = Close.rolling(4).max()
    lc = Close.rolling(4).min(); ll = Low.rolling(4).min()
    Range = max(hh - lc, hc - ll)
    BuyLine  = Open + 0.5 × Range;  SellLine = Open - 0.5 × Range
    trigL = Close > BuyLine; trigS = Close < SellLine     # NaN → False
    cur = 0; pos = zeros                                  # indexed by HOLDING day
    for i in 0..len-2:                                    # signal day i
        if trigL[i]: cur = +1
        elif trigS[i]: cur = -1 (LS) or 0 (LF)
        pos[i+1] = cur                                    # held next day
    X[t] = Open.shift(-1)/Open                            # forward o-to-o
    B[t] = pos.shift(-1)/n                                # Convention A: decided at close d
X[CASH] = 1 + rf;  B[CASH] = 1 - Σ|B[etfs]|
# runner: ret[d] = B[d-1] × (X[d]-1) = pos[d] × (O_{d+1}/O_d - 1)
```

## Quarantined modes (Oct 31, 2026)

dualthrust_spy moved to `research/sandbox/sandbox_strategy_dualthrust.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
