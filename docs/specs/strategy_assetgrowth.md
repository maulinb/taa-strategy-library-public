# Implementation Spec — Asset Growth Anomaly (Cooper, Gulen & Schill 2008)

**File:** `strategy_assetgrowth.py` (class `AssetGrowth`)
**Source:** Cooper, M.J., Gulen, H. & Schill, M.J. (2008), "Asset Growth and the
Cross-Section of Stock Returns", *Journal of Finance* 63(4): 1609–1651.
**Replication status:** labeled reconstruction (NOT verified replication).
**Spec scope:** both modes in `MODE_PARAMS` (`MODE_REGISTRY` maps mode name → the
`AssetGrowth` class; `from_registry` reads parameters from `MODE_PARAMS`).
`PIT_MANAGED_UNIVERSE = True` — the strategy manages its own point-in-time S&P 500
membership and self-loads its panels; it is exempt from the runner's panel trim.

## 1. Modes

| Mode | `sleeve` | Construction |
|---|---|---|
| `assetgrowth_ls` | `"ls"` | Long lowest-growth decile / short highest-growth decile, 0.5/0.5 dollar-neutral |
| `assetgrowth_long` | `"long"` | Long-only lowest-growth quintile, equal weight, fully invested |

Both: annual June formation; the annual cohort rides all year. Registry tickers:
`{"cash": None}` for every mode (no fixed tickers — the universe is dynamic PIT
membership).

## 2. Universe (exact tickers and roles)

The traded universe is **dynamic**: point-in-time S&P 500 membership from
`data.investable_universe.members_on("sp500", date)` at each June formation date,
intersected with tickers present in both the price panel and the fundamentals
panel. No fixed ticker list; per-algorithm roles are only `{"cash": None}`.

**Coverage caveat (from file docstring):** delisted ever-members missing from FMP
history cannot be traded — reported CAGRs are UPPER BOUNDS (survivorship/PIT
note).

## 3. Data inputs and point-in-time timing

- **Prices:** `data/sp500_ohlcv.parquet` (self-loaded via `ensure_cache`; ~786
  S&P 500 names from 2015): `Close` and `Open`. The runner panel is **ignored**
  (`run(S=None)` signature).
- **Fundamentals:** `data/fundamentals_ttm_pit.parquet` (self-loaded): PIT
  quarterly balance sheets; `ta` = total assets. Both `ta[T]` and `ta[T−12m]`
  are the latest quarterly values with `acceptedDate <= T` — strictly
  point-in-time.
- **Signal calendar:** monthly month-ends (`trading_calendar.month_end(closes, "last")` —
  last trading days); formation happens only on **June** month-ends with `T >= months[12]`
  (at least 12 months of fund history so the T−12m comparison exists). (FIX 2026-11-14,
  #17: was `resample("ME").last()` — calendar labels.)
- **No lookahead:** growth uses only PIT-published balance sheets; June formation
  mirrors the paper's "6-months-after-fiscal-year-end" spirit (stale, public data).

## 4. Signal computation (per formation date T = June month-end)

For each June T (T ≥ 13th panel month):

1. `members` = PIT S&P 500 members at T present in both the closes and the
   fundamentals columns. If empty → no signal.
2. `T12 = months[months.get_loc(T) − 12]` (positional — calendar arithmetic would KeyError
   on trading-day labels); `ta0 = ta[T]`, `ta1 = ta[T12]` (reindexed to members).
3. `g = ta0/ta1 − 1`, keeping only finite values with `ta0 > 0` and `ta1 > 0`.
   Coverage `(n_members, n_valid)` is recorded per T in `_coverage`.
4. If `len(g) < 20` → no signal (thin cross-section guard).
5. **LS mode:** `lo = 10th percentile of g`, `hi = 90th percentile of g`
   (`g.quantile(0.1/0.9)`); `longs = g[g <= lo]`, `shorts = g[g >= hi]`
   (boundary ties go to BOTH legs). If both non-empty:
   `B[T, longs] = 0.5/len(longs)`, `B[T, shorts] = −0.5/len(shorts)`.
6. **Long-only mode:** `q20 = 20th percentile`; `longs = g[g <= q20]`;
   `B[T, longs] = 1.0/len(longs)` if non-empty.

Decile/quintile breakpoints are computed on our own cross-section (not NYSE
breakpoints — a labeled deviation).

## 5. Portfolio construction (per formation date T)

- **LS:** dollar-neutral 0.5/−0.5 across the two deciles, equal-weighted within
  each decile. No costs, no financing (paper-style short; the engine evolves
  wealth as `1 + Σ w_i·(rel_i − 1)` with cash at zero).
- **Long-only:** fully-invested equal-weight quintile.
- The annual cohort is held unchanged until the next June formation (annual
  portfolio riding).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Decile membership | `g <= lo` / `g >= hi` — a print exactly on the quantile boundary is included in that leg (both legs if `lo == hi`) |
| Thin cross-section | `< 20` valid growth prints → skip the formation entirely |
| NaN/non-positive `ta` | dropped before sorting (not zero-filled) |

## 7. Gates/filters

- PIT membership gate ( tradable = member on T with price + fundamentals).
- `len(g) < 20` → skip. No other filters.

## 8. Warmup, validity, and start of track record

- **Warmup:** 12 months of fundamentals history (formations start at the 13th
  panel month); the price panel starts 2015, so the first formation is
  June 2016 (reference track records start 2017-06-30/2017-07-03 after
  execution lags).
- **Validity:** a formation month with no members, < 20 valid prints, or empty
  legs emits zero weights (skipped, not filled).
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True` — EXEMPT from
  the runner's pre-trim. The strategy self-loads `sp500_ohlcv.parquet` and
  `fundamentals_ttm_pit.parquet` and ignores the runner panel, so the pre-trim
  cannot destroy anything it needs. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** annual (June formation; the cohort rides 12 months).
- **LS mode (`_run_ls`):** monthly weights forward-filled to daily (`B_m.reindex(
  daily).ffill()`), Convention A — `B_d[t]` carries the signal decided at close t
  and the runner's `B.shift(1)` applies the one-day execution lag (the Oct 13
  audit removed a double-shift here). No costs. Leading flat period trimmed for
  clean CAGR dating.
- **Long-only mode (`_run_open`):** honest **next-open** execution with 2bps
  half-turnover cost (`GAMMA = 0.0002`):
  - Signal at month-end T trades at the **open** of the next trading day
    (`searchsorted(T, side="right")`).
  - Daily loop: overnight the old book earns close→open (`b_hat·o_rel` + implicit
    cash); on trade days the drifted book is renormalized, the target is
    renormalized to sum 1 (names with non-finite open/close zeroed), half-turnover
    `|w − b_open|.sum()/2` is charged `gamma × turnover`, then the new book earns
    open→close with per-step drift renormalization.
  - Equity trimmed to the first trade date.
  - Execution accounting (FIX 2026-11-14, #177 / Pattern-A #100): the
    runner-facing `X_d` encodes the EXACT honest daily return uniformly
    (`X = 1 + R / w_sum`, `w_sum` = shifted-weight sum), so the runner's
    `(B.shift(1)*(X-1))` reproduces the honest equity to machine precision
    (verified: terminal ratio 1.000000, max daily diff 1.4e-17,
    `n_cash_mismatch_days = 0`). The LS sleeve needs no encoding
    (Convention-A B/X already runner-consistent).

## 10. Worked example

June 2024 formation (illustrative): 480 PIT members with valid growth prints.
`lo` = 10th percentile = −4.2%, `hi` = 90th percentile = +18.7%.
- LS: 48 stocks with g ≤ −4.2% each get +0.5/48 ≈ +1.042%; 48 stocks with
  g ≥ +18.7% each get −0.5/48 ≈ −1.042%. Net 0, gross 1.0.
- Long-only: 96 stocks with g ≤ 20th percentile (+1.1%) each get 1/96 ≈ 1.042%.
The cohort is held until June 2025 (LS: evaluated daily at close; long-only:
traded once at the next open after the June-2024 signal, then ridden).

## 11. Reference results (for validation, not for fitting)

Nov 14, 2026 runner trial (frozen Nov 10 snapshot, post-fix #17 and post
fill-aware-X fix #177; `data/final_summary_report.strategy_assetgrowth.csv`).
Pre-fix (Oct 17, 2026 full-library run): ls 0.09% / 0.02 / −15.50%, long
10.51% / 0.53 / −39.44%. Expect decay vs the paper's ~13%/yr EW spread
(1968–2003): our window is 2016+ large caps.

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `assetgrowth_ls` | 2017-06-30 → 2026-10-09 | 0.06% | 0.01 | −15.77% |
| `assetgrowth_long` | 2017-07-03 → 2026-10-09 | 11.35% | 0.58 | −38.99% |

(Sharpe here is the runner's CAGR/vol definition; the honest `_metrics`
Sharpe for `assetgrowth_long` is 0.65. Strategy-specific validation file:
`data/assetgrowth_validation_20261012.csv`.)

## 12. Known deviations from the paper

1. Asset growth from **quarterly** PIT balance sheets (`ta[T]/ta[T−12m] − 1`) vs
   the paper's annual Compustat.
2. June formation on the latest PIT quarter vs the paper's 6-months-after-fiscal-
   year-end timing (same spirit).
3. PIT S&P 500 large-cap universe vs the paper's NYSE/AMEX/NASDAQ broad sample
   (expect a weaker spread); own cross-section breakpoints vs NYSE breakpoints.
4. LS leg has no costs (paper short); long-only uses honest next-open with 2bps.

## 13. Pseudocode

```
INPUT: closes/opens from sp500_ohlcv.parquet; ta panel from fundamentals_ttm_pit.parquet
months = last trading days of closes (trading_calendar.month_end, FIX 2026-11-14 #17)
for each June month-end T with T >= months[12]:
    members = PIT sp500 members at T ∩ closes.columns ∩ ta.columns
    T12 = months[months.get_loc(T)-12]; g = ta[T]/ta[T12] - 1 over members; keep finite with ta>0 both ends
    if len(g) < 20: continue
    if mode == ls:
        lo, hi = quantile(g, 0.1), quantile(g, 0.9)
        B[T, g<=lo] = +0.5/count; B[T, g>=hi] = -0.5/count
    else:
        q20 = quantile(g, 0.2)
        B[T, g<=q20] = 1.0/count
# LS execution: B_d = B_m ffill to daily; trim leading zeros;
#               equity via AlgoResult, Convention A (runner shifts)
# Long execution: trade each signal at next open; 2bps half-turnover;
#               overnight close->open on old book, intraday open->close on new;
#               per-step drift renormalization; trim to first trade
```
