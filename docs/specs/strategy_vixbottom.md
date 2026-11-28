# Implementation Spec — VIX-Quantile Bottom ("buy fear" re-entry, Giot 2005)

**File:** `strategy_vixbottom.py` (class `VIXBottom`)
**Source:** Giot, P. (2005), "Relationships between implied volatility
indexes and stock index returns," Journal of Portfolio Management 31(3):
extremely high VIX levels signal oversold markets and attractive buying
opportunities. Corroboration: Banerjee, Doran & Peterson (2007, JBF);
Chung et al. (2011).
**Replication status:** labeled reconstruction — the 90th/50th percentile
thresholds and the hysteresis band are OUR packaging of Giot's documented
regularity, not his specification (his paper is a relationship study,
not a packaged backtest).
**Spec scope:** the `VIXBottom` class and its single registry mode
`vixbottom_quantile`.

## 1. Modes

| Mode | `enter_q` | `exit_q` | `lookback` |
|---|---|---|---|
| `vixbottom_quantile` | 0.90 | 0.50 | 252 trading days |

Ticker roles: `{"equity": "SPY", "cash": "BIL", "vix": "^VIX"}`.

## 2. Universe (exact tickers and roles)

- **equity:** `SPY` — held when the fear trigger fires (100%).
- **cash:** `BIL` — held otherwise (100%).
- **vix:** `^VIX` — signal input only, never held.
- The book is always 100% in exactly one of SPY/BIL.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for SPY and BIL (from the runner
  panel, via `strip_until_all_tickers_valid`).
- **VIX: downloaded LIVE inside the run.** `_load_vix` calls
  `yf.download("^VIX", start=<panel start − 400 business days>)` on every
  `_compute_daily_weights` call, takes the Close, and reindexes to the
  price index with ffill. This is a network dependency inside the signal
  path (unlike the cache-backed VIX legs of vapswitch/vixbackward) —
  offline runs fail here.
- **Thresholds (daily, PIT):** enter_thr(t) = trailing-252-trading-day
  90th percentile of VIX (`rolling(252, min_periods=252).quantile(0.90)`);
  exit_thr(t) = trailing-252d 50th percentile. Both strictly trailing.
- **Panel contract:** no `prepare_panel` override; `run()` =
  `strip_until_all_tickers_valid` → `run_daily_direct` (runner default
  panel) + the live yfinance VIX download.

## 4. Signal computation — daily hysteresis state machine

State ∈ {0 = in BIL, 1 = in SPY}, starts 0. For each trading day d in
chronological order:

- If enter_thr(d) is NaN (fewer than 252 VIX observations) → position 0.
- If state == 0 and VIX(d) **>** enter_thr(d) → state = 1 (fear extreme =
  buy).
- Elif state == 1 and VIX(d) **<** exit_thr(d) → state = 0 (fear gone =
  exit).
- Between the bands: hold the current position (no whipsaw).

Comparisons are strict on both edges: VIX == 90th pct does NOT enter;
VIX == 50th pct does NOT exit.

## 5. Portfolio construction

- Daily decision book B: 100% SPY where state == 1, else 100% BIL
  (columns = investable = [BIL, SPY] sorted).
- `run_daily_direct`:
  1. `B_d = B.shift(1).reindex(px.index).fillna(0.0)` — see §8 flag.
  2. Any all-zero row (the first row after the shift, plus the warmup
     head) is set to 100% BIL.
  3. `AlgoResult(X_d, B_d)`.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Enter | strict `VIX > 90th pct` |
| Exit | strict `VIX < 50th pct` |
| Inside the band | hold current position (hysteresis) |
| Warmup (< 252 VIX obs) | position 0 → BIL |

## 7. Warmup, validity, and start of track record

- `min_history_days = lookback + 5 = 257`.
- `compute_valid_start_date` = `px.index[252]` of the SPY/BIL panel
  (dropna'd) — the 253rd valid daily row. (Note: this uses the panel's
  own index, not the VIX download's; the VIX download starts 400
  business days earlier so the 252d quantiles are valid from the panel
  start in practice.)
- Effective track record starts ≈ 253 trading days after SPY/BIL common
  inception.

## 8. Rebalance schedule and execution timing

- **Rebalance:** daily — the state machine is evaluated on every trading
  day's VIX close; positions flip only on band crossings.
- **CODE-BUG — double-lagged execution (flagged for the fix wave):**
  `run_daily_direct` applies `B.shift(1)` INSIDE the method
  (`B_d = B.shift(1)...`), and the runner/`AlgoResult._recalculate`
  applies Convention-A `B.shift(1)` AGAIN. Net effect: the decision made
  at close T is recorded in B_d at T+1 and earns returns from T+2 —
  **one extra day of lag** vs the library's t+1 convention. The
  docstring's A3 ("signals on daily closes applied next trading day
  (shift(1))") describes only the inner shift and does not account for
  the runner's shift. This is the same double-lag pattern fixed in
  vapswitch (#139) and vixbackward (#102); vixbottom still has the inner
  shift. A builder replicating the intended "next trading day"
  execution should remove the inner `.shift(1)` and let Convention A
  apply the single lag — but the SPEC documents the code AS-IS (t+2).

## 9. Worked example

VIX closes: 90th-pct trailing threshold = 28.0, 50th-pct = 18.5.
Day 1: VIX 31.2 > 28.0 → enter → decision 100% SPY (code as-is:
effective in the book at T+2 via the double shift).
Day 40: VIX 17.9 < 18.5 → exit → decision 100% BIL.
Days 2–39: VIX oscillates 20–27 (inside the band) → hold SPY throughout.

## 10. Reference results (for validation, not for fitting)

- Docstring: "not yet validated vs paper figures" — no published
  backtest exists for this packaging (Giot 2005 is a relationship
  study). `main()` additionally reports StoneX-style forward-12m
  returns after VIX-30+ days (diagnostic, not a strategy result).
- Strategy-specific data pointer: `data/bestfolio_october_episodes.csv`.

## 11. Known deviations from the source

1. The 90th/50th percentile thresholds are our packaging (A1), not
   Giot's specification.
2. The hysteresis band is our design to avoid whipsaw (A2); a
   single-threshold version would trade far more.
3. ETF implementation (SPY/BIL); ^VIX from yfinance (A3).
4. Execution timing: intended next-trading-day; code as-is executes at
   t+2 (see §8 CODE-BUG).

## 12. Pseudocode (AS-IS, including the double shift)

```
INPUT: daily closes SPY, BIL (runner panel); daily ^VIX via yfinance download
enter_thr = VIX.rolling(252, min_periods=252).quantile(0.90)   # daily, PIT
exit_thr  = VIX.rolling(252, min_periods=252).quantile(0.50)
state = 0
for each trading day d:
    if enter_thr(d) is NaN: pos[d] = 0; continue
    if state == 0 and VIX(d) > enter_thr(d): state = 1
    elif state == 1 and VIX(d) < exit_thr(d): state = 0
    pos[d] = state
B[d] = 100% SPY if pos[d]==1 else 100% BIL
B_d = B.shift(1)                       # inner shift (CODE-BUG: runner shifts again => t+2)
B_d[all-zero rows] = 100% BIL
res = AlgoResult(X_d, B_d)
```

## 13. Panel contract and data dependencies

- **No `prepare_panel` override.** `run()` = `strip_until_all_tickers_valid`
  → `run_daily_direct`; VIX is fetched live from yfinance inside the
  signal path (network dependency; no cache).
- **yahoo** (declared): BIL, SPY, ^VIX.
- No FRED/FMP/parquet/csv dependencies.
