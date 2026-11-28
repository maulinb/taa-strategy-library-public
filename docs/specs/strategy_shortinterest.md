# Implementation Spec — FINRA Short-Interest Shorts on S&P 500 PIT Members

**File:** `strategy_shortinterest.py` (class `ShortInterestAlgo`)
**Source:** Asquith, Pathak & Ritter (short interest as short-demand proxy);
Boehmer, Jones & Zhang (2008, JFE), "Which Shorts are Informed?" (heavily-shorted
stocks underperform — their measure is short-selling *activity*);
Quantpedia "Short Interest Effect" anomaly page.
**Replication status:** LABELED RECONSTRUCTION — the papers document the
cross-sectional effect; they do NOT specify the monthly top-decile short book,
the SPY<200dMA gate, or the rebalance rule. The flow-for-position substitution
and the gate are ours (the gating idea is Maulin's opportunistic thesis).
**Spec scope:** all 3 modes of `SI_MODE_REGISTRY`.

## 1. Modes

| Mode | Gate | Long/short | Book |
|---|---|---|---|
| `si_short` | none | short-only | SHORT top decile of S&P 500 PIT members by trailing short intensity, equal-weight (−1/k each, 100% gross short) |
| `si_gated` | SPY < 200d MA at month-end | short-only | same book when gate ON; 100% BIL when gate OFF |
| `si_ls` | none | dollar-neutral | long bottom-decile / short top-decile short intensity (−0.5/k, +0.5/k, 50/50 gross) — reference only |

## 2. Universe (exact tickers and roles)

Ticker roles are per-algorithm, declared once in `_TICKERS` (logic reads from
config, never literals):

| Role | Ticker | Use |
|---|---|---|
| `cash` | BIL | parking leg when the gate is OFF |
| `signal` | SPY | gate signal asset (200d moving average) |

The short/long **book universe** is the S&P 500 point-in-time membership on
the signal date (via `members_on("sp500", M)` from
`data/investable_universe.py`) — a dynamic, constituent-level universe, NOT
a fixed ticker list. A candidate must have 63 trading days of SHO data and
positive total volume (`MIN_NAMES = 100` minimum candidates, else the month
holds no position — never zero-fills through warmup).

If fewer than 100 candidates exist in a month, the month emits no position
(for `si_short`/`si_ls` the row stays all-zero; gated mode falls to BIL only
when the gate is OFF — when the gate is ON but coverage is thin, the month
also holds no position).

## 3. Data inputs and point-in-time timing

- **Prices:** `data/sp500_prices.parquet` (S&P 500 constituent daily closes,
  1995+), `data/spy_daily.parquet` (SPY gate series), `data/bil_cache.csv`
  (BIL total-return parking leg). All via `ensure_cache()` / `_load_panels()`.
- **Short-sale flow:** `data/finra_shortinterest.parquet` — FINRA Reg SHO
  daily short-sale *volume* panels (`short_volume`, `total_volume`), built by
  `data/pull_finra_shortinterest.py` from https://cdn.finra.org/equity/regsho/daily/
  (free, keyless; consolidated CNMS from 2018-08-01, FINRA/NYSE+FINRA/NASDAQ
  TRFs summed before that).
- **Short intensity (A1 — flow proxy for short-demand POSITION):**
  `intensity = Σ(short_volume) / Σ(total_volume)` over the trailing
  `SI_WINDOW = 63` trading days, sampled monthly.
- **PIT lag (A2):** FINRA posts each day's file by 6pm ET on the trade date,
  so at month-end M's close, M's file is not yet out. The trailing 63d window
  ends at the **last SHO trade date strictly before M**. True short-interest
  *position* prints lag ~2 weeks; they are not used — documented, not fudged.
- **Signal calendar:** the last trading day of each calendar month (last
  observed row within each month), not `resample("ME")`.

## 4. Signal computation (per signal date M)

1. `end` = last SHO trade date strictly before M (PIT-safe).
2. Compute trailing-63d short-volume and total-volume sums through `end`.
3. `pit` = S&P 500 members on M's date; candidates = members with valid
   63d intensity and positive total volume.
4. If `len(candidates) < MIN_NAMES (100)`: emit zero weights for M; continue.
5. `intensity` = `sv63 / tv63` sorted descending.
6. Gate (`si_gated` only): ON iff `SPY_close(M) < 200d_MA_SPY(M)` — strict
   inequality; missing data → gate OFF (parked). Both SPY and its MA are
   forward-filled to M before comparison.
7. `k = max(1, round(len(intensity) × 0.10))` — the decile cut is ours (A3).
   - `si_short` / `si_gated` (gate ON): short the top-k intensity names at
     `−1/k` each (gross short = 100%).
   - `si_ls`: short top-k at `−0.5/k`, long bottom-k at `+0.5/k`
     (dollar-neutral, 50/50 gross).
8. `si_gated` with gate OFF: 100% BIL.

## 5. Rebalance schedule and execution timing

- **Rebalance:** monthly, at month-ends. The monthly book is forward-filled
  onto the daily index between signal dates; no intra-month trading.
- **Convention A:** B[t] is the book decided at M's close; the runner's
  `B.shift(1)` executes it from the next trading day. (Fixed Oct 13, 2026:
  the strategy previously pre-shifted, which the runner then shifted a
  second day.)
- **Borrow costs (A5):** NOT modeled (`borrow_cost_bps = 0`). This is a
  material caveat: high-short-intensity names are exactly the hard-to-borrow
  names; reported returns are gross of borrow and the book earns no rebate
  (implicit cash at 0%).

## 6. Warmup

Binding constraint = first trading month-end with ≥ 100 valid candidates:
the SHO panel starts 2010-01-04, plus 63 trading days of warmup. Measured
first live month-end: **2010-04-30**. No signal before full 63d coverage;
no zero-filling through warmup.

## 7. Panel contract

**Self-loading — the runner's panel contract is moot.** `run(S)` calls
`run_daily_direct(None)`, which ignores the runner's price frame and loads
its own constituent + SHO panels internally. (The `prices_daily` parameter
is accepted and used when non-None, but the runner path passes None.) The
strategy does NOT override `Algo.prepare_panel`; it overrides `run()` to
bypass the shared panel entirely.

## 8. Reference results (for validation, not for fitting)

Measured 2026-10-09, next-day execution, borrow costs NOT modeled
(docstring SOURCE block; `python3 strategy_shortinterest.py`):

- `si_short`: **−16.90% CAGR / −0.92 Sharpe / −96.08% MaxDD**
  (2010-04-30 → 2026-10-09).
- `si_gated`: **−5.19% CAGR / −0.42 Sharpe / −61.95% MaxDD**; gate ON 17.6%
  of months. (BIL buy-and-hold same window: +1.38% / 5.23 / −0.43% — the
  gate does NOT beat T-bills.)
- `si_ls`: **+0.88% CAGR / 0.24 Sharpe / −12.93% MaxDD**.

**Verdict (from docstring):** the anomaly does NOT replicate in this
construction — kept as a documented negative. Crash-leg capture is real
(si_short +45.07% in 2020-02-19 → 2020-03-23; +8.48% in 2022), but the
unconditional book has structurally negative carry (short the 2010–2026
equity risk premium) and the gate cannot fix it; the long-short is ~flat.
The 2022 bear year LOST −5.76% for the gated book: the most-shorted large
caps in 2022 were quality names with heavy hedging/market-making short flow
(AMGN, CLX, DPZ, DRI…), not distressed names.

## 9. Known deviations / ambiguity flags

1. **Flow-for-position substitution (A1):** we use FINRA Reg SHO daily
   short-sale *volume* (flow), not short-interest *positions* (stock) as in
   Asquith et al. No free keyless historical per-security short-interest
   position feed exists for NMS stocks (verified live 2026-10-13).
2. **Decile cut (A3), monthly rebalance, S&P 500 PIT universe:** all ours;
   papers sort into portfolios on event/formation windows.
3. **Gate:** Maulin's opportunistic thesis, not from any paper.
4. **Borrow costs unmodeled (A5):** any reuse of these figures must carry
   this caveat — borrow drag on high-intensity names is the dominant
   unmeasured cost.

## 10. Pseudocode

```
INPUT: self-loaded panels (sp500 constituent closes, SHO flow panels, SPY, BIL)
for each month-end signal date M (last trading day of month):
    end = last SHO trade date strictly before M      # PIT lag (A2)
    sv63, tv63 = trailing-63d sums of short/total volume through end
    pit = S&P 500 members on M's date
    cand = members with valid 63d intensity and tv > 0
    if len(cand) < 100: emit zero weights; continue
    intensity = (sv63/tv63) over cand, sorted descending
    on = (gate != "spy") or (SPY_close(M) < 200d_MA_SPY(M))
    if gate == "spy" and not on: B[M, BIL] = 1.0; continue
    k = max(1, round(0.10 * len(cand)))
    if long_short: B[M, top-k] = -0.5/k ; B[M, bottom-k] = +0.5/k
    else:          B[M, top-k] = -1.0/k
# Runner applies B.shift(1): positions effective next trading day.
# Warmup: first signal 2010-04-30 (SHO panel 2010-01-04 + 63d).
```

## Quarantined modes (Oct 31, 2026)

si_short moved to `research/sandbox/sandbox_strategy_shortinterest.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
