# Implementation Spec — I-XTSM: Improved Cross-Asset Time-Series Momentum

**File:** `strategy_ixtsm.py` (class `IXTSM`)
**Source:** Xu, Li, Singh & Park (2025), "Cross-Asset Time-Series
Momentum Strategy: A New Perspective," *Accounting & Finance*
65(3):2387-2419 (SSRN 4424602); foundational version Fernandez-Perez,
Indriawan, Tse & Xu (2022), *Journal of Banking & Finance*.
**Replication status:** LABELED RECONSTRUCTION — the rule follows the
documented I-XTSM spec (sign × sign, both-positive long, 1m primary /
1–12m extended, industrial-metals profitability driver); the SSRN PDF
delivery was blocked and the Wiley version is paywalled, so the paper's
exact internals are unverified.
**Spec scope:** the three registry modes of `IXTSM_MODE_REGISTRY`.

## 1. Modes

| Mode | `lookback_m` | `metals_gate` | Rule |
|---|---|---|---|
| `ixtsm_1m` | 1 | No | Long SPY iff SPY 1m return > 0 AND OVX 1m change < 0; else SHY |
| `ixtsm_12m` | 12 | No | Same gate with 12-month lookbacks on both legs |
| `ixtsm_metals` | 1 | Yes | `ixtsm_1m` AND DBB 1m return > 0 required for the long leg |

All three are long-only (100% SPY / 100% SHY). The paper's long/short
construction is NOT implemented (library long-only convention).

## 2. Universe (exact tickers and roles)

Per-mode ticker roles (shared `_TICKERS` dict, identical for all three
modes):

| Role | Ticker |
|---|---|
| `equity` | SPY |
| `cash` | SHY (dashboard convention: 3m T-bill proxy) |
| `oilvol` | ^OVX (CBOE Crude Oil Volatility Index) |
| `metals` | DBB (Invesco DB Base Metals — tradable proxy for the paper's GSCI Industrial Metals, Bloomberg-only) |

Note: DBB is in the panel (and in the trim) for ALL modes, including
the two that don't use it (§8).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for SPY/SHY; ^OVX and DBB levels. OVX data
  starts 2007-05-10 (verified in the shared panel).
- **Signal calendar:** actual last trading-day month-ends
  (`groupby(to_period("M")).tail(1)`, deduplicated); the equity and OVX
  legs are intersected onto the same month-end calendar.
- **Execution:** month-end signal, applied the next trading day
  (Convention A + runner shift). No lookahead.
- **Costs:** none modeled (the paper reports robustness to costs; the
  backtest has no haircut).
- **Self-load path:** `run(None)` loads SPY/SHY from
  `taa_prices.csv`, ^OVX from `ovx_cache.csv`, DBB from `dbb_cache.csv`
  (all via `ensure_cache`).

## 4. Signal computation (per month-end T)

Let k = `lookback_m` (1 or 12).

r(T) = SPY month-end pct_change(k)   # past k-month equity return
o(T) = ^OVX month-end pct_change(k)  # past k-month OVX change
m(T) = DBB  month-end pct_change(k)  # metals mode only

- If r(T) or o(T) is NaN → emit all-zero weights for T (inactive
  month; never forward-filled into a position).
- `long_ok = (r > 0) and (o < 0)` — BOTH strict inequalities. This is
  the paper's `sign(past stock return) × sign(−past OVX change)` with
  the long taken only when both legs are positive.
- Metals mode: `long_ok` additionally requires m(T) non-NaN and
  `m > 0`.
- `long_ok` → 100% SPY; otherwise → 100% SHY.

## 5. Portfolio construction

- Binary 100/0: SPY or SHY. Weights are emitted only on months with a
  valid signal; the daily frame starts at the first valid signal
  (`first_sig`), so there is no zero-filled warmup in the track
  record.
- Monthly weights forward-filled across the daily index (Convention A).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Long gate | Strict `r > 0` AND strict `o < 0`; equality on either leg → SHY |
| Metals gate | Strict `m > 0`; NaN → SHY |
| NaN inputs | All-zero (inactive) month — not SHY, not forward-filled |
| Paper's both-negative short leg | Not implemented (long-only) |

## 7. Warmup, validity, and start of track record

- First signal needs k month-ends of joint SPY/^OVX history.
  ^OVX starts 2007-05-10 → first live month-ends: **2007-06-30**
  (1m modes) / **2008-05-31** (12m mode), matching the file docstring.
- `min_history_months=1` (the class-level value is nominal; the real
  gate is the NaN-skip in §4 plus the panel trim in §8).
- If no valid signal exists at all → `ValueError`.

## 8. Panel contract

**DEFAULT trim.** `IXTSM` does NOT override `Algo.prepare_panel` and
its `run()` does NOT strip — it relies entirely on the runner's default
`dropna(how="any")` over the per-mode panel. The runner's per-run
tickers come from `DATA_SOURCES["yahoo"]` = `[DBB, SHY, SPY, ^OVX]`,
so the common-valid trim binds on **^OVX (2007-05-10)** — consistent
with the documented 2007-06-30 / 2008-05-31 first signals. DBB
(2007-01-05) is trimmed for all modes even though only `ixtsm_metals`
uses it; it does not bind because ^OVX starts later. The 1m/12m return
legs are therefore computed on post-trim history (no warmup-history
issue: the trim date and the signal's data start coincide at ^OVX
inception).

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly (signal evaluated at each month-end; the
  position is held all month — the strategy only ever holds one of two
  100% positions, so "rebalance" months with no signal change hold).
- **Signal → execution:** Convention A; runner's `B.shift(1)` puts the
  position on from the next trading day.
- **Between signals:** forward-filled daily.

## 10. Worked example

`ixtsm_1m`, month-end T: SPY 1m return +3.2% (> 0), ^OVX 1m change
−8.5% (< 0) → 100% SPY for the next month. If instead ^OVX 1m change
were +4.0% → 100% SHY. `ixtsm_metals` with the same readings but DBB
1m −1.2% → 100% SHY (metals gate fails).

## 11. Reference results (for validation, not for fitting)

From the file docstring (directional validation vs plain TSMOM at the
same lookback; strategy-specific file `data/ixtsm_validation.csv`):

- `ixtsm_1m`: **6.72% CAGR / 0.76 Sharpe / −24.53% MaxDD**
  (2007-06-29 → 2026-10-09) vs plain 1m TSMOM
  6.74% / 0.55 / −33.00%. Sharpe uplift +38%.
- `ixtsm_12m`: **9.07% / 1.02 / −15.70%**
  (2008-05-30 → 2026-10-09) vs plain 12m TSMOM
  10.97% / 0.74 / −33.72%. Sharpe uplift +38%.
- `ixtsm_metals`: **5.39% / 0.74 / −21.12%** — most selective (long
  1339/4851 days); the AND-gate construction is the library's own.

The paper claims ~45% Sharpe uplift on 25 global portfolios
1990–2023; our single-asset SPY check lands at +38% for both horizons
— same direction and order of magnitude. **Directional validation, not
a verified replication.**

## 12. Known deviations from the paper / write-up

1. **Single-asset SPY** instead of the paper's 25 global equity
   portfolios.
2. **Long-only with SHY** instead of the paper's long/short
   construction.
3. **DBB ETF proxy** for GSCI Industrial Metals (Bloomberg-only).
4. **No transaction-cost haircut** in the backtest.
5. Monthly month-end cadence per the paper's monthly formation.

## 13. Pseudocode

```
INPUT: daily closes for SPY, SHY, ^OVX (, DBB), trimmed to common valid (>= 2007-05-10)
M = last trading-day month-ends; intersect SPY and ^OVX calendars
for each month-end T in M (k = lookback_m):
    r = SPY.pct_change(k) at T;  o = ^OVX.pct_change(k) at T
    if r or o is NaN: emit zero weights; continue
    long_ok = (r > 0) and (o < 0)
    if metals_gate: long_ok = long_ok and DBB.pct_change(k) at T > 0 (non-NaN)
    w = 100% SPY if long_ok else 100% SHY
    emit w as decision weights for T   # Convention A; runner shifts +1
track record starts at first month-end with non-zero weights
```
