# Implementation Spec — Elder Triple Screen + Pring KST

**File:** `strategy_elder.py` (class `ElderTriple`)
**Source:** Alexander Elder, "Trading for a Living" (Wiley, 1993), Triple
Screen system; Martin J. Pring, "Technical Analysis Explained" (McGraw-Hill,
4th ed. 2002) — the Know Sure Thing (KST) construction.
**Replication status:** labeled reconstructions (NOT "verified replication").
Neither author published a composite backtest series — validation here is vs
benchmarks (EW PIT S&P 500), reported honestly as such.
**Spec scope:** the `ElderTriple` class and its three registry modes. The
cross-sectional KST stock-selection application is the file's own spec
(Pring designed KST as a market-timing indicator).

## 1. Modes

| Mode | Sleeve | Side | Formation | Execution | Costs |
|---|---|---|---|---|---|
| `elder_triple` | `long` | Long-only | Daily | Next-open | 2 bps half-turnover |
| `elder_triple_ls` | `ls` | Long/short, 0.5/0.5 dollar-neutral | Daily | Convention A (runner shifts B) | None (paper short, no borrow costs) |
| `kst_trend` | `kst` | Long-only | Monthly | Next-open | 2 bps half-turnover |

Per-mode parameter table:

| Mode | `sleeve` | TOP_N / KST_TOP | `gamma` | `tickers` (roles) |
|---|---|---|---|---|
| `elder_triple` | long | TOP_N = 40 | 0.0002 | {cash: None} — fully-invested sleeve; no signal → cash |
| `elder_triple_ls` | ls | TOP_N = 40 | 0.0002 | {cash: None} |
| `kst_trend` | kst | KST_TOP = 30 | 0.0002 | {cash: None} |

`PIT_MANAGED_UNIVERSE = True`; `PRICE_TYPE = "absolute"`.

## 2. Universe (exact tickers and roles)

No fixed ticker list. Roles:

- **Ranked universe:** point-in-time S&P 500 members
  (`data/investable_universe.members_on("sp500", date)`).
- **Prices:** `data/sp500_ohlcv.parquet` — Close/Open/High/Low for 786
  S&P 500 names from 2015 (self-loaded; `run(S)` ignores its argument).
- **Cash:** none declared — days/months with no qualifying names are
  implicitly 100% cash (zero weights earn zero).

Survivorship note (file header): membership is PIT but delisted
ever-members missing from FMP history cannot be traded — CAGRs are UPPER
BOUNDS.

## 3. Data inputs and point-in-time timing

- **Weekly bars:** daily closes resampled `W-FRI`, `.last()` — weekly
  MACD-H is computed on Friday closes and **ffill'd to daily**, so a
  Tuesday signal uses last Friday's weekly bar (no lookahead).
- **Daily bars:** Close/High/Low for Stochastic; Close/Open for execution.
- **PIT membership:** computed monthly (`members_on` at each month-end)
  and ffill'd to daily.
- All indicators use data strictly before/at the signal bar; entry/exit
  crosses use confirmed closes only.

## 4. Signal computation

### 4a. Elder Triple Screen (daily, per stock)

**Screen 1 — Tide (weekly MACD histogram):**

```
w       = closes.resample("W-FRI").last()
macd    = EMA12(w) − EMA26(w)            # ewm(span=n, adjust=False)
hist    = macd − EMA9(macd)
hist_d  = hist ffill'd to daily
tide_up   = hist_d > hist_d.shift(1)
tide_down = hist_d < hist_d.shift(1)
```

**Screen 2 — Wave (Stochastic 14,3):**

```
LL = rolling-14 min of Low  (min_periods=14)
HH = rolling-14 max of High (min_periods=14)
%K = 100 × (Close − LL) / (HH − LL)      # 0/0 → NaN
%D = 3-day SMA of %K (min_periods=3)
cross_up = (%K > %D) & (prev %K ≤ prev %D)
cross_dn = (%K < %D) & (prev %K ≥ prev %D)
```

**Screen 3 — triggers (state machine):**

```
entry_l = tide_up   & cross_up & (%K < 70)
exit_l  = cross_dn  | ~tide_up
entry_s = tide_down & cross_dn & (%K > 30)     # LS mode only
exit_s  = cross_up  | ~tide_down              # LS mode only
```

A position is active on day d iff the most recent event (entry or exit) at
or before d was an entry (`le > lx & le ≥ 0`, where le/lx are the
max-accumulated day-numbers of entry/exit events). Entry and exit can never
co-occur (cross_up vs cross_dn and the tide conditions are mutually
exclusive by construction).

**Portfolio (daily):** eligible = position-active & PIT member &
63-day-momentum non-null, where `mom63 = Close/Close.shift(63) − 1`.
Each day from `idx[260:]` (indicator warmup):

- `elder_triple`: top 40 eligible by mom63 → `1/len(picks)` each (fewer
  than 40 eligible → divide by the actual count; none eligible → zero
  weights = cash).
- `elder_triple_ls`: longs = top 40 by mom63 at `+0.5/len`; shorts =
  bottom 40 by mom63 (`nsmallest`) at `−0.5/len`.

### 4b. Pring KST (monthly, cross-sectional)

```
ROCn   = Close/Close.shift(n) × 100 − 100,  n ∈ {10, 15, 20, 30}
sROC   = 10-day SMA of each ROC (min_periods=10)
KST    = 1×sROC10 + 2×sROC15 + 3×sROC20 + 4×sROC30
signal = 9-day SMA of KST (min_periods=9)
```

At each month-end T (from the 4th month on): PIT members with non-null KST
and signal, **KST > signal**, and **KST rising**, where rising =
`KST(T) > KST(prior month-end)` — i.e. consecutive month-end comparison.
(NOTE: the file's PAPER-UNIQUE ITEMS text describes this as
`KST[t] > KST[t−21]`; the code compares consecutive month-ends. The code
governs — see §12.) Qualifiers ranked by KST descending; top 30 →
`1/len(picks)` each.

## 5. Portfolio construction

- **Triple-screen modes:** daily target weights per §4a.
- **KST mode:** monthly target weights per §4b.
- **LS mode:** exactly 0.5/−0.5 gross per side when both sides have picks;
  dollar-neutral by construction; paper short (no borrow/trade costs).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| mom63 ranking ties | `nlargest(40)` / `nsmallest(40)` keep-first over column order |
| KST ranking ties | `sort_values(ascending=False).head(30)` — stable, column order |
| %K == 70 / %D crosses | Strict inequalities only (`< 70`, `> 30`, strict crosses) |
| hist flat week | Neither tide_up nor tide_down → no new entries; exits via `~tide_up` |
| Fewer than 40/30 qualifiers | Equal-weight over actual count (no padding) |
| No qualifiers | Zero weights (cash) |

## 7. Execution engines (next-open vs Convention A)

The two engines differ — a builder must implement the right one per mode:

- **`elder_triple`, `kst_trend` — honest next-open (`_run_open`):** the
  signal-date-T decision is mapped to the next trading day
  (`searchsorted(T, side="right")`) and trades at that day's **open**.
  Wealth accounting per day: overnight `O[d]/P[d−1]` on existing weights,
  rebalance at the open paying `gamma × turnover/2` (gamma = 0.0002),
  intraday `P[d]/O[d]`. Uninvested sleeve earns exactly 1.0. The reference
  track record is **`res.equity_net`** (costed), starting at the first
  traded day; `res.daily_turnover` is recorded. B_d in the AlgoResult is
  the ffill'd decision series (for inspection, not the accounting basis).
- **`elder_triple_ls` — Convention A (`_run_ls`):** `B[t]` is the decision
  at close t; the runner's `B.shift(1)` applies the one-day lag (an
  earlier inner shift that double-lagged by two days was removed per the
  #141 fix comment). Leading flat warmup trimmed; `equity_net = equity`.

## 8. Warmup, validity, and start of track record

- **Warmup:** triple-screen loop starts at `idx[260:]` (~1 trading year of
  indicator warmup); KST skips the first 3 month-ends. The OHLCV panel
  starts 2015.
- **Track record:** starts at the first traded day — `elder_triple`:
  2016-01-22; `elder_triple_ls`: 2016-01-15; `kst_trend`: 2015-05-01.
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — **self-managed PIT
  panel.** `PIT_MANAGED_UNIVERSE = True`; `run(S)` ignores the runner's
  panel and self-loads `data/sp500_ohlcv.parquet`. All indicator warmups
  (260-day loop start, KST month skip) run on the strategy's own panel;
  the runner's pre-trim is irrelevant to the results.
  **Code follow-up pending:** no `prepare_panel` override is defined yet
  (none of the batch defines one). The intended override returns the panel
  untouched and documents that it is unused — the `PIT_MANAGED_UNIVERSE`
  attribute already exempts the strategy from the runner pre-trim, so this
  is housekeeping, not a behavior change.

## 9. Rebalance schedule and execution timing

- **Triple-screen:** daily signals; trades execute at the **next open**
  (long-only) or via Convention A T+1 (LS). No lookahead: a position never
  earns the bar that generated its trigger.
- **KST:** monthly signals at month-end close; next-open execution.
- **Turnover:** daily (triple screen) — costs are a first-order return
  driver; monthly (KST).

## 10. Worked example

Triple screen, stock XYZ on day d: last Friday's MACD-hist = 0.42 vs prior
Friday 0.35 → tide_up. Stochastic: %K crosses 38 → 44 while %D = 41, %K <
70 → entry_l fires. XYZ becomes position-active at d. If XYZ is among the
day's top-40 mom63 names, it enters the book at 1/(#picks) at the **next
open** d+1. It stays until %K crosses below %D or the weekly tide turns
down. KST example: at March month-end, ABC has KST 12.4 > signal 9.1 and
KST(Feb month-end) = 10.2 → rising → qualifies; if in the top 30 by KST it
is bought at the next open after March month-end.

## 11. Reference results (for validation, not for fitting)

Nov 11, 2026 full-library run (`data/final_summary_report.csv`) and
single-strategy trial after the Nov 14 #100 fill-aware-X fix — the
long-only modes' runner path now reproduces the honest next-open
equity_net exactly (verified to machine precision); `elder_triple_ls`
is Convention A and unchanged:

- `elder_triple`: **2.52% CAGR / 0.29 Sharpe / −18.63% MaxDD**
  (2016-01-22 → 2026-10-09), next-open, 2 bps. Before the fix the
  runner reported 1.15% / 0.13 / −23.95%.
- `elder_triple_ls`: **−0.86% CAGR / −0.18 Sharpe / −17.14% MaxDD**
  (2016-01-15 → 2026-10-09), Convention A, no costs.
- `kst_trend`: **9.76% CAGR / 0.50 Sharpe / −35.57% MaxDD**
  (2015-05-01 → 2026-10-09), next-open, 2 bps. Before the fix the
  runner reported 9.88% / 0.51 / −32.86%.

## 12. Known deviations from the paper / write-up

1. **Screen-3 intraday breakout → next-open execution** (mechanized,
   documented).
2. **Force Index alternative dropped** — Stochastic only (one oscillator
   leg).
3. **Weekly MACD-H "slope" → `hist[t] > hist[t−1]`** on W-FRI bars.
4. **Top-40-per-day concentration** (Elder trades a handful of names; 40
   keeps it a portfolio).
5. **KST cross-sectional stock selection is the file's own application** —
   Pring designed KST as a market-timing indicator.
6. **KST "rising" definition:** the file's PAPER-UNIQUE ITEMS text says
   `KST[t] > KST[t−21]` but the code uses consecutive month-ends
   (`k_m > k_m.shift(1)`). The code governs; the text is stale.
7. **Survivorship:** delisted ever-members missing from FMP history cannot
   be traded — CAGRs are upper bounds.

## 13. Pseudocode

```
INPUT: daily OHLCV panel (PIT S&P 500, from 2015), PIT membership
# --- triple screen (daily) ---
w = closes.resample("W-FRI").last()
hist = (EMA12(w) − EMA26(w)) − EMA9(EMA12(w) − EMA26(w));  ffill to daily
tide_up = hist > hist.shift(1);  tide_down = hist < hist.shift(1)
%K = 100(C − roll14min(L)) / (roll14max(H) − roll14min(L));  %D = SMA3(%K)
cross_up = (%K>%D) & (prev%K ≤ prev%D);  cross_dn = mirror
entry_l = tide_up & cross_up & (%K<70);   exit_l = cross_dn | ~tide_up
entry_s = tide_down & cross_dn & (%K>30); exit_s = cross_up | ~tide_down
position active on d iff latest event ≤ d was an entry
for d in idx[260:]:
    elig = active & PITmember(d) & mom63.notna()
    long:  top-40 mom63 → 1/N each
    ls:    top-40 → +0.5/N; bottom-40 → −0.5/N
# --- KST (monthly) ---
KST = SMA10(ROC10) + 2·SMA10(ROC15) + 3·SMA10(ROC20) + 4·SMA10(ROC30)
sig = SMA9(KST)
for month-end T in months[3:]:
    qual = PIT members with KST(T) > sig(T) and KST(T) > KST(prev month-end)
    top-30 by KST → 1/N each
# --- execution ---
long/kst: next-open engine, 2bps half-turnover → equity_net (reference)
ls:       AlgoResult(X, B), runner B.shift(1) (Convention A), no costs
```
