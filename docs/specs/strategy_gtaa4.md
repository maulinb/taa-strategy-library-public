# Implementation Spec — Faber GTAA (2006/2007 + Aggressive + Sahm-Gated Variants)

**File:** `strategy_gtaa4.py` (class `GlobalTacticalAssetAllocation`)
**Source:** Mebane T. Faber (2006/2007), "A Quantitative Approach to
Tactical Asset Allocation" (SSRN 962461); aggressive top-X variants in
the AllocateSmartly style; Sahm-gated twins per Maulin's 2026-10-15
decision (ticket #78; research `research/beargate_reentry/`).
**Replication status:** verified.
**Spec scope:** the `GlobalTacticalAssetAllocation` class and all 8
registry modes (4 base + 4 auto-generated Sahm twins).

## 1. Modes

| Mode | Assets | `lookback_months` | `top_x` | `relative_ranking_period` | Sahm gate |
|---|---|---|---|---|---|
| `gtaa_5_original` | VFINX, VGTSX, VFITX, PCRIX, VGSIX | 10 | None (equal-weight) | None | No |
| `gtaa_top3_aggr` | 9-asset aggressive list¹ | 10 | 3 | None (full lookback) | No |
| `gtaa_top6_aggr` | 9-asset aggressive list¹ | 10 | 6 | None (full lookback) | No |
| `gtaa_top3_modern_1m` | 9-asset aggressive list¹ | 10 | 3 | 1 (1-month ranking) | No |
| `gtaa_5_original_sahm` | as `gtaa_5_original` | 10 | None | None | **Yes** |
| `gtaa_top3_aggr_sahm` | as `gtaa_top3_aggr` | 10 | 3 | None | **Yes** |
| `gtaa_top6_aggr_sahm` | as `gtaa_top6_aggr` | 10 | 6 | None | **Yes** |
| `gtaa_top3_modern_1m_sahm` | as `gtaa_top3_modern_1m` | 10 | 3 | 1 | **Yes** |

¹ Aggressive 9-asset list: VFINX, NAESX, VGTSX, VEIEX, VGSIX, PCRIX,
VUSTX, VFITX, VIPSX.

The `_sahm` twins are generated programmatically from the base modes
(`sahm_gate=True` appended to the config; labels suffixed
"(Sahm-gated)"). **Note (Oct 2026):** three redundant GTAA-5 modes
(`gtaa_5_faber_update`, `gtaa_5_modern_1m`, `gtaa_5_modern_3m`) were
**removed** — they were byte-identical to `gtaa_5_original` because
`relative_ranking_period` is dead code when `top_x=None`.

## 2. Universe (exact tickers and roles)

| Role | Ticker (all modes) |
|---|---|
| `safe_asset` | VFISX |

`"assets"` in each registry entry is a ticker-list universe, not a role
(stated in the code comment). The 2006/2007 mutual-fund tickers are
Faber's originals: VFINX (US stocks), VGTSX (foreign stocks), VFITX
(intermediate Treasuries), PCRIX (commodities), VGSIX (REITs).

`DATA_SOURCES` yahoo names: NAESX, PCRIX, VEIEX, VFINX, VFISX, VFITX,
VGSIX, VGTSX, VIPSX, VUSTX, ^GSPC.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (mutual-fund NAVs, adjusted).
  `run()` reindexes to the required columns, ffill's, and slices from
  the first date where ALL required tickers have data.
- **Signal calendar:** rebalance dates = last trading day of each month
  (`groupby(index.to_period("M")).tail(1)` on valid rows) — not calendar
  month-ends.
- **Absolute filter:** for signal date t, `sma = mean` of the trailing
  `21 × lookback_months` **daily** closes (210 trading days); passing =
  `curr[a] > sma[a]` — strict `>`, on daily closes (not month-end
  SMAs). Warmup: `len(hist) < 21 × lookback_months` → month skipped.
- **Relative ranking:**
  - Full-lookback (original 2006/2007): `rets = curr / hist.iloc[−210] − 1`.
  - Modern 1-month: `rets = curr / hist.iloc[−21] − 1`
    (`shift_days = relative_ranking_period × 21`).
- No macro inputs except the Sahm gate (§7).

## 4. Signal computation (per signal month-end t)

**Step 1 — absolute momentum filter:** `passing = [a : curr[a] >
mean(last 210 daily closes)]` (strict).

**Step 2 — defensive decision:**
- Base modes: `is_defensive = not passing` → **100% VFISX**.
- Sahm twins: if no assets pass, the defensive move is gated —
  `is_defensive = sahm_trigger_at(t)` (Sahm Rule ≥ 0.5 on monthly UNRATE
  with one-month release lag, from `data/sahm_gate.py`; precomputed on
  the rebalance dates). If the gate blocks the defensive move,
  `passing = ALL assets` (risk-on: select from the full universe,
  bypassing the trend filter).

**Step 3 — weighting:**
- `top_x=None` (GTAA-5): each passing asset gets `1/len(assets) = 20%`;
  the remainder `rem = 1 − Σw` (the non-passers' share) is added to
  VFISX: `B[safe] += max(0, round(rem, 4))`.
- `top_x` set: rank `passing` by the §3 relative return, take the top
  `top_x` (`sort_values(ascending=False).head(top_x)`), each gets
  `1/top_x`; any remainder (fewer than `top_x` passers) → VFISX via the
  same `rem` rule.

## 5. Portfolio construction

- **Fixed-shares drift engine (daily):** between month-ends, weights are
  NOT held constant — they drift with daily returns (`curr_w × X`,
  renormalized to sum 1). On each signal month-end the portfolio is
  rebalanced to the monthly target **on that date**.
- Monthly targets sum to 1.0 by construction (sleeve weights + `rem` to
  the safe asset).
- **REVIEW 2026-10-10 fix:** the old `B_monthly.shift(1)` delayed every
  month-end signal by a full month (January's signal held during March).
  Removed: the signal at month-end t applies to month t+1, and the
  runner's `B.shift(1)` handles the 1-day execution lag. The validation
  numbers in §11 are POST-FIX.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Absolute filter | Strict `curr > 210-day mean`; equality → fails (defensive) |
| Defensive trigger | Zero passers → 100% VFISX (base); Sahm twins additionally require Sahm ≥ 0.5 |
| Relative ranking | `sort_values(ascending=False).head(top_x)` on the ranking return — **pandas default quicksort is not stable; ties among equal returns break arbitrarily (flagged for reviewer)** |
| Remainder | `max(0, round(1 − Σw, 4))` → safe asset |
| Warmup | Fewer than 210 daily rows → month skipped |

## 7. Sahm recession gate (`*_sahm` modes only)

Per ticket #78 (Maulin's 2026-10-15 decision): the twin is **identical**
to its base mode except the defensive trigger is gated by the Sahm Rule
recession indicator (`data/sahm_gate.py`: Sahm ≥ 0.5 on monthly UNRATE,
one-month release lag). The strategy goes 100% to the safe asset only
when **no assets pass the trend filter AND the Sahm Rule signals a
recession**; otherwise it stays risk-on (selecting from the full
universe). Research (`research/beargate_reentry/`, Oct 2026): +0.7pp to
+3.7pp CAGR across the 10 defensive algos, ~80% fewer false defensive
months, at the cost of halved crisis hit rate. Base modes are untouched.

## 8. Warmup, validity, and start of track record

- Absolute filter needs 210 daily closes (~10 months); the first signal
  lands ~10 months into the panel.
- `run()` slices the panel to the first date where all required tickers
  have data (matches the standalone start date).

## 9. Panel contract (Oct 18, 2026)

**DEFAULT panel contract** — the class does not override
`Algo.prepare_panel`. The runner pre-trims to the common valid period;
`run()` additionally reindexes to required columns, ffill's, and slices
from the first all-valid date (coincides with the pre-trim). Warmup
(210-day filter, full-lookback ranking) is computed on the trimmed
panel.

## 10. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, to the §4 targets, applied on the
  signal month-end in the drift engine; the runner's `B.shift(1)` gives
  the one-trading-day execution lag.
- Between month-ends: weights drift with market returns (fixed-shares
  style), renormalized daily.
- **Costs:** none modeled.

## 11. Reference results (for validation, not for fitting)

POST-FIX (off-by-one-month signal lag removed), Oct 10 2026, window
2008-06-02 → 2026-10-09:

- `gtaa_5_original`: **4.66% CAGR / 0.5457 Sharpe / −21.15% MaxDD**
  (pre-fix lagged: 4.94% / 0.5352 / −26.34% — do not use).
- `gtaa_top3_aggr`: **9.14% / 0.709 / −27.53%**
- `gtaa_top6_aggr`: **7.91% / 0.797 / −18.86%**
- `gtaa_top3_modern_1m`: **7.42% / 0.638 / −24.70%**
- Benchmarks (same window): SPY B&H 11.85% / 0.60 / −50.7%;
  SPY-200D 9.79% / 0.78 / −24.4%.
- No paper figure on file for the original GTAA-5.

## 12. Known deviations from Faber (2006/2007)

1. **Safe asset VFISX** (short-term Treasury mutual fund) vs the
   paper's T-bills.
2. **"1-month ranking" label** is not from the paper — Faber's 2013
   update uses the average of 1/3/6/12-month returns; ours uses the
   1-month return only.
3. **Aggressive variants use 9 assets** vs the paper's 13-asset
   universe.
4. **Drift engine:** weights drift with returns between rebalances
   rather than being held at constant targets.
5. **Sahm-gated twins** are a library extension (#78, Oct 2026), not
   Faber's.

## 13. Pseudocode

```
INPUT: daily NAV panel P (runner pre-trimmed — §9)
S = P[required].ffill(), sliced from first all-valid date
R = last trading day of each calendar month in S
sahm_trig = sahm_trigger_at(R)                        # sahm modes only
for each signal date t in R:
    hist = S.loc[:t];  if len(hist) < 210:  continue
    sma = hist.tail(210).mean();  curr = S.loc[t]
    passing = [a in assets : curr[a] > sma[a]]          # strict
    is_def = not passing
    if sahm_gate and is_def:
        is_def = sahm_trig.get(t, False)
        if not is_def:  passing = list(assets)          # risk-on, full universe
    if is_def:  emit {VFISX: 1.0};  continue
    if top_x is None:   sel = passing;            denom = len(assets)
    elif ranking == full: sel = top_x by curr/hist.iloc[-210]-1 over passing
    else:               sel = top_x by curr/hist.iloc[-21]-1  over passing
    w[a] = 1/denom for a in sel   (denom = top_x if set else len(assets))
    w[VFISX] += max(0, round(1 - sum(w), 4))
    emit w for t
# daily fixed-shares drift engine:
curr_w = 0
for each trading day d in S:
    if d in targets:  curr_w = targets[d]
    else:             curr_w = curr_w * X(d);  curr_w /= sum(curr_w)
    B_d[d] = curr_w
runner applies B.shift(1) for the execution lag
```

**MAINTENANCE NOTE FOR AI AGENTS:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching sections above; stale docs are
worse than no docs; mark "needs review" over wrong.
