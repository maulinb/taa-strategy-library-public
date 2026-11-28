# Implementation Spec — Five-Asset Momentum Rotation

**File:** `strategy_fiveasset.py` (class `FiveAssetMomentumRotation`)
**Source:** Macijauskas & Maditinos (2014) momentum framework, via the
Paper to Profit newsletter (Stuart, 2026); BestFolio strategy card
"https://bestfolio.app/strategies/five-asset-momentum-rotation"
(local PDF: `docs/literature/priority/bestfolio-five-asset-momentum-rotation.pdf`).
**Replication status:** verified replication — the card is fully
specified, no assumptions were needed.

## 1. Modes

| Mode | Rule |
|---|---|
| `fiveasset_standard` | Rank 5 funds by mean 1/3/6/9/12-month total return; hold top-3 equal-weight |
| `fiveasset_standard_ext` | Same rule, extended window: AGG → VBMFX (same-index splice), DBC → PCRIX (labeled proxy) |

Single-mode strategy plus one extended-window mode (Nov 25, 2026, low-drawdown extension program, batch B). Registry (`FIVEASSET_MODE_REGISTRY`) carries `funds`, `top_n=3`, `score_months=[1,3,6,9,12]`, `label`, `citation`. `fiveasset_standard_ext` funds: `VTI`, `VBMFX`, `VNQ`, `PCRIX`, `GLD`. The `_ext` mode declares `PANEL_UNIVERSE = set(funds)` so `run()`'s blanket strip cannot re-bind it to the module-wide `DATA_SOURCES` union (which now also holds AGG/DBC). Stress throttle: the original runs at 0.5 (`data/stress_throttle_map.csv`, local copy); the `_ext` label carries the same 0.5 factor (`throttle_additions_B.csv`).

## 2. Universe (exact tickers and roles)

`funds` (the only role; all five are investable candidates):
`VTI` (US stocks), `AGG` (bonds), `VNQ` (REITs), `DBC` (commodities),
`GLD` (gold).

`fiveasset_standard_ext` funds: `VTI`, `VBMFX`, `VNQ`, `PCRIX`, `GLD`.
AGG → VBMFX is a same-index splice (both Bloomberg US Aggregate;
overlap CAGR diff −0.07pp/yr on 2007-04-10 → 2026-11-23; seam = AGG's
first valid date 2003-09-29, returns chain-linked). DBC → PCRIX is a
DIFFERENT-index LABELED PROXY (DBC tracks DBIQ Optimum Yield, PCRIX
tracks the Bloomberg Commodity index; overlap CAGR diff −0.53pp/yr,
TE 10.3%/yr) — never called a splice.

There is no cash switch — rotating into bonds and gold is the only
defense. `investable = sorted(set(funds))` = `[AGG, DBC, GLD, VNQ, VTI]`.
`DATA_SOURCES` yahoo names = exactly these five.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo `auto_adjust=True`).
- **Signal calendar:** signals are computed on month-end rows formed by
  `groupby(index.to_period("M")).tail(1)` — the last observed daily row
  in each calendar month, not `resample("ME")`.
- **Scoring:** for each fund and each month-end, score = the arithmetic
  mean of its trailing 1-, 3-, 6-, 9- and 12-month total returns
  (`prices_m[a].pct_change(m)` for m in [1,3,6,9,12], averaged). Each
  lookback is month-end to month-end, strictly point-in-time at the
  signal date.

## 4. Signal computation (per signal month-end T)

1. Compute the 5 scores as in §3.
2. `srow = score.loc[T].dropna()` — funds with any NaN lookback are
   excluded from that month's ranking.
3. `top = srow.sort_values(ascending=False).index[:3]` — the three
   highest scores.
4. **Tie-break:** pandas default `sort_values` (quicksort, not stable) —
   ties are resolved by the sort's internal order, NOT by any documented
   universe order. (No deterministic tie-break rule is specified; the
   card does not define one.)
5. Pre-start fallback: if no fund has valid scores (warmup rows), the
   monthly row is set to equal-weight 1/5 across all five — these rows
   are never used (see §8).

## 5. Portfolio construction (per signal month-end T)

Each of the top-3 funds receives `1/3` weight; the other two receive 0.
Monthly weights are checked to sum to 1.0 within `1e-10` (hard
`RuntimeError` on violation). Daily weights are checked the same way on
active rows.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-3 ranking ties | Unspecified — pandas `sort_values` default (quicksort); no universe-order rule |
| Score lookbacks | Mean of 1/3/6/9/12-month `pct_change`s (arithmetic mean, 5 equal terms) |

## 7. Costs

None modeled (frictionless; library convention).

## 8. Warmup, validity, and start of track record

- `min_history_months = 13` (constructor).
- Valid start: `need = max(score_months) + 1 = 13` monthly observations;
  per fund, the 13th month-end index; the strategy start = the max over
  the five funds (`compute_valid_start_date`).
- `fiveasset_standard_ext` starts **2005-11-30**. CORRECTION to the
  audit/build list (which claimed 2003-07-31): the audit graded the
  binder as PCRIX alone (2002-07-01 + 13m = 2003-07-31) but the start
  is the max over ALL five funds, and GLD (first valid 2004-11-18)
  binds — its 13th monthly observation is 2005-11-30. The extension is
  still real (original starts 2007-02-28, DBC-bound) but 15 months
  shorter than claimed.
- `run()` first applies `strip_until_all_tickers_valid(S)`, then
  `run_daily_direct` trims the daily panel to `start_date:` and
  forward-fills monthly weights onto the daily index (ffill from the
  monthly index; rows before the first signal are filled 0.0 and the
  track record starts at the first live month-end).
- **Panel contract:** default — no `prepare_panel` override. The runner
  trims to the common valid period (`dropna(how="any")`); `run()` then
  applies `strip_until_all_tickers_valid` again before computing. The
  13-month warmup is panel-relative on the *trimmed* panel — acceptable
  here because every signal window starts after the trim date, so no
  warmup history reaches into the trimmed region (unlike PAA's SMA).
- Pre-start equal-weight fallback rows never enter the track record.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Fully rebalanced every month.
- **Signal → execution:** monthly weights are **decision-date aligned**
  (Convention A). The strategy itself applies NO execution lag in
  `run_daily_direct`; the runner applies the single one-day lag via
  `B.shift(1)` (this was the Oct 2026 #199 fix — an inner `.shift(1)`
  that stacked a second day of lag was removed).
- Between signals, weights are held constant (forward-filled) on each
  trading day.

## 10. Worked example

At month-end T the five scores (%) are VTI +4.0, AGG +1.2, VNQ +2.5,
DBC +6.1, GLD +3.3. Top-3: DBC, VTI, GLD — each 1/3 for the next month;
AGG and VNQ 0. These take effect one trading day after T.

## 11. Reference results (for validation, not for fitting)

- `fiveasset_standard`: **9.97% CAGR / 0.7265 Sharpe / −28.24% MaxDD**
  (2009-06-30 → 2026-10-15, re-measured after the #199 double-lag fix)
  vs the blog card's 12.00%/1.14/−32.00% (from 1974; much longer window).
  Long-window run: 12.09%/1.01/−32.7% (2001-09 → 2026, pre-#199).
- `fiveasset_standard_ext`: **10.81% CAGR / 0.88 Sharpe / −30.47%
  MaxDD** (2005-11-30 → 2026-11-23, runner FILE_FILTER trial, Nov 25,
  2026, total-return leg, daily basis). Overlap vs original
  (2007-02-28 → 2026-11-23): 10.18% vs 9.94% (**+0.24pp CAGR**, inside
  the 0.3pp bar — PASS); MaxDD −30.47% vs −26.30% (−4.17pp deeper, same
  GFC trough Oct 27, 2008 and same Jul 14, 2008 peak — the PCRIX-vs-DBC
  proxy cost in the commodity crash; monthly calendar, so no
  rebalance-phase effect). Both labels throttled at 0.5 in that run, so
  the comparison is apples-to-apples.
- Strategy-specific: `data/bestfolio_october_replication.csv`;
  paper map row has our vs source, both windows.

## 12. Known deviations from the source

None — the card is fully specified and the implementation follows it
exactly. Execution timing (T+1) is the library-wide no-lookahead
convention.

KNOWN DISCREPANCY (`fiveasset_standard_ext` only): the _ext mode rotates
among a different commodity basket than the published strategy — PCRIX
(Bloomberg Commodity index), not DBC (DBIQ Optimum Yield). Overlap cost
−0.53pp/yr CAGR, TE 10.3%/yr; on the shared window the MaxDD is 4.17pp
deeper, both troughs Oct 27, 2008. Labeled proxy, never a splice.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for VTI, AGG, VNQ, DBC, GLD
M = last observed trading-day row of each calendar month in P
for each signal month-end T in M (chronological):
    for each fund a: score[a] = mean(pct_change(T, m) for m in [1,3,6,9,12])
    srow = scores with all-NaN lookbacks dropped
    top3 = 3 funds with largest score[a]        # ties: sort default order
    w[a] = 1/3 for a in top3 else 0             # warmup-only: 1/5 each if srow empty
    assert sum(w) == 1.0 (tol 1e-10)
start = 13th month-end of each fund, max across funds
B_d = monthly weights forward-filled to daily from `start` onward
each month's weights take effect one trading day after T and are held all month
```
