# Implementation Spec — Active Dual Momentum GTAA (Dual-Momentum Rate-of-Change)

**File:** `strategy_dmdualroc.py` (class `DualMomentumRoC`)
**Source:** Quantpedia article #6080, "Active Dual Momentum GTAA" (author
attributed as Beluska, 2026, per secondary research notes; rules reproduced
from the published summary — full article text not independently verified).
URL: https://quantpedia.com (article id 6080);
secondary notes: https://github.com/johngavin/historical/issues/414.
Local snapshot: `docs/literature/web/dmdualroc-quantpedia/paper-page.pdf`.
**Replication status:** labeled reconstruction.
**Spec scope:** the `DualMomentumRoC` implementation and its single registry
mode `dmdualroc` (9-ETF universe, 10-week + 25-week RoC sleeves, 50/50
blend, absolute-momentum filter, weekly Wednesday rebalance).

## 1. Modes

The registry `DMDR_MODE_REGISTRY` contains exactly one mode. Modes are never
collapsed; the single mode's full parameter table:

| Parameter | Value |
|---|---|
| Mode key | `dmdualroc` |
| Label | Active Dual Momentum GTAA (10w + 25w RoC, weekly) |
| `roc_fast_days` | 50 (10-week formation window, trading days) |
| `roc_slow_days` | 125 (25-week formation window, trading days) |
| `top_n` | 3 picks per sub-strategy sleeve |
| Universe roles | bond_short=SHY, bond_mid=IEF, dollar=UUP, gold=GLD, oil=USO, us_equity=SPY, intl_equity=EFA, nasdaq=QQQ, em_equity=EEM, cash=BIL |
| Sleeve blend | 0.5 fast + 0.5 slow |
| Rebalance | weekly, Wednesday closes |
| Citation | Quantpedia #6080, Beluska (2026), Active Dual Momentum GTAA |

## 2. Universe (exact tickers and roles)

**Ranked universe (9 assets)** — the only assets ever ranked or held on
momentum, in this fixed order (the code's `self.universe` order):
`SHY, IEF, UUP, GLD, USO, SPY, EFA, QQQ, EEM`.

**Cash leg:** `BIL` (SPDR Bloomberg 1–3 Month T-Bill ETF). BIL is never
ranked; it is the implicit-cash destination for unfilled sleeve slots
(§5) and the warmup destination (§8). The source names no cash ticker —
BIL is the implementer's choice (labeled reconstruction).

Full traded universe = the 10 tickers above. `run()` subsets the panel to
`investable = universe + [BIL]`; a missing ticker raises inside the subset
(fail loudly, never silently dropped).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
  All signals and returns are computed from these adjusted closes.
- **Signal calendar:** every **Wednesday** (`index.weekday == 2`) on/after
  `start_date = 2008-02-20` (the first Wednesday rebalance). Signals are
  computed from that Wednesday's close; the position is effective from the
  next trading day (Convention A, §9).
- **No external series:** no FRED, no CSV macro inputs. `DATA_SOURCES`
  declares Yahoo tickers plus `data/taa_prices.csv` as a load fallback
  only.
- **Month-end / corporate-action handling:** none beyond the adjusted
  closes. RoC is `pct_change(N)` on daily closes — N trading days, not
  calendar weeks.
- **10 weeks = 50 trading days; 25 weeks = 125 trading days** (code
  convention; the article says "10-week" / "25-week").

## 4. Signal computation (per signal date T)

Let P_i(t) be the adjusted close of asset i on day t.

**Step 1 — rates of change (daily, per signal Wednesday T):**

ROC_fast_i(T) = P_i(T) / P_i(T − 50 trading days) − 1
ROC_slow_i(T) = P_i(T) / P_i(T − 125 trading days) − 1

computed for all 10 tickers via `pct_change(50)` / `pct_change(125)`,
though only the 9 universe tickers are ranked (BIL's RoC is computed but
unused).

**Step 2 — per-sleeve selection (`_sleeve_weights`):**
For a given RoC row (fast or slow separately):

1. Rank the 9 universe assets by RoC, descending.
2. Take the top `top_n = 3`.
3. Keep only picks with **strictly positive RoC** (`ranked[a] > 0`).
4. Each kept pick receives weight **1/3** — exactly `1/len(picks) *
   (len(picks)/top_n) = 1/3`, i.e. the sleeve is NOT renormalized to the
   number of kept picks. Unfilled slots (kept picks < 3) are implicit
   cash. If no pick has positive RoC, the sleeve contributes nothing.

**Step 3 — blend:**

blend_i(T) = 0.5 × w_fast_i(T) + 0.5 × w_slow_i(T)

**Step 4 — cash residual:**

cash(T) = max(0, 1 − Σ_i blend_i(T))

**Warmup guard:** if any universe RoC (fast or slow) is NaN on T
(insufficient history), the whole signal is 100% BIL that week.

## 5. Portfolio construction (per signal date T)

- **Risk positions:** `blend_i(T)` on the 9 universe assets (§4).
- **Cash:** `cash(T)` on BIL.
- **Weight invariant:** rows sum to 1.0 (hard `RuntimeError` at
  tolerance 1e-10 if violated — verified in code, never silently
  renormalized).
- **Bounded risk sleeve:** because each sleeve contributes at most
  3 × 1/3 = 1.0 and the absolute filter zeroes negative-RoC picks, the
  strategy can sit partially or fully in cash in broad selloffs — the
  absolute filter, not the ranking, is the drawdown engine.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| RoC ranking ties | **Unspecified in code.** `sort_values(ascending=False)` on the RoC row; tie order is the sort's internal (quicksort) order, not a documented deterministic rule. Builders: treat ties as arbitrary — do not rely on universe order. |
| Positive-RoC filter | Strict `> 0`; exactly 0.0 is excluded |
| Cash residual | `max(0, 1 − blend)` — no leverage, never negative cash |
| Warmup | Any NaN universe RoC → 100% BIL (not a partial signal) |

## 7. Dual-horizon sleeve mechanics (strategy-specific)

The "dual" is structural, not parametric: the fast (50d) and slow (125d)
sleeves are computed as **independent sub-strategies**, each doing its own
top-3 / positive-RoC selection, then blended 50/50. This is NOT a single
blended momentum signal — the two legs can (and do) hold different assets
simultaneously, and one leg can be fully in cash while the other is fully
invested. The fast leg reacts to V-shaped turns; the slow leg holds
persistent trends; the 50/50 blend dampens the fast leg's whipsaw.

## 8. Warmup, validity, and start of track record

- **Warmup:** 125 trading days of history for all 9 universe tickers
  before a signal is non-cash. All 9 tickers have data well before the
  first signal date (UUP, the youngest ranked ticker, starts 2007-03-01
  in the reference panel; 125 trading days before 2008-02-20 ≈
  2007-08-27), so the warmup is fully satisfied inside the trimmed panel
  — the trim destroys nothing the indicator needs.
- `run()` calls `strip_until_all_tickers_valid` on the 10 tickers, then
  computes signals on the stripped panel.
- The track record starts at the first Wednesday signal date,
  **2008-02-20**, with positions effective **2008-02-21** (T+1, §9).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The longest indicator (125 trading days) fits comfortably
  inside the post-trim panel, and the code's NaN guard sends any
  still-warming signal week to cash rather than emitting a partial
  signal. No pre-trim history is needed; the default trim is benign
  (pretrim_analysis bucket (a): trim legitimate/benign). No
  `prepare_panel` override; no code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** weekly. The portfolio is **fully rebalanced
  every Wednesday** on the signal schedule, whether or not positions
  changed (the weekly weights frame is rebuilt from scratch each week).
- **Signal → execution (Convention A):** the signal computed from
  Wednesday T's close is recorded at T; the runner's `B.shift(1)` makes
  it effective on the **next trading day** (Thursday). It does NOT earn
  Wednesday's own return — no lookahead. (The pre-2026-10-13 inner
  `.shift(1)` in `run_daily_direct` double-lagged signals to T+2 in the
  runner; removed — `B_d` is now unshifted signal-date weights.)
- **Between signals:** target weights are held constant (forward-filled)
  on each daily trading day until the next Wednesday.
- **Daily returns accounting:** portfolio gross return on day d =
  Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)), weights shifted one trading day
  against gross returns.

## 10. Worked example

Suppose at Wednesday close T the 50-day RoCs (%) are:

| Asset | 50d RoC | Asset | 50d RoC |
|---|---|---|---|
| SHY | +0.8 | SPY | +6.1 |
| IEF | −1.4 | EFA | +3.2 |
| UUP | +2.0 | QQQ | +9.4 |
| GLD | +4.7 | EEM | −2.6 |
| USO | −5.3 | | |

Fast sleeve: top-3 = QQQ (9.4), SPY (6.1), GLD (4.7), all > 0 →
QQQ/SPY/GLD each 1/3.
Suppose the 125-day RoCs give top-3 = SPY (+12.0), QQQ (+10.2), IEF
(−0.9): only SPY and QQQ pass the filter → each 1/3, third slot cash.
Slow sleeve: SPY 1/3, QQQ 1/3.
Blend: SPY = 0.5×(1/3+1/3) = 1/3; QQQ = 1/3; GLD = 0.5×1/3 = 1/6;
cash = 1 − (1/3+1/3+1/6) = 1/6 → BIL.
These weights take effect Thursday and are held until next Wednesday.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`), which
post-dates the Oct 13 T+1 timing fix:

- `dmdualroc`: **11.09% CAGR / 0.89 Sharpe / −13.17% MaxDD**
  (2008-02-20 → 2026-10-16). Sharpe raw (no risk-free subtraction).

**History:** the figures in the file header (10.54% / 0.94 / −14.47%,
2008-02-20 → 2026-10-11, yfinance) predate the Oct 13 timing fix
(double-lagged signals) — the header itself flags "re-validate before
quoting". The Oct 17 library figures above are the correct baseline.
Published (Quantpedia #6080): ~9.1% CAGR / 0.91 Sharpe / 0.89 Calmar
(Feb 2008 → Mar 2026, gross of costs). The header notes the CAGR gap
(+1.4pp at validation time) is window-driven (extra 2026 bull-run
months) plus the BIL cash-leg choice.

## 12. Known deviations from the paper / write-up

1. **Cash leg:** the article describes an "implicit cash leg" with no
   ticker; this implementation uses **BIL**.
2. **Week definition:** the article says 10-week / 25-week; the code
   uses **50 / 125 trading days** on daily data.
3. **Execution timing:** signals apply from the **next trading day**
   (library-wide no-lookahead convention); the write-up's execution
   convention is unspecified.
4. **Tie-breaking:** the article does not specify tie handling; the
   code's ranking tie order is the sort's internal order (unspecified,
   §6).
5. **Labeled reconstruction:** the full article text was not
   independently verified — rules implemented from the published
   summary.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 10 tickers
U = [SHY, IEF, UUP, GLD, USO, SPY, EFA, QQQ, EEM]   # ranking universe
CASH = BIL
for each Wednesday T >= 2008-02-20 (in chronological order):
    rf[i] = P[i](T)/P[i](T-50d) - 1 for i in U + [CASH]
    rs[i] = P[i](T)/P[i](T-125d) - 1 for i in U + [CASH]
    if any NaN among rf[U] or rs[U]:  w = 100% CASH; emit; continue
    for r in (rf, rs):                                   # two sleeves
        ranked = U sorted by r descending
        picks = [a for a in ranked[:3] if r[a] > 0]      # strict > 0
        sleeve_w[a] = 1/3 for a in picks; 0 otherwise     # NOT renormalized
    blend = 0.5*sleeve_fast + 0.5*sleeve_slow
    w[CASH] = max(0, 1 - sum(blend))
    assert sum(w) == 1.0 (tol 1e-10)
    emit w as target weights for signal date T          # Convention A: runner shifts to T+1
# daily: ffill each Wednesday's weights; hold constant between Wednesdays
# portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
