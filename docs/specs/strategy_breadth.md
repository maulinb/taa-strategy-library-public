# Implementation Spec — Market Breadth Toolkit (McClellan et al.)

**File:** `strategy_breadth.py` (class `BreadthTactical`)
**Source:** Sherman & Marian McClellan (1989), "Patterns for Profit"
(McClellan Oscillator: 19d EMA − 39d EMA of net advances; −70 oversold /
+60 overbought); % of stocks above 50d MA 20/80 (StockCharts practitioner
convention); Hindenburg Omen 2.2% (Miekka, 2010); A/D-line divergence and
the composite vote structure are the library's own spec.
**Replication status:** labeled "verified replication" for the McClellan
math; the vote thresholds and NH/NL +5%/−2% are OUR SPEC (A5).
**Spec scope:** the three registry modes below.

## 1. Modes

| Mode | Rule |
|---|---|
| `breadth_mcclellan` | McClellan < −70 → 100% SPY (buy-the-washout); > +100 → 50% SPY / 50% BIL (trim); else 100% SPY |
| `breadth_pct_above` | % S&P 500 above 50d MA < 20% → 100% SPY; > 80% → 50/50; else 100% SPY |
| `breadth_composite` | 4 votes (+1 bullish / −1 bearish / 0 neutral); sum ≥ +3 → 100% SPY; ≤ −3 → 100% BIL; else 70/30 SPY/BIL |

All modes: `funds = ["SPY", "BIL"]`, daily signals, next-day execution.

## 2. Universe (exact tickers and roles)

- Traded: `{"equity": "SPY", "cash": "BIL"}`.
- Indicator universe: S&P 500 **constituent daily closes** from
  `data/sp500_prices.parquet` (self-loaded; falls back to a yfinance
  download of the current constituent list, cached to the parquet).

## 3. Data inputs and point-in-time timing

- **Constituent panel:** daily closes, columns = tickers (dotted tickers
  as in the parquet). All four indicators are computed from this panel
  with data ≤ day *t* (no lookahead); indicators are then reindexed onto
  the SPY/BIL price index with forward-fill (last known value).
- **Survivorship bias (A2, labeled not corrected):** the panel uses the
  CURRENT constituent list applied backward — delisted/bankrupt names are
  missing; pre-~2010 breadth overstates survivor breadth.
- **A/D definition (A3):** advances/declines from constituent daily
  returns (> 0 / < 0); flat and NaN days excluded. S&P 500 only, not true
  NYSE A/D.
- Signal calendar: daily. Convention A: `B_d[t]` = weights decided at
  close *t*; the runner's `B.shift(1)` applies the one-day execution lag
  (2026-10-13 fix removed the stacking in-code shift).

## 4. Signal computation (per day T)

From the constituent panel, per day *t* (all rolling windows causal):

1. **Net advances:** adv(t) = # constituents with daily return > 0;
   decl(t) = # with return < 0; net(t) = adv − decl; n_valid(t) =
   # non-NaN returns (0 replaced by NaN).
2. **McClellan Oscillator:** `mcc(t) = (EMA19(net) − EMA39(net)) × 2.7`,
   EMAs via `ewm(span, adjust=False)`. The ×2.7 scale (A1) calibrates S&P
   500 net advances to McClellan's NYSE issue-count scale so that −70/+60
   fall at ~8th/92nd percentiles (first-principles 2000/500 = 4
   overshoots: S&P 500 breadth is more volatile per-issue).
3. **% above 50d MA:** `pct_above50(t) = 100 × Σ(close > SMA50) / n_valid`,
   SMA50 = `rolling(50, min_periods=50).mean()`.
4. **A/D line:** `ad_line(t) = cumsum(net)`; `ad_63d_high(t)` =
   `ad_line(t) == rolling(63, min_periods=63).max()`.
5. **New highs/lows:** per-ticker 252d rolling max/min
   (`min_periods=252`); pct_nh(t) = 100 × Σ(close ≥ rollmax) / n_valid;
   pct_nl(t) likewise; net_nhnl = pct_nh − pct_nl; `hindenburg(t)` =
   (pct_nh > 2.2) & (pct_nl > 2.2).

**Mode rules:**

- `breadth_mcclellan`: spy_w = 1.0; where `mcc > 100.0` → 0.5.
  (Oversold < −70 and everything else: full SPY. Note the trim trigger
  is +100, not McClellan's +60 — the +60 appears only in the composite
  vote.)
- `breadth_pct_above`: spy_w = 1.0; where `pct_above50 > 80.0` → 0.5.
  (Washed-out < 20% and everything else: full SPY.)
- `breadth_composite`: votes —
  - v_mcc: mcc < −70 → +1; mcc > +60 → −1; else 0.
  - v_pct: pct_above50 < 20 → +1; > 80 → −1; else 0.
  - v_ad: +1 if ad at 63d high AND SPY not at its own 63d high (bullish
    divergence); −1 if ad at 63d low AND SPY not at its own 63d low
    (bearish divergence); else 0. SPY 63d highs/lows use the same
    rolling-max/min construction on the SPY price column.
  - v_nh: +1 if net_nhnl > 5.0 AND NOT hindenburg; −1 if net_nhnl < −2.0
    OR hindenburg; else 0. (Asymmetric +5/−2 is OUR SPEC: net NH/NL is
    structurally positive, median +3.9%; a 0 threshold would vote bullish
    ~75% of days.)
  - votes = sum of the 4; spy_w = 0.7 default; votes ≥ +3 → 1.0;
    votes ≤ −3 → 0.0 (100% BIL).

## 5. Portfolio construction (per day T)

- SPY weight = spy_w(T) as above; BIL weight = 1 − spy_w(T).
- Any day with a zero weight row (indicator NaN, e.g. warmup) is forced
  to 100% BIL (`zero = B_d.sum(axis=1) < 1e-12 → BIL = 1.0`).
- Rows always sum to 1.0 by construction.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Indicator thresholds | Strict inequalities (`>`, `<`) as in §4; equality = neutral |
| Composite vote boundaries | `>= +3` bullish, `<= -3` bearish (inclusive) |
| EMA ties / exact equality on rolling max | `==` comparison to the rolling max (floating-point exact) |
| NaN indicators | Zero row → forced to BIL |

## 7. Gates/filters

None beyond the per-mode indicator rules. The Hindenburg flag enters
only through the composite NH/NL vote.

## 8. Warmup, validity, and start of track record

- **Indicator warmup:** `WARMUP_DAYS = 260` (252 for new highs/lows +
  warmup). `compute_valid_start_date` = max(`panel.index[260]`,
  first valid SPY/BIL date).
- Signals before the valid start are never emitted (prices are trimmed
  to the start date; indicator NaN days → BIL via §5).
- **Panel contract (Oct 18, 2026):** default (runner trims the SPY/BIL
  price panel to the common valid period) — sufficient. The breadth
  indicators are computed on the **self-loaded constituent panel**, not
  the runner panel, so the default trim cannot destroy indicator warmup;
  it only affects which price rows earn returns. `run()` additionally
  applies `strip_until_all_tickers_valid` to the passed panel. No
  override required; no follow-up pending.

## 9. Rebalance schedule and execution timing

- **Frequency:** daily, indicator-driven (positions change whenever a
  threshold crossing or vote change occurs).
- **Signal → execution:** Convention A — `B_d[t]` = weights decided at
  close *t* (indicators aligned via ffill to the price index); the
  runner's `B.shift(1)` applies the one-day lag (2026-10-13 fix).

## 10. Worked example (`breadth_mcclellan`)

Day T: net advances = +180 (300 advancers, 120 decliners). EMA19 − EMA39
of the net series = −31.5 → mcc = −85. −85 < −70 (oversold) but the mode
only trims above +100, so spy_w = 1.0 → 100% SPY. Two weeks later mcc
spikes to +115 (> 100) → 50% SPY / 50% BIL until mcc falls back ≤ 100.

Composite example: mcc = −90 (vote +1), pct_above50 = 15% (+1),
ad at 63d high while SPY is not (+1), net_nhnl = +1.0 with no Hindenburg
(0). Sum = +3 → 100% SPY. If instead net_nhnl = −3.5 (−1), sum = +2 →
70/30.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, File =
`strategy_breadth.py`):

- `breadth_mcclellan`: **11.33% CAGR / 0.59 Sharpe / −51.17% MaxDD**
  (2007-05-30 → 2026-10-16).
- `breadth_pct_above`: **10.73% CAGR / 0.57 Sharpe / −53.80% MaxDD**
  (2007-05-30 → 2026-10-16).
- `breadth_composite`: **8.23% CAGR / 0.61 Sharpe / −41.25% MaxDD**
  (2007-05-30 → 2026-10-16).

SPY buy-and-hold on the same window ≈ 10.77%/0.55/−55.19% — the modes
marginally beat B&H on Sharpe/drawdown but offer no crash protection.
Docstring-quoted figures (11.07%/0.57/−55.52% etc.) pre-date the
2026-10-13 timing fix and are superseded.

## 12. Known deviations from the source

1. **S&P 500 proxy for NYSE breadth** (A1, A3): McClellan's thresholds
   were calibrated on ~2000 NYSE issues; we scale S&P 500 net advances
   ×2.7 (empirical calibration, not first principles).
2. **Survivorship bias** (A2): current constituents backfilled; labeled,
   not corrected.
3. **Composite vote thresholds** (+3/−3, NH/NL +5%/−2%) are our spec (A5),
   not from any source.
4. **Next-day execution** (library-wide no-lookahead convention).

## 13. Pseudocode

```
INPUT: constituent daily-close panel; SPY/BIL price panel
for each day t (causal):
    net[t] = #(ret>0) - #(ret<0)  over constituents
    mcc[t] = 2.7 * (EMA19(net) - EMA39(net))
    pct_above50[t] = 100 * #(close > SMA50) / n_valid
    ad_line[t] = cumsum(net); ad_63d_high[t] = (ad_line == rollmax63)
    pct_nh/pct_nl from 252d rolling max/min; hindenburg = both > 2.2%
align indicators to the SPY/BIL index (ffill)
# modes:
#   mcclellan:   spy_w = 1.0; 0.5 where mcc > 100
#   pct_above:   spy_w = 1.0; 0.5 where pct_above50 > 80
#   composite:   votes = v_mcc(-70/+60) + v_pct(20/80) + v_ad(divergences)
#                       + v_nh(>+5/-<-2, hindenburg=-1)
#                spy_w = 1.0 if votes>=+3; 0.0 if votes<=-3; else 0.7
B[SPY] = spy_w; B[BIL] = 1 - spy_w; zero rows -> 100% BIL
start at max(panel day 260, first valid SPY/BIL)
weights decided at close t; effective next trading day (runner shift)
```

---

**Spec metadata:** author batch_006, 2026-10-18. Reviewer: pending
(independent review per AGENT_PROCEDURES §4.4). Code ambiguities flagged:
none material — the +100 (mode) vs +60 (composite vote) overbought
distinction is real and intended (verified in `_compute_daily_weights`).
