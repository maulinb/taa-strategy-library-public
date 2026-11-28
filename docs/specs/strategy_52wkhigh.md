# Implementation Spec — 52-Week High Momentum (George & Hwang 2004)

**File:** `strategy_52wkhigh.py` (class `Wk52HighAlgo`)
**Source:** Thomas J. George & Chuan-Yang Hwang (2004), "The 52-Week High
and Momentum Investing", *Journal of Finance* 59(5), pp. 313–336.
**Replication status:** verified rules; **documented non-replication** of
the paper's long-short claim on this universe/window (see §11).
**Spec scope:** all 3 modes in `MODE_REGISTRY`.
`PIT_MANAGED_UNIVERSE = True` — the strategy manages its own
point-in-time S&P 500 membership and is exempt from the runner's panel
trim.

## 1. Modes

| Mode | Long leg | Short leg | `n_long` | `longshort` |
|---|---|---|---|---|
| `52wkhigh_top10` | top decile by proximity (~50 stocks), equal weight | none | `"decile"` | False |
| `52wkhigh_top30` | top 30 by proximity, equal weight | none | `30` | False |
| `52wkhigh_longshort` | top decile, +0.5 total | bottom decile, −0.5 total | `"decile"` | True |

All three: monthly rebalance, `lookback = 252` trading days
(`LOOKBACK_TRADING_DAYS`), `index = "sp500"` PIT membership.
Registry tickers: `{"cash": None}` for every mode (long-only modes hold
no cash — uninvested weight sits at 0; the longshort mode is
dollar-neutral).

## 2. Universe (exact tickers and roles)

The traded universe is **dynamic**: the point-in-time S&P 500 membership
from `data.investable_universe.members_on("sp500", date)` at each
month-end. Prices come from `data/sp500_prices.parquet` (~503 tickers:
survivors + current members), loaded via `ensure_cache`, with column
names normalized `"." → "-"` (e.g. `BRK.B` → `BRK-B`).

Per-algorithm ticker roles: only `{"cash": None}` — all traded tickers
come from the PIT membership + price panel, not from the registry.
DATA_SOURCES declares yahoo: ["SPY"] (benchmark only) and
parquet: ["sp500_prices.parquet"].

**Coverage caveat (from file docstring):** delisted historical
constituents without price history cannot be picked or shorted — this
flatters all stock-picker modes (documented data-coverage gap; direction
ambiguous but likely upward for momentum: missing bankruptcies = dodged
losers).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from `sp500_prices.parquet` (1995+, adjusted
  closes per the cache builder). The strategy **ignores the runner panel
  entirely**: `run(S)` loads its own panel (`_load_panel()`, module-level
  cache).
- **PIT membership:** `members_on("sp500", t.date())` per month-end t —
  only members on that date are candidates.
- **Signal calendar:** monthly. Signal values are computed daily
  (causal rolling ratio, §4) and sampled at month-end via
  `resample("ME").last()`, re-labeled to the **last tradable day** of
  each calendar month (`groupby(to_period("M")).tail(1)` on rows with any
  data; values unchanged, labels only).
- **No lookahead:** `px.rolling(252, min_periods=252).max()` is strictly
  causal; `min_periods=252` means the warmup is NaN, never zero-filled.

## 4. Signal computation (per signal date T = month-end)

For each ticker c with price series P_c:

PROX_c(T) = P_c(T) / max{ P_c(d) : d ∈ last 252 trading days ending at T }

(the paper's nearness-to-52-week-high ratio). Requires 252 valid trading
days; fewer → NaN (not scored).

At each month-end T:
1. `cand` = tickers with non-NaN PROX at T that are PIT S&P 500 members
   on T. If empty → zero weights that month.
2. Rank `cand` by PROX descending.
3. `n` = `max(1, len(ranked)//10)` if `n_long == "decile"`, else
   `min(30, len(ranked))`.
4. Long leg = top-n tickers; longshort additionally shorts the bottom-n.

## 5. Portfolio construction (per signal date T)

- **Long-only modes:** each of the n long names gets 1/n. All other
  tickers 0. (The strategy may hold cash implicitly — no cash ticker is
  used; residual weight is simply 0.)
- **Longshort mode:** each long name gets +0.5/n, each short name −0.5/n
  — dollar-neutral, the paper's high-minus-low spread analog with
  monthly (K=1) rebalance.
- Diagnostics per month-end stored in `algo._diag[T]`:
  `n_pit`, `n_long` (+ `n_short` for longshort).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Proximity ties in the ranking | `sort_values(ascending=False)` with pandas' **default (unstable) quicksort** — **tie order is NOT deterministic across processes/pandas versions**. ⚠️ KNOWN LATENT BUG: per py314 migration notes, 52wkhigh has massive signal ties (PROX == 1.0 for every stock at a fresh 52-week high) and `sort_values` tie-breaking changed between pandas versions. Deterministic tie-breaking is a §4.3 review item — do NOT assume a tie order when reimplementing. |
| Decile size | `len(ranked)//10` (floor), minimum 1 |
| Empty candidate set | zero weights for the month (no fallback) |

## 7. Gates/filters

None beyond PIT membership and the 252-day data requirement. No
formation skip (follows the paper — the ratio is dated at formation, D3),
no penny-stock or size filter (unlike the paper's CRSP ex-<$5 screen, D2),
no volatility filter.

## 8. Warmup, validity, and start of track record

- **Warmup:** 252 trading days before the first scorable month-end, plus
  one month to trade the first signal (`compute_valid_start_date`):
  first scorable day → first month-end at/after it → **+1 month**.
- `run_daily_direct` starts the reported track record at that date
  (`prices_daily.loc[start:]`); B forward-filled from the monthly grid.
- Reference start: **1996-01-31** (parquet panel starts 1995).
- **Panel contract:** EXEMPT — `PIT_MANAGED_UNIVERSE = True` (in code).
  The runner must hand this strategy the untrimmed panel or nothing at
  all; the strategy loads its own price/membership data and computes
  signals on full history. The runner's `dropna(how="any")` pre-trim
  must NOT be applied (it cannot be meaningfully applied to a
  PIT-managed universe anyway). No code follow-up needed — the exemption
  attribute is already declared.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at the last tradable day of each
  month. The full book is re-formed every month (K=1 holding period).
- **Signal → execution:** Convention A — weights decided at close T
  recorded at T; the runner's `B.shift(1)` applies the one-trading-day
  execution lag (effective T+1, no lookahead).
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

At month-end T, suppose 502 PIT members have valid PROX. Top decile:
n = 502//10 = 50. `52wkhigh_top10` → 50 names at 2% each.
`52wkhigh_top30` → top 30 names at 1/30 ≈ 3.33% each.
`52wkhigh_longshort` → top 50 at +1% each, bottom 50 at −1% each
(+0.5/−0.5 per leg). If a month has only 480 valid names, n = 48.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
window 1996-01-31 → 2026-10-09:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `52wkhigh_top10` | 7.83% | 0.47 | −50.04% |
| `52wkhigh_top30` | 8.02% | 0.49 | −50.49% |
| `52wkhigh_longshort` | −8.07% | −0.59 | −93.07% |

**Documented non-replication:** the paper's long-short high-minus-low
decile earned ~+0.45%/mo (~5.4%/yr, t~4.6) on 1963–2001 CRSP; on the
S&P 500 PIT 1996–2026 window the D10-minus-D1 next-month spread is
−0.84%/mo in aggregate — violently regime-dependent: −1.29%/mo
1996–2003, −3.04%/mo 2004–2012, **+1.94%/mo 2013–2026**. The anomaly is
dead-to-inverted on large-cap PIT 1996–2012 and strongly alive
2013–2026. The file docstring's older validation figures (e.g. top10
9.06% / 0.53 / −48.12%) predate the current run and are superseded —
the table above is the reference.

## 12. Known deviations from the paper

1. **Holding period:** paper holds 6 months (overlapping portfolios);
   we rebalance monthly (K=1) for comparability with the library's other
   stock pickers — the paper's own tables show the effect is not
   holding-period-sensitive (D1).
2. **Universe:** S&P 500 PIT large-caps vs the paper's all-CRSP ex-<$5 /
   bottom-NYSE-size-decile (D2).
3. **No formation skip:** the paper's ratio uses the current price with
   no skip; we follow the paper (D3).
4. **Gross of costs**, as in the paper (D4).

## 13. Pseudocode

```
INPUT: none from runner — load P = sp500_prices.parquet (own cache, 1995+ daily)
M = last tradable day of each calendar month in P
PROX[c] = P[c] / P[c].rolling(252, min_periods=252).max()     # strictly causal; warmup NaN
sample PROX at month-ends → PROX_m
for each month-end T in M:
    pit = members_on("sp500", T.date())
    cand = {c : PROX_m[c,T] non-NaN and c in pit}
    if cand empty:  emit zero weights; continue
    ranked = cand sorted by PROX descending        # ⚠ ties: pandas default quicksort — NOT deterministic (§6)
    n = max(1, len(ranked)//10)  (decile modes)  or  min(30, len(ranked))
    top = first n of ranked
    if longonly:  w[c] = 1/n for c in top
    else:         w[c] = +0.5/n for c in top;  w[c] = −0.5/n for last n of ranked
    emit w at T
start track record at first scorable month-end + 1 month (§8); forward-fill daily;
each month's weights effective from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

## Quarantined modes (Oct 31, 2026)

52wkhigh_longshort moved to `research/sandbox/sandbox_strategy_52wkhigh.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
