# Implementation Spec — Active Dual Momentum GTAA (Quantpedia, Beluska Apr 2026)

**File:** `strategy_quantpedia_gtaa.py` (class `QuantpediaGTAA`)
**Source:** Sona Beluska (Quantpedia), "Active Dual Momentum GTAA Strategy",
Apr 2026: https://quantpedia.com/active-dual-momentum-gtaa-strategy/ ;
Antonacci (2014, 2016) dual-momentum framework (conceptual basis).
Saved: `docs/literature/web/dmdualroc-quantpedia/paper-page.pdf`
(PDF snapshot, 2026-10-17).
**Replication status:** VERIFIED REPLICATION (rules fully specified in the
article). Paper reports the final 50/50 blend's "adjusted" Sharpe
(perf/stdev, no rf) and Calmar (perf/MaxDD) both "as close to 0.9" over
2008-02-21 → 2026-03-25 vs an equal-weight 9-ETF benchmark: ours
(paper window, gross of costs) 10.19% CAGR, paper-adj Sharpe 0.81, Calmar
0.66 vs paper's ~0.9/~0.9 — Sharpe close, Calmar softer (our MaxDD
−15.44% vs their implied ~11%).
**Spec scope:** all 3 modes in `QUANTPEDIA_GTAA_MODE_REGISTRY`.

## 1. Modes

| Mode | `sleeves` | Rule |
|---|---|---|
| `gtaa_blend` | `("fast", "slow")` | 50/50 blend of the 10-week and 25-week top-3 sleeves (the paper's FINAL recommended implementation) |
| `gtaa_10wk` | `("fast",)` | 10-week RoC sleeve only: top-3 by 50-day RoC, positive-RoC filter |
| `gtaa_25wk` | `("slow",)` | 25-week RoC sleeve only: top-3 by 125-day RoC, positive-RoC filter |

Registry tickers for every mode: identity map `{t: t for t in UNIVERSE}`
(roles are the tickers themselves).

## 2. Universe (exact tickers and roles)

Paper's universe, in paper order: **`SHY, IEF, UUP, GLD, USO, SPY, EFA, QQQ,
EEM`** (9 ETFs). Roles are per-ticker identity (no separate signal/cash
roles). Uninvested sleeve weight sits in **0%-rate cash** (the paper models
cash at 0%; uninvested weight earns nothing here too — NOT T-bills).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo): the 9 ETFs (from
  `data/taa_prices.csv` in the standalone path; the runner panel otherwise).
- **Internal panel:** `_panel()` reduces to
  `prices_daily[tickers].dropna(how="any")` — the **full common-history
  panel**; no zero-filling through warmup.
- **Momentum:** rate-of-change on daily closes —
  `roc_fast = px/px.shift(50) − 1` (10 trading weeks),
  `roc_slow = px/px.shift(125) − 1` (25 trading weeks). The paper uses
  weekly bars; the implementation approximates with 50/125 trading-day
  lookbacks (documented deviation, negligible difference).
- **Signal calendar:** **Wednesdays** (`weekday == 2`) on the common-valid
  panel index — the paper rebalances at Wednesday's close explicitly to
  dodge Monday/Friday holiday artifacts. No signal before the full 25-week
  (125-trading-day) history exists for all 9 ETFs
  (`if date < px.index[125]: continue`).

## 4. Signal computation (per Wednesday close T)

For each sleeve s ∈ {fast, slow} with RoC series `r = rocs[s].loc[T]`:

1. If any of the 9 RoCs is NaN at T → skip the sleeve that week.
2. `top = r.nlargest(3)`; **absolute-momentum filter:** `held =
   top[top > 0.0]` — a top-3 pick with negative (or exactly zero) RoC is
   NOT held; that sleeve's 1/3 weight sits in 0% cash.
3. Each held ETF receives `(1/n_sleeves) × (1/3)` added to `B[T]`
   (`nlargest` ties: pandas default quicksort — not stable; input order is
   the UNIVERSE paper order).
4. Final portfolio = 0.5 × fast sleeve + 0.5 × slow sleeve (for
   `gtaa_blend`); single-sleeve modes hold that sleeve at full weight.

## 5. Portfolio construction

Weekly Wednesday rows: each sleeve contributes up to 3 × 1/3 (filtered by
the positive-RoC rule); unfilled sleeve weight = 0% cash. Rows need not sum
to 1.0 — the residual is the 0%-cash position (by construction, never
asserted). Daily: the latest Wednesday signal is forward-filled
(`signals.reindex(combined).ffill()`), unshifted — Convention A; the
runner's `B.shift(1)` makes each Wednesday-close signal effective the next
trading day.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-3 RoC ties | `nlargest(3)` — pandas default quicksort, **not stable**; ties resolve by input column order (= paper UNIVERSE order). No explicit deterministic tie-break — flagged. |
| Absolute filter | Strict `> 0.0` — exactly 0.0 RoC is NOT held |
| Sleeve with any-NaN RoC at T | Whole sleeve skipped that week (its weight → 0% cash) |
| Non-Wednesday holidays | Signal uses Wednesdays present in the trading-day index |

## 7. Warmup, validity, and start of track record

- **125 trading days** (~25 weeks) of common history on all 9 ETFs before
  the first signal; no explicit `min_history_months` (Algo default 0).
- Binding constraint: **UUP inception Mar 2007 → first signal 2007-08-29**.
  The paper's final-strategy chart starts Feb 2008; our backtest starts
  when the data allows (documented deviation).
- `run_daily_direct` raises `ValueError` if no valid signal exists.
- **Panel contract:** no `prepare_panel` override, no
  `PIT_MANAGED_UNIVERSE` flag. The strategy consumes the runner's
  **default panel** but **additionally trims internally** to the
  common-valid panel (`dropna(how="any")`) before computing signals — a
  runner pre-trim is therefore harmless (idempotent). Panel contract
  effectively moot beyond the default.

## 8. Rebalance schedule and execution timing

- **Weekly**, at Wednesday's close. Fully rebalanced every week (both
  sleeves re-ranked; the blend re-averaged).
- **Signal → execution:** Wednesday-close signal → effective next trading
  day (runner `B.shift(1)`; the paper says "rebalanced at Wednesday's
  close" with execution timing unspecified — next-day is the library
  convention).
- Between Wednesdays the target weights are held constant (forward-fill);
  no intra-week trading.

## 9. Reference results (for validation, not for fitting)

From the docstring — full window **2007-08-29 → 2026-10-09** (library
metrics; "paper-adj" = the paper's perf/stdev and perf/MaxDD definitions):

| Mode | CAGR | Sharpe (library) | MaxDD |
|---|---|---|---|
| `gtaa_blend` | 11.91% | 0.916 | −15.44% |
| `gtaa_10wk` | 10.44% | 0.750 | −18.84% |
| `gtaa_25wk` | 13.13% | 0.949 | −24.28% |

Paper window 2008-02-21 → 2026-03-25: blend 10.19% CAGR, paper-adj Sharpe
0.81, Calmar 0.66 vs paper's ~0.9/~0.9 (Sharpe close, Calmar softer —
our MaxDD −15.44% vs their implied ~11%; gap sources: weekly bars vs
50/125 trading-day RoC, execution timing, sample end Mar 2026).
The blend beats both sleeves on MaxDD, as the paper claims.

Drawdown anatomy (blend, observed): COVID crash −15.44% (2020-02-25 →
2020-03-18, recovered 2020-08-03 — fast sleeve whipsawed the March
snapback); 2022 grinding bear −14.06% (2022-03-09 → 2022-12-19, recovered
2023-09-14 — 0%-cash convention was a real drag with T-bills at 4%+);
2010 chop −12.64% (2009-12-11 → 2010-08-26 — fast-clock whipsaw).

## 10. Known deviations from the paper

1. **50/125 trading-day RoC windows** instead of weekly bars (negligible
   difference).
2. **Explicit next-day execution shift** (paper silent on timing).
3. **Backtest starts 2007-08-29** (all-9-ETF 25-week history; UUP Mar 2007
   inception) vs the paper's Feb-2008 chart start.

## 11. Pseudocode

```
INPUT: daily adjusted closes for the 9 ETFs, reduced to the common-valid panel
roc_fast = px/px.shift(50) - 1;  roc_slow = px/px.shift(125) - 1
for each Wednesday T with >= 126 rows of history:
    B[T] = 0
    for s in sleeves(mode):                       # fast, slow
        r = rocs[s].loc[T];  if r.isna().any(): continue
        held = r.nlargest(3);  held = held[held > 0.0]     # strict absolute filter
        for t in held.index:  B[T][t] += (1/n_sleeves) * (1/3)
        # unfilled sleeve weight -> 0%-rate cash
DAILY: B_d = Wednesday signals forward-filled on trading days (unshifted);
       runner applies B.shift(1): Wednesday-close signal effective next trading day
```

**Ambiguity flags:**
- Top-3 ties use `nlargest` with unstable quicksort (no explicit
  deterministic tie-break documented in the file).
- The library Sharpe (0.916 for the blend) and the paper's "adjusted"
  Sharpe (0.81) are different definitions — do not mix them; the docstring
  keeps both and labels them.
