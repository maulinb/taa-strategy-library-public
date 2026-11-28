# Implementation Spec — CommoditySat / DefensiveRotation 50/50 Blend

**File:** `strategy_commsat_defrot.py` (class `CommSatDefRot`)
**Source:** ORIGINAL RESEARCH — ensemble discovered by exhaustive
weighted-combination search conducted 2026-10-12 (362,100 pair × weight
combos + 10,000 smart 3-ways over 426 strategies; 5,186 combos cleared
dSharpe > 0.15 and 5y-rolling win rate > 70%). Not a replication of any
published paper; the two components are cited individually below.
**Replication status:** original research (n/a).
**Spec scope:** the modes `commsat_defrot_5050` and
`commsat_defrot_5050_ext` (Nov 24, 2026; same sleeves/weights/formula,
per-sleeve panels — see §8).

## 1. Modes

| Mode | Sleeve 1 | Sleeve 2 | Blend |
|---|---|---|---|
| `commsat_defrot_5050` | `CommoditySatellite` / `commsat_8020` (weight 0.5) | `DefensiveRotation` / `defrot_default` (weight 0.5) | Fixed 50/50 daily-rebalanced return blend |
| `commsat_defrot_5050_ext` | same sleeves | same sleeves | Same 50/50 formula; per-sleeve panels → track record from 2009-04-30 |

The sleeve weights must sum to 1.0 (hard `ValueError` otherwise). The
sleeve modes are pinned to the search (`commsat_8020`, `defrot_default`);
changing a sleeve mode invalidates the SOURCE validation numbers.

## 2. Universe (exact tickers and roles)

The blend holds no direct positions. Ticker roles are per-sleeve:

| Sleeve | Universe |
|---|---|
| CommoditySat | `SPY` / `AGG` (core), `DBC` / `GLD` / `USO` (satellite pool) |
| DefensiveRotation | `IEF`, `TIP`, `BIL` (best of the three by trailing 12m total return, monthly; no stocks by design) |

For data provisioning the blend declares
`self.tickers = ["SPY","AGG","DBC","GLD","USO","IEF","TIP","BIL"]`
(the union of the sleeve universes).

## 3. Data inputs and point-in-time timing

- **Prices:** the runner's panel for the 8 tickers, passed to each
  sleeve's `run_daily_direct(prices_daily)`. Each sleeve strips to its
  own universe internally. For the `_ext` mode the blend additionally
  subsets to each sleeve's own universe in `_run_sleeve` (per-sleeve
  panels; §8).
- **Point-in-time:** each sleeve computes its signals strictly from data
  available at its own decision points; the blend only averages realized
  returns — no lookahead at the blend level. Next-open execution is
  handled inside each sleeve.

## 4. Signal computation (per signal date T)

The blend computes no signals of its own. Per sleeve:

- **CommoditySat** (`commsat_8020`): 80/20 core-satellite (core 60%
  SPY/40% AGG); satellite holds top-2 of DBC/GLD/USO by
  z(12m momentum) − z(36m reversal) + z(36m skewness), 50/50 of the
  sleeve. See `strategy_commsat.md` §4 for the exact rule.
- **DefensiveRotation** (`defrot_default`): each month-end hold 100% of
  whichever of IEF/TIP/BIL had the highest trailing 12-month total
  return.

**Blend step** (in `_run_sleeve` / `run_daily_direct`):
1. Run each sleeve independently: `res = sleeve.run_daily_direct(prices)`.
2. Extract the sleeve's daily price relatives with Convention A applied:
   `r = (res.B.shift(1) × (res.X − 1)).sum(1) + 1.0`. The `shift(1)` is
   applied HERE at extraction — using `res.r` directly would let each
   sleeve's month-end signals earn the signal day's own return (a 1-day
   lookahead inside the blend; fixed 2026-10-13).
3. Inner-join the sleeves on common dates (sorted). Sleeves have
   different warmups (CommoditySat 37 months, DefensiveRotation 13
   months); the overlap starts at CommoditySat's inception.
4. `blended = Σ_sleeve w × r_aligned` (fillna(1.0) after reindex — a
   missing sleeve day contributes a flat day, not a zero).

## 5. Portfolio construction (per signal date T)

- Synthetic single-asset `AlgoResult`: `X = blended` price relatives in
  a one-column frame (`COMMSAT_DEFROT_BLEND`), `B = 1.0` — so the
  runner's return recomputation reproduces the blended returns exactly.
- Daily return blending (not weight blending): the sleeves have
  different universes and different rebalance clocks, so weight-level
  blending is undefined. Rebalanced daily at fixed 50/50.
- Both sleeves rebalance monthly with low turnover, so gross ≈ net of
  the 2 bps cost haircut used in the search.

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| Sleeve tie-breaking | Inherited from each sleeve's own spec (commsat: score ties; defrot: 12m-return ties → pandas `idxmax`, first in column order) |
| No common dates across sleeves | `RuntimeError` (fail loudly) |
| Sleeve weights ≠ 1.0 | `ValueError` at construction |
| Missing sleeve day after reindex | Treated as flat (1.0), not zero |
| Sleeve weight configs | Fixed in the mode registry; changing them creates a new mode |

## 7. Gates/filters

None at the blend level. Component-level: the commsat satellite's
z-score selection and the defrot 12m-momentum rotation are the only
selection mechanisms.

## 8. Warmup, validity, and start of track record

- The blend's track record starts at the inner-join overlap of the two
  sleeves' valid returns — dominated by the CommoditySat sleeve's
  37-month warmup. CSV start: 2010-05-31 (see the panel-contract note
  below for why it is not 2009-04).
- **Panel contract (Oct 18, 2026): OVERRIDE — the blend needs the FULL
  untrimmed panel.** The mechanism: the blend declares 8 tickers
  including BIL, so the runner's default pre-trim cuts the panel to
  BIL's inception (2007-05-30). That destroys the 2006-04 → 2007-05
  USO/DBC history the CommoditySat sleeve's 36-month indicators
  legitimately need — delaying the sleeve's first live signal from
  2009-04-30 (its standalone start) to 2010-05-31 and silently changing
  every signal that reaches into the trimmed region. The standalone
  `commsat_8020` (5-ticker universe, no BIL) is unaffected — the harm
  comes from the blend's wider declared universe, a bucket-(c)→(b)
  interaction. Each sleeve already trims its own track record
  (`compute_valid_start_date`), so handing the blend the full panel is
  safe. **Implemented Nov 24, 2026 for the `_ext` mode only:**
  `CommSatDefRot.prepare_panel` returns the panel untrimmed when
  `self.mode` ends with `_ext`, and `_run_sleeve` subsets to the
  sleeve's own universe (`sleeve.investable`) before calling
  `run_daily_direct` — per-sleeve panels, exactly as the
  defensive-extension audit proved them. The original mode keeps the
  default contract (bit-identical; verified: blend daily returns
  identical to the original on all 4,301 overlap days).
- **Honest limit (Nov 24, 2026):** Apr 2009 is the end of the line for
  this blend without new data. The commsat sleeve's 37-month warmup is
  bound by USO (first valid 2006-04-10); no pre-2006 crude-oil series
  exists in-panel (GSG 2006-07-21, PDBC 2014-11-07; no CL=F crude
  future, no OIL/BNO/DBO/UCO ETF). A crude proxy would buy at most the
  Feb–Apr 2009 months (next binder DBC, 2006-02-06) and there is no
  legitimate instrument to buy them with.

## 9. Rebalance schedule and execution timing

- **Sleeve rebalance:** monthly, each on its own clock.
- **Blend:** fixed 50/50 weights applied to realized daily sleeve
  returns, rebalanced daily (i.e. the blend is a daily-rebalanced
  50/50 of the two sleeve return streams).
- **Execution timing:** Convention A at the sleeve-extraction level
  (`B.shift(1)` in `_run_sleeve`); the synthetic `B = 1.0` frame earns
  the blended return directly.

## 10. Worked example (illustrative)

On day d: commsat sleeve daily gross return = 1.003 (+0.30%),
defrot sleeve = 0.999 (−0.10%). Blended = 0.5×1.003 + 0.5×0.999 = 1.001
(+0.10%). The synthetic asset's price relative for d is 1.001 with
weight 1.0. Over the validation window this averaging is what compresses
the MaxDD to −9.3%: a bad commodity day is typically offset by a
flat-to-positive ballast day and vice versa.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**:

- `commsat_defrot_5050`: **6.98% CAGR / 1.30 Sharpe / −9.09% MaxDD**
  (2010-05-31 → 2026-10-16).

- `commsat_defrot_5050_ext` (Nov 24, 2026, runner-path proof on the
  2026-11-23 panel): **7.02% CAGR / 1.28 Sharpe / −9.09% MaxDD**
  (2009-04-30 → 2026-11-23). The original on the same panel is 6.77% /
  1.26 / −9.09%; blend daily returns bit-identical on the overlap.

Consistent with the SOURCE validation (7.2% CAGR / 1.25 Sharpe / −9.3%
MaxDD net of 2 bps, pair window 2010-06-30 → 2026-10-09 from the
exhaustive search). This pair was the lowest-drawdown blend in the
search's top net-of-costs tier. Full stats and rolling-window record:
`research/exhaustive_combos_20261012.csv` (gross) and
`research/exhaustive_combos_net_20261012.csv` (net).

## 12. Known deviations from the papers

There is no paper (original research). Component-level deviations are
documented in each component's spec/file:
1. CommoditySat is a labeled ETF reconstruction of
   Stadtmueller–Auer–Schuhmacher (2024) — see `strategy_commsat.md` §12.
2. DefensiveRotation is a verified replication of BestFolio (Oct 2026).
3. **Blend-level quirk (fixed 2026-10-13):** `_run_sleeve` previously
   used `res.r` directly (1-day lookahead inside the blend); now applies
   the runner's `shift(1)` at extraction. Sleeves themselves untouched.
4. Known inherited sleeve quirk: `strategy_commsat.py` applies each
   month-end's weights starting on the month-end day itself in its
   standalone path (measured impact: −0.04pp CAGR, +0.45pp MaxDD —
   noise-level); the blend's extraction shift neutralizes it.

## 13. Pseudocode

```
INPUT: runner panel for SPY, AGG, DBC, GLD, USO, IEF, TIP, BIL
       (FULL panel requested — §8 override; sleeves trim themselves)
for each sleeve spec (class, mode, weight):
    sleeve = class.from_registry(mode)
    panel_sleeve = panel[sleeve.investable]   # _ext mode only; original passes the full panel
    res = sleeve.run_daily_direct(panel_sleeve)      # sleeve's own logic/timing
    r_sleeve = (res.B.shift(1) * (res.X - 1)).sum(axis=1) + 1.0   # Convention A
common = intersection of sleeve indexes, sorted
blended = Σ_sleeves w_sleeve * r_sleeve.reindex(common).fillna(1.0)
X = DataFrame({"COMMSAT_DEFROT_BLEND": blended})
B = DataFrame({"COMMSAT_DEFROT_BLEND": 1.0})
return AlgoResult(X, B)   # runner recomputation reproduces blended exactly
```
