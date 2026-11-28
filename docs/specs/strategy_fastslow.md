# Implementation Spec — Trending Fast and Slow (Cheng et al. 2022, vol-regime-switched TSM)

**File:** `strategy_fastslow.py` (class `FastSlow`)
**Source:** Eddie Cheng, Nazar Kostyuchyk, Wai Lee, Pai Liu & Chenfei Ma
(Allspring Global Investments, Multi-Asset Solutions), "Trending Fast and
Slow", The Journal of Portfolio Management, Vol. 48, pp. 103–116 (Feb 2022
issue; JPM 2021 online), DOI: 10.3905/jpm.2021.1.312. Working PDF verified
via https://mdickens.me/materials/org/Trending%20Fast%20and%20Slow.pdf (Oct
2026).
**Replication status:** verified rules (signal definitions, regime rule,
threshold); LABELED RECONSTRUCTION for the classifier (rule-based 17%
threshold proxy instead of the paper's fitted decision tree — documented in
§11).
**Spec scope:** all three modes (regime-switched + fast-only/slow-only
ablations).

## 1. Modes

| Mode | Rule |
|---|---|
| `fastslow` | Regime-switched: 21d SPY realized vol (annualized) at month-end > 17% → fast (1m) signal, else slow (12m) signal |
| `fast_only` | Fast TSM only: sign of trailing 1-month return |
| `slow_only` | Slow TSM only: sign of trailing 12-month return |

The ablation modes isolate each signal's contribution; the headline mode is
the vol-regime switch.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `market` | SPY |

Single-ticker universe (`UNIVERSE = ["SPY"]`; the class reads
`tickers["market"]` with SPY as the fallback). The paper's robustness claim
covers 20 global equity indices; this build covers SPY only. There is no cash
leg and no volatility scaling — long/short one unit exactly as the paper.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted; SPY).
- **Signal calendar:** the **true last trading day of each calendar month** —
  computed as `month_end(S.index.to_series(), "max")` so EVERY month gets a
  signal (the code comments explain: the naive calendar-month-end ∩
  trading-day intersection silently skips ~30% of months when month-end falls
  on a weekend/holiday).
- **Fast signal (paper's Eq. 1, N=1):** `fast_sig = sign(M/M.shift(1) − 1)` —
  sign of the trailing 1-month return on month-end closes.
- **Slow signal (paper's Eq. 1, N=12):** `slow_sig = sign(M/M.shift(12) − 1)`
  — sign of the trailing 12-month return.
- **Regime classifier:** 21-day realized vol of SPY, annualized
  (`daily_ret.rolling(21).std() * sqrt(252)`, `VOL_WINDOW_DAYS = 21`),
  sampled at month-end (ffill); **`use_fast = vol > 0.17`** (strict).
  ⚠️ **Mapping (paper-correct): high vol → FAST, low vol → slow.** The fast
  signal reacts to turning points in turbulent markets; the slow signal
  captures persistent trends in calm markets. The concept-level build spec
  originally said the opposite; the file's SOURCE block documents the
  correction — do not invert it.

## 4. Signal computation (per signal date T)

1. Compute `fast_sig(T)` = sign of 1m return, `slow_sig(T)` = sign of 12m
   return (`np.sign`; exactly-0 return → 0).
2. Regime mode: `w(T)` = `fast_sig(T)` if 21d ann. vol at T > 0.17, else
   `slow_sig(T)`. Ablation modes: `w(T)` = the single signal.
3. If `w(T)` is NaN (insufficient history) or 0 (flat month) → **no new
   signal**: the monthly row was initialized to 0.0 and `continue` leaves
   that 0.0 in place, so the daily forward-fill propagates 0.0 — the
   position goes FLAT (cash) for that month; it does NOT hold the prior
   ±1. The strategy stays uninvested (0.0) until the first non-zero signal.
4. Else `B_monthly[T, SPY] = float(w)` — exactly +1 (long one unit) or −1
   (short one unit). No position scaling, no cash.

## 5. Portfolio construction (per signal date T)

- **Position:** ±1 unit of SPY (long/short), held via buy-and-hold between
  month-end rebalances (daily forward-fill of the monthly signal).
- **No vol targeting, no cash leg** — the paper's exact position rule; the
  paper attributes the fast/slow performance gap mainly to market-timing
  alpha, not vol differences.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Return exactly 0 | `sign(0) = 0` → no new signal; row stays 0.0 → flat (cash) that month |
| Vol exactly 17% | Strict `>` — exactly 17.0% selects SLOW |
| Insufficient history | NaN signal → row stays 0.0; forward-fill holds prior (0.0 before the first signal) |

## 7. Warmup, validity, and start of track record

- **Warmup is panel-relative:** the slow signal needs 13 monthly closes; the
  strategy stays at 0.0 until the first non-zero signal, and the file's
  `main()` trims the pre-signal uninvested tail so the window starts at the
  first active allocation.
- Class-level `min_history_months = 13`.
- `run()` does `S.reindex(columns=universe).sort_index().ffill()` and starts
  at the first all-valid date (no `strip_until_all_tickers_valid` call —
  single ticker, so the trim is trivial).
- **Panel contract:** DEFAULT — `prepare_panel` is NOT overridden; the runner
  hands this strategy the standard trimmed panel. For a single-ticker SPY
  universe the trim is the SPY history itself (from 1993), and both signals
  plus the 21d vol are trailing windows defined relative to the panel
  received. No pre-trim history is needed.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at each month-end signal; between
  signals the position is held via daily buy-and-hold (forward-fill).
- **Signal → execution:** weights are recorded at the signal date with NO
  pre-shift inside the file; the runner applies them t+1 (Convention A —
  stated in the module docstring). No lookahead.
- **Costs:** none modeled.

## 9. Worked example

At the Feb-2020 month-end: trailing 1m SPY return = −8.2% → fast = −1;
trailing 12m return = +9.4% → slow = +1; 21d ann. vol = 24.3% > 17% →
regime mode selects FAST → position −1 (short) for March 2020. The fast
signal flipped short quickly and caught the crash leg while slow rode it
down on the 12m trend (observed: fastslow +9.64% in Feb–Mar 2020 vs
slow_only −33.72% in-window).

## 10. Reference results (for validation, not for fitting)

Measured Oct 2026 (yfinance daily, Convention A t+1, true last-trading-day
monthly signals):

| Mode | CAGR | Sharpe | MaxDD | Window |
|---|---|---|---|---|
| `fastslow` | 4.80% | 0.25 | −39.22% | 2000-02-29 → 2026-10-13 |
| `fast_only` | −1.09% | −0.06 | −52.84% | 2000-02-29 → 2026-10-13 |
| `slow_only` | 7.97% | 0.42 | −41.48% | 2000-02-29 → 2026-10-13 |

On the paper's own OOS window (2006-01-31 → 2020-12-31, SPY only) the
headline claim replicates: `fastslow` 5.40% / 0.27 / −29.63% BEATS
`fast_only` 1.59% / 0.08 / −36.28% AND `slow_only` 5.30% / 0.26 / −41.48% on
CAGR, Sharpe, AND MaxDD. Over the full 2000–2026 window `slow_only` wins on
CAGR/Sharpe (2000–05 and 2021–26 favor slow); the switch's value shows up as
tail-risk reduction. Source: file SOURCE block (Oct 2026 smoke test).

## 11. Known deviations from Cheng et al. (2022)

1. **Classifier:** rule-based 17% vol threshold instead of the paper's
   max-depth-3 decision tree trained on disagreement periods (the tree's
   effective output on the paper's sample reduces to the 1-month S&P 500 vol
   > 17% split, per Alpha Architect's summary) — a labeled reconstruction of
   the classifier, not a refit.
2. **OOS caveat:** the paper's Jan-2006–Dec-2020 window is out-of-sample for
   the fast/slow momentum signals, but the 17% threshold itself is the
   paper's IN-SAMPLE-fitted decision-tree output. Our "OOS" replication
   inherits the in-sample-fitted threshold — the OOS claim is weaker than it
   reads.
3. **SPY ETF** instead of the S&P 500 index; **SPY only** instead of the
   paper's 20 global equity indices.
4. **Execution:** month-end signal applied from the next trading day (library
   no-lookahead convention).
5. **Regime mapping:** high-vol → fast is the PAPER's finding (the build's
   concept spec originally had it backwards; the file documents the
   correction).

## 12. Pseudocode

```
INPUT: daily adjusted-close panel P for SPY
S = P[SPY], sorted, ffilled; start at first valid date
M = true last trading day of each calendar month in S   # every month gets one
fast(T) = sign(close(T)/close(T-1m) - 1)                # N=1
slow(T) = sign(close(T)/close(T-12m) - 1)               # N=12
vol21(T) = std(daily returns, 21d) * sqrt(252), sampled at month-end
for each signal date T in M (chronological):
    if mode == fast:        w = fast(T)
    elif mode == slow:      w = slow(T)
    else:                   w = fast(T) if vol21(T) > 0.17 else slow(T)
    if w is NaN or w == 0:  continue                    # row stays 0.0 → flat that month
    B_monthly[T, SPY] = w                               # exactly +1 or -1
# Daily: B_daily = B_monthly forward-filled (buy-and-hold between rebalances)
# Convention A — runner applies the one-day execution lag; no pre-shift inside
portfolio daily return: r(d) = w(d-1) × (P(d)/P(d-1) − 1), w ∈ {+1,-1,0}
```
