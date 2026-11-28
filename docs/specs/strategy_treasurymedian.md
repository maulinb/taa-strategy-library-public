# Implementation Spec — Treasury Median Duration Rotation (Malhotra/Puppala/Pinsky 2026)

**File:** `strategy_treasurymedian.py` (class `TreasuryMedian`)
**Registry constant:** `TREASURYMEDIAN_MODE_REGISTRY` (3 modes; not named
`MODE_REGISTRY`).
**Source:** Malhotra, Puppala & Pinsky, "Duration Rotation in U.S. Treasury
Fixed-Income ETFs: Evidence for a 'Median' Strategy," FinTech (MDPI) 2026, 5(2),
29 (published 7 Apr 2026). DOI: https://doi.org/10.3390/fintech5020029.
URL: https://www.mdpi.com/2674-1032/5/2/29. Open access.
**Replication status:** verified replication (paper read in full, Oct 13 2026).
**Spec scope:** all 3 tercile modes. **Note the class defines `run(price_df)`
returning a custom `TreasuryMedianResults` dataclass (B, X, equity) — there is no
`run_daily_direct`.** Related: `strategy_medianduration.py` (companion monthly
4-bucket variant) — different spec, different file.

## 1. Modes

| Mode | Tercile of 6 | Paper analog |
|---|---|---|
| `treasurymedian_median` | middle-2 (ranks 3–4) | paper base case ($199.90 terminal) |
| `treasurymedian_winners` | top-2 | paper comparison ($144) |
| `treasurymedian_losers` | bottom-2 | paper comparison ($142) |

All modes: `rebalance_months = (6, 12)` (December-aligned calendar), hold picks
equal-weighted 50/50 for the next half-year.

## 2. Tickers and roles

The complete iShares Treasury duration ladder (paper: "not a sample from a larger
universe — they are the universe"):

| Role | Ticker | Duration bucket |
|---|---|---|
| short | SHV | 0–1y |
| short_mid | SHY | 1–3y |
| mid_short | IEI | 3–7y |
| mid | IEF | 7–10y |
| mid_long | TLH | 10–20y |
| long | TLT | 20y+ |

`universe = [SHV, SHY, IEI, IEF, TLH, TLT]` (ladder order).
`DATA_SOURCES["yahoo"] = ["IEF", "IEI", "SHV", "SHY", "TLH", "TLT"]`.

## 3. Data inputs and timing

- **Prices:** daily total-return adjusted closes (Yahoo). Panel = universe columns
  present in `price_df`, sorted, deduped, `replace(0, NaN).ffill()`.
- **Formation dates:** last TRADING day of each June/December present in the data
  (paper: trades at the close of the final trading day of each rebalancing period;
  using calendar month-end labels directly would skip rebalances on weekends).
- **Formation return (one-period lookback):** `me = resample("ME").last()`;
  `rets6 = me / me.shift(6) − 1` — total return over the **prior rebalancing period**
  (prior 6 months for the base case), NOT the usual 12-1 momentum window.
- **Launch-edge adaptation (documented, our choice — paper doesn't specify):**
  the four Jan-2007-launched ETFs (SHV/IEI/TLH/TLT) have no pre-2007 history, so
  for the first formation (Jun 2007) their formation return is measured from their
  first available price (requires ≥ 4 monthly obs and ≥ 80 days from first price).
- No formation/holding gap: selection uses the most recent past period up to the
  final trading day of the rebalancing period.

## 4. Portfolio construction

Per formation date `t`: eligible = ETFs with non-NaN formation return; need ≥
`MIN_ETFS = 4` (else skip); rank descending; `n = len(ranked)//3` (2 for the full
ladder); picks per tercile; equal weight 50/50. **Fixed-share bookkeeping**:
shares are set at each rebalance and drift buy-and-hold between rebalances
(`sh.loc[t:] = s`); daily weights `w = shares × prices / portfolio value`.
`port = (w.shift(1) × (X − 1)).sum(axis=1)` — decision-date B, t+1 execution.
Weights trimmed to start at the first formation date (no zero-fill).

## 5. Warmup, validity, panel contract

- `min_history_days = 200`. Effective: first formation at the first Jun/Dec
  month-end with ≥ 4 eligible ETFs → **Jun 2007** on real data. No weights before.
- Raises `ValueError` if no valid formation date exists.
- **Panel contract:** no `prepare_panel` override → runner default panel. `run()`
  uses whichever universe columns are present and ffill's.

## 6. Rebalance schedule

**Semi-annual**, end-of-June / end-of-December (December-aligned calendar);
paper robustness check: Median beats B&H in 10/12 calendar anchors. One-period
execution lag costs ~74 bps CAGR at semi-annual frequency (paper table).

## 7. Reference results (for validation, not for fitting)

Validated Oct 13 2026, **gross of transaction costs** (paper's headline numbers
are net of 3.5 bps round-trip per rebalance — gap: 3 bps CAGR, 0.004 Sharpe,
6 bps MaxDD — immaterial):
- **Median, OURS: terminal $206.87 on $100 (Jan 2007 → end-2025), 4.01% CAGR,
  0.628 Sharpe (daily, rf = 0 — deliberate: T-bill return is embedded in bond
  ETF returns), −11.59% MaxDD on the semi-annual grid (EXACT match to the paper's
  −11.6%)**, −13.74% monthly-grid, −15.05% daily-grid.
- **Paper (net):** $199.90; 3.79%; 0.606; −11.6%. Benchmark LUATTRUU: $162 /
  2.17% / 0.494 / −14.4%. Winners $144 / Losers $142 (paper); ours: Winners
  $141.86, Losers $151.43. Rank order and magnitudes replicate: Median >>
  Winners ≈ Losers; Median beats the Treasury benchmark by ~190 bps/yr.
- Residual gaps (terminal +3.5%, CAGR +22 bps) are within data-vintage tolerance
  (the authors' own Yahoo-vs-Bloomberg cross-check was within 0.1%/yr) plus
  gross-vs-net and the documented launch-edge adaptation.
- Expanding-window OOS 2012–2025: always-Median 2.15% CAGR vs B&H 1.20%;
  Sharpe 0.481 vs 0.272; NW-HAC p = 0.0005; adaptive rule selected Median in
  26/27 periods (97%).
- Paper map: `data/paper_algorithm_map.csv`; full library run:
  `data/final_summary_report.csv`.

## 8. Known deviations / ambiguity flags

1. **Gross vs net** (+3 bps/yr vs paper headline) — labeled, immaterial.
2. **Benchmark:** the paper's passive benchmark (Bloomberg U.S. Treasury Total
   Return Index, LUATTRUU) is not held; benchmark context is quoted from the
   paper's published figures.
3. **Launch-edge handling** (first-formation return from first available price)
   is our adaptation — paper doesn't specify.
4. MaxDD is grid-dependent: −11.6% semi-annual (paper's grid) vs −13.74% monthly
   vs −15.05% daily — intra-period moves are deeper than the paper's observation
   grid. Quote with the grid named.
5. `run()` returns `TreasuryMedianResults`, not `AlgoResult` — runner integration
   must read `.B`/`.X`/`.equity`.

## 9. Pseudocode

```
INPUT: daily panel P (universe columns present)
me = month-end closes; rets6 = me/me.shift(6)-1
form_dates = last trading day of each Jun/Dec in P
for t in form_dates:
    frets = formation return per ETF (launch-edge fallback for first formation)
    elig = ETFs with non-NaN frets; skip if < 4
    ranked = sort(elig, desc); n = len//3
    picks = ranked[n:2n] (median) | ranked[:n] (winners) | ranked[-n:] (losers)
    rebalance shares to equal-weight picks (fixed shares; drift between)
w = shares*prices / portfolio value; trim to first formation
port = (w.shift(1)*(X-1)).sum(axis=1); equity = cumprod(1+port)
```

**Maintenance:** logic/threshold/universe/rebalance/data changes → update the
docstring sections per the file's maintenance note.
