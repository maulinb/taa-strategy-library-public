# Implementation Spec — Chimeric Asset Allocation (BestFolio Oct 2026 batch)

**File:** `strategy_chimeric.py` (class `ChimericAssetAllocation`)
**Source:** u/Separate-Ad-9633 (r/LETFs), "Chimeric Asset Allocation"
(BestFolio strategy card, https://bestfolio.app/strategies/chimeric-asset-allocation);
structure: Keller & Keuning (2023) HAA; ranking: Vitral Advisors (2026)
multi-asset momentum model; batch post
https://bestfolio.app/blog/five-new-strategies-october-2026.
**Replication status:** LABELED RECONSTRUCTION — the 10th fund, the defense
definition, and the signal definitions are assumptions (flagged below).
**Spec scope:** the `ChimericAssetAllocation` class and its 2 registry modes
(`chimeric_standard`, `chimeric_full_retreat`).

## 1. Modes

| Mode | Retreat on TIP-canary-negative | Description |
|---|---|---|
| `chimeric_standard` | **Partial** | Best equity-index fund + diversifiers ranked in overall top 3 stay on; every other slot → defense |
| `chimeric_full_retreat` | **Full** | Entire portfolio → defense (classic HAA rule) |

Shared parameters:

| Parameter | Value |
|---|---|
| `top_n` | 4 (top-4 assets held at 25% each) |
| `offensive_assets` | TQQQ, UPRO, TNA, EDC, EURL, ERX, UGL, TMF, PDBC, GLD |
| `equity_index` | TQQQ, UPRO, TNA, EDC, EURL, ERX |
| `diversifiers` | UGL, TMF, PDBC, GLD |
| `defensive_assets` | BIL, IEF |
| `canary_assets` | TIP |
| `min_history_months` | 14 |

**Flagged assumptions:** the card's list names 9 offensive funds + defensive
EDV/IEF; the 10th (unleveraged diversifier, keeping "8 of 10 leveraged") is
**assumed GLD** — flagged for confirmation. Defense = **best of BIL/IEF by
13612U** is assumed (the card says only "Treasuries"; BIL/IEF best-momentum
is the HAA convention).

## 2. Universe (exact tickers and roles)

**Offensive (10):** `TQQQ, UPRO, TNA, EDC, EURL, ERX` (equity-index; 8 of the
10 are leveraged) + `UGL, TMF, PDBC, GLD` (diversifiers; GLD assumed).
**Defensive:** `BIL, IEF`. **Canary:** `TIP`.
`investable = sorted(offensive ∪ defensive)`; `full_universe = investable ∪
{canary}`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes. `run(S)` → `strip_until_all_tickers_valid(S)`
  (PDBC's Nov-2014 inception binds) → `run_daily_direct(S_clean)`.
- **Signal calendar:** month-ends via `groupby(period("M")).tail(1)`.
- **Lookback constants:** `SIGNAL_MONTHS = [3, 6, 12]` with daily windows
  `TRADING_DAYS = {3: 63, 6: 126, 12: 252}`; `CORR_WINDOW_MONTHS = 12`.

## 4. Signal computation (per signal date T = month-end)

**(a) Nine Vitral signals per offensive asset** (for n ∈ {3, 6, 12}):

1. **Total return:** `TRn = P_m(T)/P_m(T−n) − 1` on month-end closes.
2. **Path efficiency:** Kaufman efficiency ratio on **daily** closes over
   the matching window: `ER = |P_t − P_{t−Nd}| / Σ|daily diffs|` over Nd =
   63/126/252 trading days, sampled at month-end.
3. **Price vs average:** `PVn = P_daily / SMA_Nd(daily) − 1` at month-end
   (Nd-day daily SMA).

**(b) Correlation markdown.** 12-month trailing correlation of each asset's
monthly total returns vs the **equal-weight 10-asset basket's** monthly
returns; divisor `(1 + corr)` **clipped to [0.05, 2.0]** (avoids division by
zero/negatives). Adjusted signal = raw / clipped(1+corr) — names that move
with the crowd are marked down.

**(c) Scoring.** Each adjusted signal is percentile-ranked across the 10
assets: `(rank − 1)/(10 − 1)`; the asset's score = the **mean of the up to 9
ranks** (a signal all-NaN that month is skipped). Higher = better.

**(d) Selection + per-slot momentum.** Top 4 by score get 25% each
(`slice_w = 1/4`). **Every slot additionally requires positive 13612U
momentum** — `(r1 + r3 + r6 + r12)/4` on month-end closes, exactly the HAA
definition shared with `strategy_haa3.py`; a slot with NaN or ≤ 0 momentum
goes to defense instead.

**(e) Defense pick.** Best 13612U of BIL/IEF (HAA convention; falls back to
the first defensive asset if both NaN).

**(f) TIP canary.** `canary = min over canary assets of TIP 13612U`;
`canary_bad = isna(canary) or canary ≤ 0`. If bad and any slots are held:
- **full retreat:** every held slot → defense.
- **partial retreat:** keep the best **equity-index** fund by score
  (`srow[eq_held]` argmax) **and** any **diversifier** ranked in the overall
  top 3 (`srow.rank(ascending=False) ≤ 3`); all other held slots → defense.

Pre-signal rows (score all zero — no valid signals yet) are parked 100% in
defense and discarded by the valid-start truncation (§8).

## 5. Portfolio construction (per signal date T)

- Start from zero; each of the top-4 slices adds 25% to its asset or to the
  defense pick (momentum/canary redirects accumulate into `row[best_def]`).
- Weight sums asserted 1.0 (atol 1e-10) on every row; violation raises
  `RuntimeError`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-4 selection | `sort_values(ascending=False)` — **pandas' default quicksort is not stable; exact score ties have no specified order (flagged minor ambiguity)** |
| Percentile ranks | `rank()` default = average ranks for ties |
| Per-slot momentum | Strict `> 0`; NaN or 0 → defense |
| Canary | `≤ 0` or NaN → bad (NaN defaults to defensive) |
| Diversifier top-3 keep | `rank(ascending=False) ≤ 3` on the score row |
| Defense pick | `idxmax` of defensive 13612U (first-in-order on ties) |

## 7. Gates/filters

Per-slot positive-13612U requirement (d) and the TIP-canary retreat (f).
No other gates.

## 8. Warmup, validity, and start of track record

- **Warmup:** `compute_valid_start_date` requires **14 monthly
  observations** for every asset in `full_universe`; PDBC (Nov 2014)
  binds → first valid signal **2015-12-31** (matches the published Start
  exactly). Real LETF history only — no simulated pre-inception proxies —
  so the honest window starts when all 10 exist.
- **Panel contract:** DEFAULT — benign (marginal). `run()` strips to
  all-tickers-valid (PDBC Nov 2014). The 12-month/252-trading-day signal
  windows for the first kept signal (2015-12-31) reach back to ~Dec 2014 /
  Jan 2015 — at or just after the strip boundary — so no material pre-strip
  history is consumed (bucket (a)). No `prepare_panel` override needed.
- Class-level `min_history_months = 14`.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the §3 signal calendar.
- **Signal → execution:** Convention A — `B_d[t]` holds the weights decided
  at close t; the runner's `B.shift(1)` executes from the next trading day.
  (The pre-2026-10-13 inner `.shift(1)` was removed — it had double-lagged
  signals to t+2 under the runner.)

## 10. Worked example

At month-end T, Vitral scores (mean of 9 correlation-marked percentile
ranks): TQQQ 0.82, UPRO 0.77, TMF 0.71, EDC 0.66, GLD 0.60, … Top-4 =
{TQQQ, UPRO, TMF, EDC}, 25% each tentatively.

- Per-slot 13612U: TQQQ +8%, UPRO +6%, TMF −2% (≤ 0 → defense), EDC +4%.
  Held: TQQQ, UPRO, EDC; TMF's 25% → defense pick (say IEF, best 13612U).
- TIP canary 13612U = −0.8% → bad. Mode `chimeric_standard` (partial):
  keep the best equity-index fund by score (TQQQ, 0.82); diversifiers in the
  overall top 3: TMF was rank 3 but already failed momentum — the keep-set
  is drawn from *held* assets, so no diversifier qualifies here; UPRO and
  EDC → defense. Final: **25% TQQQ / 75% IEF**. Mode `chimeric_full_retreat`:
  **100% IEF**.

## 11. Reference results (for validation, not for fitting)

**Oct 17, 2026 full-library run** (`data/final_summary_report.csv`,
2015-12-31 → 2026-10-16):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `chimeric_standard` | **25.03%** | **0.88** | **−33.77%** |
| `chimeric_full_retreat` | **22.68%** | **0.83** | **−33.77%** |

The file's docstring validation (27.94% / 0.93 / −31.44% standard,
2015-12-31 → 2026-10-12, "canonical runner") **pre-dates the 2026-10-13
double-shift fix** — the docstring itself says "re-validate before quoting
the figures above"; the table here is canonical. Source context: the blog
card claims 30.90% / 1.07 / −52.50% **from 1982** (synthetic pre-inception
LETF history we don't use); a long-window run on real data gives 21.93% /
0.73 / −34.2% (2001-09 → 2026, per the file).

## 12. Known deviations from the source

1. **GLD assumed** as the 10th offensive fund (card names 9 + defensive
   EDV/IEF) — flagged for confirmation against the author's list.
2. **Defense = best of BIL/IEF by 13612U** assumed (card says only
   "Treasuries").
3. **Signal definitions assumed** (Kaufman ER windows, price-vs-average
   form, correlation-markdown divisor and clip).
4. **Real LETF history only** — the honest window starts 2015-12-31, vs the
   card's 1982 (synthetic) window.
5. Score-tie ordering unspecified (pandas quicksort, §6).

## 13. Pseudocode

```
INPUT: daily closes for 10 offensive + BIL + IEF + TIP
S = strip_until_all_tickers_valid(S)              # PDBC Nov-2014 binds
M = last row of each calendar month                # signal dates
P_m = month-end closes
for each T in M:
    for n in {3,6,12}:
        TRn = P_m.pct_change(n)
        ERn = kaufman_ER(daily closes, 63/126/252d) sampled at month-end
        PVn = P_daily/SMA_{63/126/252}(daily) - 1 sampled at month-end
    corr = 12m trailing corr(monthly rets vs equal-weight 10-asset basket)
    div  = clip(1 + corr, 0.05, 2.0)
    score[T] = mean over available signals of percentile_rank(signal/div, 1..10)
    mom13612U = (r1+r3+r6+r12)/4 on P_m for offensive, defensive, TIP
    best_def = argmax defensive 13612U
    if score row all zero:  w = {best_def: 1.0}; continue     # pre-start; truncated later
    top4 = 4 highest scores (ties: pandas sort order — unspecified)
    held = []
    for a in top4:
        if mom13612U[a] is NaN or <= 0: w[best_def] += 0.25
        else: held.append(a)
    canary_bad = isna(min TIP 13612U) or <= 0
    if canary_bad and held:
        if retreat == full:  w[best_def] += 0.25 * len(held); held = []
        else:  # partial
            keep = {best-scoring equity-index fund in held} ∪ {diversifiers in held ranked ≤ 3 overall}
            for a in held - keep: w[best_def] += 0.25
            held = held ∩ keep
    for a in held: w[a] += 0.25
    assert sum(w) == 1.0
    emit w as signal-date weights for T
start = 14th monthly observation across full_universe   # 2015-12-31
B_d = monthly weights ffilled onto daily panel from start  # Convention A: runner's shift(1) executes
```
