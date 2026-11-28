# Implementation Spec — SectorDef: Defensive/Cyclical Sector Spread + Sector P/E Rotation

**File:** `strategy_sectordef.py` (class `SectorDefAlgo`)
**Source:** Original research — defensive/cyclical sector spread with 6m
momentum selection + sector P/E rotation (Oct 10, 2026). No paper.
**Replication status:** n/a (original research).
**Spec scope:** all 5 registry modes.

## 1. Modes

| Mode | Rule | Per-mode parameters |
|---|---|---|
| `secdef_spread_ls` | Long/short spread: long top-2 defensive (XLU/XLP/XLV) by 6m momentum / short bottom-2 cyclical (XLE/XLF/XLI) by 6m momentum, dollar-neutral | N_LONG=2, N_SHORT=2, MOM_LB_D=126, MOM_MIN_D=120, needs_bil=False |
| `secdef_spread_lo` | Long-only: top-2 defensive by 6m momentum; remainder in BIL | N_LONG=2, needs_bil=True |
| `secdef_spread_reframed` | Like spread_ls, but the short bottom-2 cyclical leg is taken ONLY in defensive regimes (SPY month-end close < 200-day MA, PIT); in bull regimes the book holds the long defensive leg only | N_LONG=2, N_SHORT=2, gated_short=True, needs_bil=False |
| `secdef_perotation` | Equal-weight the 3 cheapest sectors by sector P/E z-score | N_CHEAP=3, PE_HIST_Y=10, PE_MIN_Y=7, needs_bil=False |
| `secdef_combined` | Top-3 by average of cheapness-rank and defensive-rank | N_CHEAP=3, needs_bil=False |

Shared: 2 bps cost on turnover, next-trading-day execution (Convention A),
monthly rebalance. Verdict (docstring, Oct 10 2026 validation): DOCUMENTED
NEGATIVE — no mode beats SPY or EW-11.

## 2. Universe (exact tickers and roles)

**Sector panel (11 SPDR ETFs):**
`XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY, XLRE`
(daily closes from `data/sector_etf_prices_11.parquet`; `load_sector_panel()`;
falls back to runner panel if it carries all 11, else
`data_loader.load_prices_with_fallback`).

**Group roles (module-level, per-algorithm):**
- Defensive: `XLU, XLP, XLV`
- Cyclical: `XLE, XLF, XLI`
- Neutral (never picked by any rule): `XLB, XLC, XLK, XLY, XLRE`

**Per-algorithm ticker roles** (`_TICKERS`, referenced by every registry entry):
| Role | Ticker | Used by |
|---|---|---|
| `cash` | `BIL` | `secdef_spread_lo` remainder leg (only mode with `needs_bil=True`) |

SPY is used only as the regime-gate input for `secdef_spread_reframed`
(preferred from the supplied runner panel, else `load_prices_with_fallback`).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes of the 11 sector ETFs (self-loaded
  parquet; runner panel used only if it carries all 11).
- **Sector P/E (perotation/combined modes):** `data/sector_pe_cache.csv`
  (via `ensure_cache`, portable #122). Pipeline in `load_pe_zscores()`:
  FMP sector median ANNUAL P/E, positive values only, mapped to ETF tickers
  via `SECTOR_TO_ETF`; group median by fiscal year; z-score vs trailing
  10-year window (min 7 years: `rolling(10, min_periods=7)`); fiscal-year Y
  vintage assigned to **March Y+1 month-end** (PIT-safe, 10-Ks filed by
  then) and forward-filled monthly. Current partial year excluded.
- **Momentum (§4):** 6-month total return at each month-end =
  `pct_change(MOM_LB_D // 21)` = `pct_change(6)` on month-end closes
  (`month_end(..., "last")`), BUT NaN unless ≥120 daily observations in the
  trailing 126 trading days (`MOM_MIN_D=120`).
- **Eligibility:** an ETF is pickable only once it has 126 trading days of
  history (`eligible_mask`: `rolling(126, min_periods=126).count()`,
  ffilled to month-ends) — never backfilled. (XLC pickable from ~2018-12,
  XLRE from ~2016-04.)
- All signal inputs are causal through the signal month-end.

## 4. Signal computation (per month-end T)

### Spread modes (`build_spread_weights`)

Longs: defensive ETFs that are eligible AND have a valid 6m momentum read;
take the top N_LONG=2 by 6m momentum → each gets **+0.5/2 = +0.25**.
Requires ≥2 such longs, else no signal that month.

Shorts (spread_ls always; spread_reframed only when the regime gate is ON):
bottom N_SHORT=2 of the cyclical group by 6m momentum (ascending) →
each gets **−0.5/2 = −0.25**. Requires ≥2 valid cyclical shorts.

- spread_lo: long-only (`long_only=True`) — no shorts; remainder in BIL.
- spread_reframed gate: `gate(T) = True` iff SPY month-end close < 200-day
  MA (both PIT); when the gate lookup fails (NaN MA), the gate defaults to
  **True** (short leg ON — follow the code: `short_gate.get(dt, True)`).

### P/E rotation (`build_perotation_weights`)

Candidates: eligible ETFs with a valid z-score at T; need ≥N_CHEAP=3.
Pick the 3 with the **lowest z-score** (cheapest vs own 10yr history) →
each **1/3**.

### Combined (`build_combined_weights`)

Same candidates; defensive-rank: defensive=1, cyclical=3, neutral=2
(`def_rank` mapping); `r_val = z.rank()` (1=cheapest), `r_def = def_rank.rank()`;
score = (r_val + r_def)/2; pick top 3 by score → each 1/3.

After building: months with `|Bm|` row-sum ≤ 1e-12 are dropped
(`Bm = Bm[(Bm.abs().sum(axis=1) > 1e-12)]`), so the strategy's first signal
is the first nonzero-weight month — do NOT strip to XLC inception (the
code comment is explicit: eligibility is handled per-date inside the
builders).

## 5. Portfolio construction

`run_daily_direct(prices_daily)`:
- `_prepare()` builds `_px` (11-ETF daily panel) and `_Bm` (monthly weights);
  cached on the instance.
- **spread_lo only** (`needs_bil=True`): adds a BIL column to the price
  panel (from the supplied panel or disk), sets `Bm[BIL] = 1 − Bm[11 ETFs].sum(axis=1)`,
  and starts at `max(first signal, first BIL date)`.
- Daily: `B_d` = month-end weights ffilled to daily (Convention A —
  decision at close t, execution via the single `B_d.shift(1)`, the runner's
  convention; fixed Oct 13 2026, was double-shifted).
- Costs: `turnover = B_exec.diff().abs().sum(axis=1) / 2.0` (half-turnover);
  `port = Σ B_exec × (X_d − 1) − turnover × 0.0002`. I.e. **2 bps on
  half-turnover** (equivalent to 1 bp on full |Δw|). The docstring says
  "2bps turnover cost" — follow the code (§11).
- Returns an `AlgoResult` with `res.turnover_`, `res.port_rets_`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule (code) |
|---|---|
| Momentum ranking ties | `sort_values()` ascending/descending — pandas default (quicksort, not stable); unspecified for exact ties |
| Long count | Strict top-2 of eligible-with-valid-mom defensives; <2 → no longs that month |
| Short count | <2 valid cyclical shorts → no shorts that month (LS mode) |
| Reframed gate NaN | Defaults to **short leg ON** (`short_gate.get(dt, True)`) |
| P/E z ties | `sort_values()` / `.rank()` pandas defaults |

## 7. Warmup, validity, and start of track record

- Class-level: `min_history_months=7`.
- Effective warmup: 126 trading days of daily prices for eligibility
  (eligibility rule) + 120 daily obs for a valid momentum read + ≥6 month-end
  bars for the 6-month ROC. In practice the first live month is bounded by
  momentum availability on the earliest ETF vintages.
- First signal = first month with nonzero weights (`_Bm.index[0]`); earlier
  months are dropped, not zero-filled. For spread_lo, also bounded by BIL's
  first date.

## 8. Rebalance schedule and execution timing

- **Monthly rebalance** at month-end closes; weights held constant
  (ffilled) through the month.
- **Execution:** Convention A — month-end decision weights apply from the
  next trading day (`B_d.shift(1)`); no lookahead.
- **Turnover:** 2 bps on half-turnover charged at rebalance (monthly).

## 9. Panel contract

- The strategy does NOT override `Algo.prepare_panel`.
- `_prepare()` uses the runner's `prices_daily` ONLY if it carries all 11
  sector ETFs; otherwise it self-loads `data/sector_etf_prices_11.parquet`
  (full history). The runner's default trim-to-common-valid-period would
  apply to a passed-in panel, but since the strategy prefers its own
  full-history panel, the contract is effectively **moot** for the sector
  leg. BIL (spread_lo) and SPY (reframed gate) are taken from the supplied
  panel when available, else downloaded via `data_loader`.
- Note the explicit code contract: do NOT `strip_until_all_tickers_valid`
  on the 11-ETF panel (that would start the record at XLC inception 2018);
  eligibility is per-date inside the signal builders.

## 10. Reference results (for validation, not for fitting)

Measured 2026-10-10, monthly, 2 bps, next-trading-day execution:

| Mode | Window | CAGR | Sharpe | MaxDD | beta vs SPY |
|---|---|---|---|---|---|
| `secdef_spread_ls` | 1999-06 → 2026-10 | −1.37% | −0.15 | −38.3% | −0.25 |
| `secdef_spread_lo` | 2007-05 → 2026-10 | 4.61% | 0.60 | −19.4% | 0.30 |
| `secdef_perotation` | 2002-04 → 2026-10 | 4.14% | 0.23 | −55.2% | 0.84 |
| `secdef_combined` | 2002-04 → 2026-10 | 5.08% | 0.32 | −49.9% | 0.72 |
| `secdef_spread_reframed` | — | **not recorded in docstring — re-run before quoting** | | | |

Benchmarks (same validation): SPY buy-and-hold 1993→2026: 10.87% / 0.59 / −55.2%;
EW-11 sectors 1998→2026: 7.94% / 0.50 / −44.9%.
Docstring verdict: DOCUMENTED NEGATIVE.

## 11. Known deviations and ambiguity flags

1. **Cost wording vs code:** docstring says "2bps turnover cost"; the code
   charges 2 bps on HALF-turnover (`/2.0`), i.e. 1 bp on full |Δw|. Follow
   the code (this matches the library's stock_pit GAMMA convention).
2. **Reframed-mode numbers absent:** `secdef_spread_reframed` (Oct 2026
   addition, approach B) has no recorded validation figures — do not quote
   the LS/LO numbers for it.
3. **Gate default:** when the SPY 200-day MA is unavailable, the reframed
   short gate defaults to ON (shorts taken) — documented here; not stated
   in the file docstring.
4. Original research: all group definitions, lookbacks, and pick counts are
   OUR SPEC (see docstring "Our deviations: n/a - original research").
5. Sibling `strategy_defcyc.py` covers the same theme with different
   mechanics (constituent-level indexes, annual rebalance, SPY/BIL timing)
   — cross-reference, do not merge.

## 12. Pseudocode

```
INPUT: daily closes of 11 sector ETFs (parquet), sector P/E z-scores (PIT, monthly)
mom6(T)  = month-end close pct_change(6); NaN unless >=120 daily obs in trailing 126d
elig(T)  = ETF has >=126 trading days of history at T
# spread modes, per month-end T:
d = eligible defensives with valid mom6 at T; c = eligible cyclicals with valid mom6 at T
if |d| >= 2:
    longs = top-2 of d by mom6 -> +0.25 each
    if mode in (spread_ls) or (reframed AND (SPY close < 200d MA, default True)):
        if |c| >= 2: shorts = bottom-2 of c by mom6 -> -0.25 each
# spread_lo: no shorts; BIL = 1 - sum(longs)
# perotation: candidates = eligible with valid z; if >=3: cheapest 3 by z -> 1/3 each
# combined: score = (rank(z) + rank(def_rank))/2; top-3 -> 1/3 each
drop all-zero months; ffill monthly weights to daily
Convention A: execute B_d shifted by 1 trading day
cost = 0.0002 * |d(B_exec)| / 2
```
