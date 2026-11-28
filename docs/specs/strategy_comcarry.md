# Implementation Spec — Commodity Carry / Term-Structure Momentum (ETF Proxy)

**File:** `strategy_comcarry.py` (class `ComCarry`)
**Source:** Koijen, Moskowitz, Pedersen & Vrugt (2018, RFS), "Carry";
Gorton & Rouwenhorst (2006); Fuertes, Miffre & Rallis (2010, JBF).
**Replication status:** LABELED ETF-PRICE PROXY — NOT the papers'
futures construction. No futures-curve data exists in this repo
(verified 2026-10-11: ETF daily closes only; FMP futures endpoints
refused connection). Do not attribute this implementation's results to
Koijen et al. / Gorton–Rouwenhorst.
**Spec scope:** all 3 modes of `ComCarry`.

## 1. Modes

| Mode | Style | Rule |
|---|---|---|
| `carry_xs_longonly` | Cross-sectional, long-only | Long the top-3 ETFs by basis (basis > 0 only), equal-weight; remainder → BIL |
| `carry_xs_longshort` | Cross-sectional, long/short | Long top-2 / short bottom-2 by basis, ±0.25 per name (gross 1.0, dollar-neutral); no BIL leg |
| `carry_regime` | Broad carry regime | If mean 3-month basis across the basket > 0 → equal-weight 7-ETF basket; else 100% BIL |

Shared parameters:

| Parameter | Value |
|---|---|
| Near leg | 63 trading days (~3m) |
| Far leg | 252 trading days (~12m) |
| TOP_N (XS long-only) | 3 |
| LS_N (XS long-short, per leg) | 2 |
| Per-name LS weight | ±0.25 (gross 1.0) |
| min history per signal | 257 trading days (FAR + 5) |
| Transaction cost (strategy's own engine) | 2 bps half-turnover |
| gamma (passed to the shared engine) | `stock_pit.GAMMA` |

## 2. Universe (exact tickers and roles)

| Role | Tickers |
|---|---|
| Basket (carry-sorted) | `DBC, GSG, USO` (broad/energy rolling-futures), `DBA, DBB` (ag/base metals), `GLD, SLV` (physical metals — near-zero roll, control leg) |
| Cash | `BIL` |

The basket phases in as ETFs list (GLD 2004-11; DBC/GSG/USO 2006;
DBA/DBB 2007-01); early-period rows sort fewer names — labeled, not
padded. `BIL` is the cash leg (XS long-only remainder and regime
fallback); the long-short mode holds no cash by construction.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from `data/taa_prices.csv`, read by the
  strategy itself (`self.run()` ignores the runner's panel argument).
  The frame is sorted and forward-filled (`ffill()` — leading NaNs
  remain NaN).
- **Signal calendar:** `trading_calendar.month_end(px, "last")` month-end
  dates; for each month-end T the signal uses `d = max(index ≤ T)` (last
  trading day on or before T) and history `px.loc[:d]`.
- **Point-in-time:** the basis at T uses only closes ≤ d; the near/far
  returns use `hist.iloc[-1]`, `hist.iloc[-1-63]`, `hist.iloc[-1-252]`.
- The strategy's `run()` signature accepts `S` but never uses it — all
  data comes from the CSV.

## 4. Signal computation (per signal date T)

Let `p0 = close(d)`, `p_near = close(d − 63)`, `p_far = close(d − 252)`
(trading-day offsets, not calendar).

For each basket ETF i with valid data:

- `ret_63d(i) = p0(i)/p_near(i) − 1`
- `ret_252d(i) = p0(i)/p_far(i) − 1`
- **`basis_i(T) = ret_63d(i) − ret_252d(i)/4`**

Positive basis = near-term strength consistent with positive roll
(backwardation signature); negative = contango signature. ETFs with any
NaN leg are dropped from that month's ranking (only ETFs present in
`basis.index` and in the basket are ranked).

Signal requirements per T: at least 257 rows of history (`len(hist) <
FAR + 5` → skip, no emission); at least one valid basis value.

**Mode rules:**

- **xs_longonly:** rank basis descending; `longs` = first 3 names with
  `basis > 0` (strictly positive). If any: each long gets `1/len(longs)`;
  `BIL = 1 − len(longs)/len(longs)` = the remainder (0 if 3 longs). If
  none: 100% BIL.
- **xs_longshort:** requires ≥ 4 names with valid basis
  (`len(basis) >= 2*LS_N`); else 100% BIL. Longs = top-2 at +0.25 each;
  shorts = bottom-2 at −0.25 each. Gross 1.0, net 0. No BIL leg.
- **regime:** if `mean(basis) > 0` (strict): equal-weight `1/len(basis)`
  across all valid-basis names; else 100% BIL.

## 5. Portfolio construction (per signal date T)

- Monthly target-weight frame `B_m` indexed by month-end, columns =
  basket + BIL, initialized to 0.
- xs_longonly / regime: long-only weights summing to 1.0 (with BIL as
  the slack).
- xs_longshort: ±0.25 legs; the engine notes "signed weights supported
  (per-leg renormalization)".
- Months with insufficient history keep the zero row (no positions).
- **Execution (strategy's own design):** `stock_pit.execute_next_open`
  with opens := closes — i.e. next-close (T+1 close) execution with
  2 bps half-turnover cost. The ETF panel has no opens, so opens are set
  equal to closes.
- **Library reporting path:** the runner IGNORES `res.equity_net` and
  recomputes returns from the returned `B_d`/`X_d` with its standard
  Convention-A `B.shift(1)` (see §11 — the two paths differ slightly).

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| Basis ranking ties | `sort_values(ascending=False)` — pandas default (quicksort, not stable); exact ties are measure-zero on real data |
| basis > 0 gate (long-only) | Strict; exactly 0.0 does not qualify |
| Regime gate | `mean(basis) > 0` strict; exactly 0 → BIL |
| < 4 valid names (long-short) | Fall back to 100% BIL (no partial book) |
| No positive-basis names (long-only) | 100% BIL |
| Insufficient history (< 257 rows) | Zero row; the ffill in B_d carries the previous month's weights forward |
| Short rebate | None — the shared engine gives no rebate on short legs (documented assumption) |

## 7. Gates/filters

- The regime mode's broad-carry gate IS the strategy (mean basis > 0).
- No volatility, drawdown, or correlation filters.

## 8. Warmup, validity, and start of track record

- Warmup = 257 trading days of history per signal; the basket phases in
  as ETFs list, so the effective backtest start is 2005-12-01 (the
  then-available 4–5 ETF subset; full 7-ETF basket from 2008-01).
- **Panel contract: DEFAULT — with an exemption note.** The strategy is
  self-loading: `run()` reads `data/taa_prices.csv` directly and ignores
  the runner's panel, so the runner's pre-trim is harmless (it operates
  on a panel the strategy never reads). Setting `SELF_LOADING = True`
  would make this explicit; the attribute is not currently set — a
  possible code follow-up, not required for correctness. No panel-contract
  harm exists either way.
- No `min_history_months` subtlety beyond the 257-day gate (the
  constructor passes `min_history_months=14` to `Algo`, unused by the
  signal path).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at each month-end signal.
- **Strategy's own execution:** next-close (T+1 close) via
  `execute_next_open(px, px, B_m, gamma)` with 2 bps half-turnover.
- **Between signals:** `B_d = B_m.reindex(px.index, method="ffill")` —
  weights held constant between month-ends.
- **Library path:** the runner applies Convention A (`B.shift(1)` on the
  returned daily frames), which earns the signal-day→next-close return
  the strategy's own engine deliberately skips, and ignores the 2 bps
  costs. The published library numbers (§11) follow the runner path.

## 10. Worked example (illustrative)

At month-end T, suppose the valid 63d/252d returns give:

| ETF | ret_63d | ret_252d | basis = 63d − 252d/4 |
|---|---|---|---|
| USO | +12.0% | +20.0% | +7.00% |
| DBC | +6.0% | +12.0% | +3.00% |
| GLD | +2.0% | +16.0% | −2.00% |
| DBA | +1.0% | −8.0% | +3.00% |
| DBB | −3.0% | −4.0% | −2.00% |

- `carry_xs_longonly`: top-3 positive = USO (7.0), DBC (3.0), DBA (3.0;
  tie broken by pandas order) → 33.33% each, BIL 0.
- `carry_xs_longshort`: longs USO/DBC at +0.25; shorts GLD/DBB at −0.25.
- `carry_regime`: mean basis = +1.4% > 0 → 20% each of the 5.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**
(runner path: Convention-A recomputation from the strategy's B_d/X_d):

- `carry_xs_longonly`: **11.15% CAGR / 0.64 Sharpe / −48.98% MaxDD**
  (2005-12-01 → 2026-10-17).
- `carry_xs_longshort`: **2.46% CAGR / 0.20 Sharpe / −41.36% MaxDD**
  (2005-12-01 → 2026-10-17).
- `carry_regime`: **6.04% CAGR / 0.54 Sharpe / −38.04% MaxDD**
  (2005-12-01 → 2026-10-17).

Cross-check (Oct 18, 2026 smoke run of the strategy's OWN engine,
next-close + 2 bps, data through 2026-10-18): long-only 9.90%/0.51/−57.39%,
long-short 0.93%/0.12/−49.91%, regime 5.88%/0.46/−40.51%. The gap to the
runner numbers is the execution/timing difference documented in §5/§9
(the runner earns the signal-day→T+1 return and ignores the 2 bps cost),
plus data-vintage drift. The file docstring's Oct-11 validation figures
(10.34%/0.53/−56.89% long-only, etc.) are a prior data vintage — do not
quote them as current.

## 12. Known deviations from the papers

1. **ETF proxy, not futures:** basis is measured on rolling-futures ETF
   prices, not the futures curve. Roll yield is inferred, not observed.
2. **No curve data:** backwardation/contango is a signature in the price
   path, not a measured curve shape.
3. **GLD/SLV control legs** are a library addition (physical metals have
   near-zero roll).
4. **Execution:** next-close + 2 bps (strategy design); the library's
   published numbers use the runner's Convention-A recomputation (§9).
5. **No short rebate** on the long-short mode.

## 13. Pseudocode

```
INPUT: daily closes from data/taa_prices.csv for basket + BIL (self-loaded)
M = month-end dates ("last" trading day of each month)
B_m = zeros(index=M, columns=basket+BIL)
for each T in M:
    d = last trading day ≤ T; hist = closes ≤ d
    if len(hist) < 257: continue
    for i in basket with valid data:
        basis[i] = (P(d)/P(d-63) - 1) - (P(d)/P(d-252) - 1)/4
    drop NaN
    if mode == xs_longonly:
        longs = top-3 of basis desc with basis > 0
        B_m[T, longs] = 1/len(longs); B_m[T, BIL] = 1 - sum  (or 1.0 if none)
    elif mode == xs_longshort:
        if len(basis) >= 4: B_m[T, top2] = +0.25; B_m[T, bottom2] = -0.25
        else: B_m[T, BIL] = 1.0
    else:  # regime
        if mean(basis) > 0: B_m[T, basis.index] = 1/len(basis)
        else: B_m[T, BIL] = 1.0
# Strategy's own engine: eq, turnover = execute_next_open(px, px, B_m, gamma)
#   (next-close execution, 2bps half-turnover)
# Runner path: B_d = B_m ffilled to daily; rets = (B_d.shift(1)*(X_d-1)).sum(1)
```
