# Implementation Spec — MSCI Momentum with Conditional (Adhoc) Rebalancing

**File:** `strategy_msci_condrebal.py` (class `MsciCondRebalAlgo`)
**Source:** MSCI Inc. (2025), "MSCI Momentum Indexes Methodology" (April 2025),
Sections 2–3 (construction; May/November semi-annual reviews) and Appendix III
(Conditional Rebalancing: Vt, delta, 95th-percentile trigger, 6m-only scores at adhoc dates).
Rule text verified against the public methodology document, Oct 13 2026.
**Replication status:** methodology implementation (labeled). The methodology document publishes
construction rules, not a single backtest figure, so there is no published CAGR/Sharpe/MaxDD to replicate.
**Spec scope:** both registry modes (`msci_condrebal`, `msci_plain`) and the full deviation list D1–D7.

## 1. Modes

| Mode | Rebalances | Momentum score |
|---|---|---|
| `msci_condrebal` | Scheduled (May/Nov) + Appendix III volatility-triggered adhoc | scheduled: 0.5·z6 + 0.5·z12; adhoc: z6 only |
| `msci_plain` | Scheduled (May/Nov) only — ablation baseline | 0.5·z6 + 0.5·z12 |

`msci_plain` exists to isolate the adhoc trigger's marginal effect. The two modes are
identical when no adhoc trigger fires.

## 2. Universe (exact tickers and roles)

| Role | Value |
|---|---|
| `tickers.cash` | `None` — long-only; uninvested weight sits in 0 (columns stay, weights zero) |
| traded universe | S&P 500 **point-in-time members** from `data.sp500_prices.parquet` (1995+ daily closes), restricted per review date via `data.investable_universe.members_on("sp500", date)` |

Membership is PIT: at each review only stocks that were actual index members on that date
are eligible. The weight columns of `B` = all parquet tickers (the strategy self-loads its
panel and ignores the runner's price frame — see §7).

## 3. Data inputs and point-in-time timing

- **Constituent prices:** `data/sp500_prices.parquet` (daily closes, 1995+), loaded internally
  via `ensure_cache` (`_load_panels`, cached). Columns dot-normalized (`.` → `-`).
- **Parent index for the Vt trigger:** SPY daily closes from `data/turtle_etf_ohlc.parquet`
  (SPY daily, 1993+), per deviation D2.
- **Review calendar:** last trading day of each month (`trading_calendar.last_trading_days`).
- **Trading-day lookback convention (D6):** 6m = 126 trading days, 12m = 252, most-recent-month
  skip = 21 trading days — NOT calendar-month endpoints.
- `DATA_SOURCES` for the runner: yahoo `SPY` (benign gate ticker only), parquet
  `sp500_prices.parquet` + `turtle_etf_ohlc.parquet`.

## 4. Signal computation

### 4a. Momentum values (both modes)

At each month-end m, from monthly closes `px_m` (last trading day of month):

```
v6  = px_m.shift(1) / px_m.shift(1 + 6)  − 1     # most recent month excluded
v12 = px_m.shift(1) / px_m.shift(1 + 12) − 1
z6  = winsorized cross-sectional z-score of v6  (clip at ±3.0)
z12 = winsorized cross-sectional z-score of v12 (clip at ±3.0)
```

z-scores are cross-sectional (mean/std across stocks on that date), winsorized at ±3.0.
**PIT-first (corrected Nov 2026):** at scheduled reviews the z-scores
are computed over PIT members only (each value standardized over the
members with a valid value for that horizon), matching the adhoc path.
Before Nov 2026 the scheduled path standardized over the FULL panel
(all ever-members, including stocks not in the index at the review and
delisted names) and PIT-filtered afterwards, so non-members' momentum
polluted the standardization. Effect: −0.11pp (condrebal) / −0.18pp
(plain) CAGR, −0.3pp MaxDD; the shipped numbers were slightly
flattered by the lookahead.

### 4b. Scheduled reviews (May and November; both modes)

```
score = 0.5·z6(m) + 0.5·z12(m), restricted to PIT members on m
rank by score desc; select top 30% BY COUNT (n = max(1, round(0.30 × N)))
weights = clip(score, lower=0) / sum(clipped)      # floored at 0, normalized
if all clipped ≤ 0: equal-weight the picks instead
```

### 4c. Appendix III adhoc trigger (`msci_condrebal` only)

At every month-end m (evaluated for non-scheduled months):

1. `Vt` = annualized parent-index volatility = `sqrt(250) × std(daily SPY returns over
   trailing 63 trading days)`, measured **as of the previous month-end**.
2. `delta(m) = Vt(m) / Vt(m−1) − 1`.
3. Threshold = **95th percentile of the expanding history** of monthly deltas through
   month m−1 (strictly point-in-time). No trigger fires until **12 delta observations**
   exist (D7).
4. **T−9 decision date (D5):** evaluated with calendar T−9 snapped back to the prior
   trading day; the adhoc portfolio is **applied at the month-end row** (the monthly
   framework's granularity — up to ~9 trading days after the methodology's pro-forma date).
5. At adhoc dates only the **6-month momentum value** feeds the score: `v6 = p(t9−21td)/p(t9−147td) − 1`
   (147 = (1+6)×21 trading days; requires ≥147 days of history), cross-sectionally
   z-scored (winsorized ±3), restricted to PIT members on t9, then the same top-30% /
   clipped-score weighting as scheduled.

## 5. Portfolio construction

- `B` is a month-end × ticker frame of **NaN** on non-rebalance months (NaN, not 0.0 —
  because `run_daily_direct` ffill's the last rebalance's weights forward; a 0.0 row
  would wrongly zero the book at every non-rebalance month-end).
- On rebalance months the full row is written (picks get weights, everything else 0.0 —
  a partial row would let ffill stack the prior portfolio underneath).
- Long-only, fully invested in the selected momentum names; cash role is `None`
  (uninvested weight sits in 0).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-30% count | `n = max(1, round(0.30 × N))` |
| Ranking ties | `sort_values(ascending=False)` — pandas first-occurrence order wins |
| Negative scores | floored at 0 in weighting; if all floored ≤ 0 → equal-weight |
| Trigger | strict `delta > thr` (equality does not trigger) |
| Missing trigger inputs | no adhoc evaluation that month |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 18` (the data-driven D7 start below is stricter).
- `compute_valid_start_date`: backtest starts at the **first scheduled review (May/Nov) on/after
  24 months of panel data** (`WARMUP_MONTHS = 24`), and never before the first month with valid
  12m momentum values (13 monthly closes). Measured window starts 1997-05-30.
- **Panel contract (Oct 18, 2026):** does NOT override `Algo.prepare_panel`. The strategy
  **self-loads its own panels** (`sp500_prices.parquet`, SPY from `turtle_etf_ohlc.parquet`)
  inside `_load_panels()` and its `run(S)` ignores the runner's price frame entirely
  (`return self.run_daily_direct(px)` on the loaded panel). `required_tickers()` returns
  `["SPY"]` solely to satisfy the runner's non-empty panel gate. The runner's
  trim-to-common-valid-period default is therefore **moot** — the panel contract question
  does not apply to the loaded panel, which is used in full.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** semi-annual scheduled (May/November) + episodic adhoc months.
- **Signal → execution:** month-end weights are ffill'd onto the daily index in
  `run_daily_direct` and applied same-frame (the AlgoResult X/B pair); `main()` applies
  `B.shift(1)` for the honest next-day convention when printing stats. Between signals the
  book is held constant (forward-filled from the last rebalance).

## 9. Reference results (for validation, not for fitting)

No published figures exist (methodology doc). The docstring records only measured,
internal-validation facts — do NOT fabricate per-mode CAGR/Sharpe/MaxDD:

- Measured window: **1997-05-30 → 2026-10-09** (from the DRAWDOWN ANATOMY header).
- `msci_condrebal` vs `msci_plain`: condrebal **trails plain by 0.85pp CAGR** and draws
  down 1.3pp deeper on this window (the trigger buys freshness at the cost of whipsaw).
  Condrebal 13.85%/0.61/−53.87% vs plain 14.70%/0.64/−52.61% (Nov 2026, PIT-first z-scores).
- Trigger fired in 2008-10 (delta +56.7%), 2001-10, 2002-08, 2020-04 (delta +238%),
  2011-09, 2018-03 (observed in the backtest).
- `msci_condrebal` worst drawdown: −53.87% (peak 2007-12-26, trough 2009-03-09,
  recovered 2013-01-15); second: −50.28% (dot-com); third: −35.74% (COVID).
- Both modes are benchmarked against SPY buy-and-hold on the same window in `main()`.

## 10. Known deviations from the methodology (D1–D8, all documented, none silent)

- **D1:** Universe is S&P 500 PIT members (parquet), not the MSCI USA parent (~600 names).
- **D2:** Vt parent index = SPY (turtle_etf_ohlc), not the MSCI USA index itself.
- **D3:** Top 30% BY COUNT of eligible members; MSCI's Appendix I uses a dynamic target-count rule.
- **D4:** Weights ∝ max(score, 0) (floored, normalized); MSCI multiplies by free-float
  market cap — no PIT mcap panel exists in this repo, so the mcap leg is dropped.
- **D5:** T−9 snapped to the prior trading day; adhoc applied at the month-end row
  (up to ~9 trading days later than the methodology's pro-forma date).
- **D6:** Trading-day offsets (126/252/21) instead of calendar-month endpoints.
- **D7:** Trigger needs 12 delta observations; backtest starts at the first scheduled
  review on/after 24 months of panel data.
- **D8 (CORRECTED Nov 2026):** the scheduled path used to compute z6/z12 over the FULL
  panel and PIT-filter afterwards; it now standardizes over PIT members only, matching
  the adhoc path. Effect: −0.11pp (condrebal) / −0.18pp (plain) CAGR, −0.30/−0.31pp MaxDD.

## 11. Ambiguity flags (code is normative; say so)

1. **`_scheduled_weights(m, px_m, z6, z12)` ignores its `px_m` argument** — scores come
   from the precomputed `z6`/`z12` frames. Harmless; builders should not treat `px_m`
   as an input to scoring.
2. **NaN rows vs zero rows in B:** the NaN-on-non-rebalance-months convention is load-bearing
   (ffill depends on it). A builder reimplementing with 0.0 rows would silently zero the
   book every non-rebalance month — the single most dangerous misreading of this file.
3. **`main()` uses `B.shift(1)`** for stats but `run_daily_direct` does not shift —
   follow `run_daily_direct` for the library path; the shift is only the smoke-test printout.

## 12. Pseudocode

```
INPUT: self-loaded sp500_prices.parquet (daily closes), SPY daily closes
months = last trading day of each month
px_m = monthly closes; v6, v12 with 1-month skip; z6, z12 = winsorized cross-sect z
V(m) = sqrt(250)·std(SPY daily rets trailing 63d) as of month-end m−1
delta(m) = V(m)/V(m−1) − 1
B = NaN frame (months × tickers)
for each month-end m (from 1997-05 onward):
    if m.month in {5, 11}:
        score = 0.5·z6 + 0.5·z12 over PIT members(m)
        B[m] = top30pct(score), weights ∝ max(score,0) normalized   # scheduled
    elif mode == condrebal and ≥12 deltas of history:
        thr = 95th pct of deltas through m−1
        if delta(m) > thr:
            t9 = last trading day ≤ m−9d; v6 = p(t9−21td)/p(t9−147td)−1
            score = z(v6) over PIT members(t9)
            B[m] = top30pct(score), weights ∝ max(score,0) normalized  # adhoc
B_d = B reindexed to daily, ffilled (NaN rows carry the last rebalance forward)
daily return: r(d) = Σ_i w_i(d) × (P_i(d)/P_i(d−1) − 1)
```
