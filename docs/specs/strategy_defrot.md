# Implementation Spec — Defensive Factor Rotation (VIX-Percentile Tiers)

**File:** `strategy_defrot.py` (class `DefensiveRotation`)
**Source:** ORIGINAL SYNTHESIS — no publication specifies this rule. Related
literature: Moreira & Muir (2017), "Volatility-Managed Portfolios"
(J. Finance 72(4)) — inverse-variance equity scaling; practitioner work on
defensive factor rotation (quality/low-vol outperforming in drawdowns,
momentum in calm trends). The specific 4-tier/2-tier VIX-percentile rotation
across MTUM/QUAL/USMV/BIL is our construction.
**Replication status:** original research (synthesis of published
factor-regime findings; not a replication of any single paper).
**Spec scope:** the `DefensiveRotation` class and its 3 registry modes
(`4tier`, `2tier`, `with_bil`).

## 1. Modes

| Mode | Tiers (upper percentile bound → leg) | Effective behavior |
|---|---|---|
| `4tier` | (50 → MTUM), (75 → QUAL), (90 → USMV), (100 → BIL) | Calm → momentum; building stress → quality; high stress → min-vol; extreme → T-bills |
| `2tier` | (70 → MTUM), (100 → USMV) | Below 70th pct → MTUM; at/above 70th pct → USMV |
| `with_bil` | (50 → MTUM), (85 → USMV), (100 → BIL) | 3-tier variant: skips QUAL; extreme tail → BIL |

All three modes share identical signal calendar and execution logic; they
differ in the `(percentile bound, leg)` tier list — and therefore in their
investable universe, since `self.investable = sorted({tickers in the mode's
tiers})` is derived from each mode's OWN tier list (code line 246). Tiers
are stored per-mode in `DEFROT_MODE_REGISTRY["<mode>"]["tiers"]` and resolved
to tickers in `__init__`. Tier assignment: first bound with `pct < bound`
wins (`_tier_for`); a percentile ≥ the last bound falls through to the last
tier's leg.

## 2. Universe (exact tickers and roles)

Ticker roles (per-algorithm; logic reads tickers from the mode config,
never from literals):

| Role | Ticker | Description |
|---|---|---|
| `momentum` | `MTUM` | iShares MSCI USA Momentum Factor ETF (risk-on leg) |
| `quality` | `QUAL` | iShares MSCI USA Quality Factor ETF (elevated-stress leg) |
| `minvol` | `USMV` | iShares MSCI USA Min Vol Factor ETF (high-stress leg) |
| `cash` | `BIL` | SPDR Bloomberg 1–3 Month T-Bill ETF (extreme-stress leg) |

Regime dial (not a position): `^VIX` — CBOE Volatility Index daily closes,
loaded from `data/taa_prices.csv`, not from the runner's price panel.

Investable universe is per-mode: `self.investable = sorted({t for _, t in
self.tiers})` (code line 246), i.e. the distinct tickers in that mode's own
tier list. Not all modes use all four legs:

| Mode | Investable tickers (sorted) |
|---|---|
| `4tier` | BIL, MTUM, QUAL, USMV (all four legs) |
| `2tier` | MTUM, USMV |
| `with_bil` | BIL, MTUM, USMV |

`^VIX` is a signal input only.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted; Yahoo
  Finance `auto_adjust=True` closes) for the four factor legs.
- **VIX:** daily `^VIX` closes from `data/taa_prices.csv` (column `^VIX`,
  1990-01-02 → present), loaded via `_load_vix()` independently of the
  runner's panel. Only closes known at (and including) each month-end are
  used in the trailing percentile — no lookahead.
- **Signal calendar:** actual last trading day of each calendar month,
  derived from the leg-price index (group daily rows by calendar month, take
  the last row). NOT `resample("ME")` calendar labels.
- **`run()`:** strips the incoming panel via `strip_until_all_tickers_valid`
  (first date all panel columns are valid — in the runner path that's all four
  legs: MTUM/QUAL inception, 2013-07)
  before calling `run_daily_direct`.

## 4. Signal computation (per signal date T)

Let V(T) be the VIX close on the last trading day of month T (month-end).

**Step 1 — trailing 2-year VIX window:** locate V(T) in the VIX series
(`searchsorted(T, side="right") - 1`); take the 504 most recent closes
ending with and including V(T) (`VIX_LOOKBACK = 504` trading days ≈ 2 years).
If fewer than 504 closes exist at or before T (`pos < VIX_LOOKBACK − 1`),
or the current close or any window value is NaN → **no allocation that
month** (warmup skip).

**Step 2 — percentile:** `pct(T) = 100 × #{window closes ≤ V(T)} / 504`
(the current close is included in its own window; ties count toward the
percentile).

**Step 3 — tier assignment:** `leg = first tier with pct(T) < bound`
(§1 table). Boundaries are strict `<`: a percentile of exactly 50.0 in the
`4tier` mode assigns QUAL, not MTUM.

**Step 4 — leg-availability check:** if the assigned leg is missing from the
price panel, or has no non-NaN observations on or before T → **no allocation
that month** (warmup skip). This gates the early track record on the factor
ETFs' own inceptions.

**Result:** a single 100% position in the assigned leg. The strategy is
always single-leg (no blending, no partial weights).

## 5. Portfolio construction (per signal date T)

- The month-end signal assigns **100% to the tier leg**, 0% to everything
  else. Weight invariant: every non-warmup month-end row sums to exactly 1.0.
- Warmup months (insufficient VIX history or leg not yet trading) get an
  all-NaN monthly row → 0% invested after daily expansion (§8).
- No cash buffer, no leverage, no shorting. Turnover is 100% whenever the
  tier changes month to month (boundary churn is a documented failure mode).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Tier assignment | First tier with `pct < bound`; exact-boundary percentiles fall to the *next* (more defensive) tier |
| Percentile ties | Current close counts itself (`window ≤ curr`) |
| VIX window | Exactly 504 closes ending with and including T; NaN anywhere in window → skip month |
| Leg availability | Strict: leg must have ≥1 non-NaN close on/before T, else skip month |

## 7. VIX-percentile regime dial (detail)

The percentile is the strategy's only signal — a self-normalizing regime
dial. Because it is relative to the trailing 504-day window, it adapts to
structural shifts in the vol level (e.g., post-2008 vs 2017 low-vol), but it
carries the documented **relative-percentile trap**: after a vol spike (Mar
2020) leaves the 504-day window, previously-extreme VIX readings print as
middling percentiles, and the strategy can hold aggressive legs through a
bear market (observed 2022: 4tier held MTUM/QUAL at −18%/−20% instead of
hiding — see the file's DRAWDOWN ANATOMY). Cutoffs (50/75/90, 70, 85) are
round practitioner-style choices, not optimized; the docstring reports
robustness to ±5pp shifts.

The dial is computed from the VIX series independently of the runner's price
panel, so the runner's panel trim does not affect it: at the first
post-trim month-end (2013-07-31) the full 1990→2013 VIX history is available
and the percentile is exact.

## 8. Warmup, validity, and start of track record

- **VIX warmup:** 504 trading days of VIX history (≈2 years). VIX history
  starts 1990, so this binds only on panels starting before ~1992; it does
  not bind the live track record.
- **Leg warmup:** MTUM and QUAL launched 2013; `run()` strips the panel to
  the first all-four-valid date (2013-07-30/31). The first live month-end is
  the first month-end with a full VIX window AND a trading leg — 2013-07-31
  in the reference data (all three modes).
- The runner trims leading all-zero daily rows; the first daily return is
  earned the trading day after the first live month-end (T+1 execution, §9).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The runner's `dropna(how="any")` pre-trim is benign here: the only
  rolling indicator (the 504-day VIX percentile) is computed from the
  VIX series loaded directly from `data/taa_prices.csv`, never from the
  trimmed panel; the factor legs need no pre-trim history (each signal needs
  only the current month's leg price). No warmup history is destroyed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the last trading day of each calendar
  month. The portfolio is fully rebalanced every month (single-leg, so any
  tier change = 100% turnover).
- **Signal → execution:** Convention A — `run_daily_direct` returns B_d[t] =
  weights decided at close t; the runner's `B.shift(1)` applies the one-day
  execution lag (T+1). The signal does NOT earn the signal day's own return
  (a 2026-10-12 fix removed a 1-day lookahead in the standalone `main()`).
- **Between signals:** the month-end weights are forward-filled onto every
  daily trading day until the next signal (`Bm.reindex(combined).ffill()`).
  Pre-first-signal days carry 0.0 (masked and re-forward-filled so leading
  zeros don't contaminate).
- **Daily returns accounting:** portfolio gross return on day d =
  Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)), weights shifted one trading day against
  gross returns.

## 10. Worked example

Suppose at month-end T (mode `4tier`) the VIX closes at 28 and the trailing
504 closes range from 12 to 82 (Mar-2020 spike still in window), with 380 of
504 ≤ 28 → pct = 75.4%. Tier check: 75.4 < 50? no. 75.4 < 75? no. 75.4 < 90?
yes → **100% USMV**. (Note the trap: VIX 28 in an absolute sense is elevated,
but against a window containing the 2020 spike it prints 75th percentile —
USMV/min-vol territory (the 75–90 band), not QUAL — illustrating the
relative-percentile mechanism.)

Same month in `2tier`: 75.4 < 70? no → **100% USMV**. In `with_bil`:
75.4 < 50? no; 75.4 < 85? yes → **100% USMV**. All three modes agree this
month; they diverge when the percentile sits in 50–70 (4tier → QUAL,
2tier → MTUM, with_bil → USMV — all three differ) or above 90 (4tier/with_bil → BIL,
2tier → USMV).

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — Oct 17, 2026 full-library run
(runner path, T+1 execution, window 2013-07-31 → 2026-10-16):

- `4tier`: **8.40% CAGR / 0.58 Sharpe / −37.04% MaxDD**
- `2tier`: **13.40% CAGR / 0.78 Sharpe / −33.10% MaxDD**
- `with_bil`: **8.50% CAGR / 0.64 / −34.20% MaxDD**

Docstring verdict (unchanged): the simple 2tier matches SPY's return at
higher Sharpe; 4tier/with_bil underperform (over-tiering churn). 2tier is
the recommended specification; the other two are documented partial
negatives.

## 12. Known deviations from the paper / write-up

1. **No paper** — original synthesis; nothing to deviate from. Thresholds are
   round a-priori cutoffs, not optimized.
2. **Execution timing:** signals apply T+1 (library no-lookahead convention).
3. **USMV vs SPLV:** USMV chosen for the min-vol leg (broader construction,
   longer history); MTUM chosen over SPY as the risk-on leg (documented
   calm-regime outperformer, at the cost of MTUM's own crash risk).

## 13. Pseudocode

```
INPUT: daily adjusted closes P for MTUM, QUAL, USMV, BIL; daily VIX closes V (1990→present)
M = actual last trading day of each calendar month in P
for each signal date T in M (chronological):
    pos = index of last VIX close ≤ T
    if pos < 503 or any NaN in V[pos-503 .. pos]:  emit zero weights; continue
    pct = 100 * count(V[pos-503..pos] ≤ V[pos]) / 504
    leg = first tier ticker with pct < bound        # §1 table
    if leg missing from P or no valid close ≤ T:    emit zero weights; continue
    emit w[leg] = 1.0, 0 elsewhere
# Daily expansion (Convention A):
B_d = month-end weights forward-filled onto each trading day (leading zeros trimmed)
each month's 100% leg takes effect from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
