# Implementation Spec — Ivy Portfolio Rotation + Faber 10M SMA filter

**File:** `strategy_ivy.py` (classes `IvyRotationFaberCore` / `IvyRotationFaberAlgo`)
**Source:** Mebane T. Faber (2007/2009), *The Ivy Portfolio* (book).
**Replication status:** verified (of the code's own stated rule set — see
deviations: this file is NOT Faber's published GTAA).
**Spec scope:** the two registry modes of `IVY_MODE_REGISTRY` and the
`IvyRotationFaberCore` engine. Out of scope: `strategy_ivy_top3.py` (the
faithful published top-3 GTAA — a separate file and spec) and
`strategy_ivytiming.py` (the 5×20% sleeves timing variant).

## 1. Modes

| Mode | Rule |
|---|---|
| `ivy` | Top-1 rotation among SMA-eligible assets (original code) |
| `ivy_sleeves` | Registry label says "Ivy Portfolio 5x20% Sleeves (Faber's original)" — **BUT the `IvyRotationFaberAlgo` class ignores the registry's `"mode": "sleeves"` key and always constructs the engine with the default `mode="top1"`. The engine's sleeves branch is therefore dead code under the runner: `ivy_sleeves` runs the SAME top-1 rotation as `ivy`. Flagged for reviewer — likely a bug (see §12).** |

Both registry entries share the same universe and the same `"tickers"`
dict. Nothing else differs between the two modes in practice.

## 2. Universe (exact tickers and roles)

**Ivy universe (5 assets):**
`SPY` (US total stock market), `^FTSE` (foreign stocks — index series, not
an ETF), `FRESX` (US REITs), `^SPGSCI` (commodities — index series, not an
ETF), `VFITX` (intermediate Treasuries).

**Cash leg:** `CASH` — a SYNTHETIC pseudo-asset with flat price 1.0 and
exactly 0% return (not T-bills). Documented Oct 12, 2026: cash months earn
0% here vs ~T-bill yield in Faber's backtests.

Per-mode ticker roles (identical for both modes): `{"cash": "CASH"}`.

The engine fails loudly if any of the 5 universe tickers is missing from
the price panel (indexed directly; no silent drops).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (adjusted). Forward-filled, then
  rows that are all-NaN dropped.
- **Signal calendar:** `px.resample("M").last()` — the last observed
  trading-day row within each calendar month (actual last trading day,
  not a weekend calendar label).
- **Signal computation uses the trimmed panel** (see §8): the SMA-10 and
  the 12-month return leg are computed on the panel AFTER the
  common-valid trim — warmup restarts at the trim date.
- **Costs:** none modeled. Cash earns 0%.

## 4. Signal computation (per month-end T)

Let P_i(T) be the month-end close of asset i.

**Step 1 — eligibility (Faber 10M SMA filter):**

SMA10_i(T) = mean of the 10 most recent month-end closes ending with and
including T (`rolling(window=10, min_periods=10)`).

Asset i is ELIGIBLE iff P_i(T) > SMA10_i(T), strictly, and both values
are non-NaN.

**Step 2 — composite momentum:**

R3(T)  = P(T)/P(T−3)  − 1
R6(T)  = P(T)/P(T−6)  − 1
R12(T) = P(T)/P(T−12) − 1
AvgRet(T) = (R3 + R6 + R12) / 3

computed per asset over the 5-asset universe.

**Step 3 — selection:**

- If at least one eligible asset: invest 100% in the eligible asset with
  the highest AvgRet (top-1).
- If no eligible asset, or all eligible AvgRets are NaN: 100% CASH.

**Warmup gate:** no weights at all are emitted until the monthly panel
has ≥ 13 month-ends (loop starts at index 12, so R12 has its full
lookback).

## 5. Portfolio construction

- Single 100% position: the selected asset, or CASH.
- Weights are binary (1.0 / 0.0); no partial positions, no leverage.
- The sleeves branch of the engine (`mode="sleeves"`: 20% per eligible
  asset, ineligible sleeves to cash) exists in `IvyRotationFaberCore`
  but is unreachable via `IvyRotationFaberAlgo` (§1, §12).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Eligibility | Strict `P > SMA10`; exactly equal does not count |
| Top-1 pick | `idxmax` over eligible AvgRets → first in universe order wins ties |
| All-NaN eligible AvgRets | → 100% CASH |
| Missing SMA (warmup) | Asset not eligible |

## 7. Warmup, validity, and start of track record

- 13 month-ends of the TRIMMED panel are required before the first
  weights (R12 lookback). The warmup is panel-relative to the trimmed
  panel — pre-trim history is NOT used.
- The runner additionally trims leading all-zero rows
  (`trim_to_first_position`).
- Recorded validation window: 2008-06-02 → 2026-10-08 (see §11).

## 8. Panel contract

**DEFAULT trim.** `IvyRotationFaberAlgo` does NOT override
`Algo.prepare_panel`. The runner trims the per-mode panel to the common
valid period (`dropna(how="any")` over the 5 universe tickers), and the
class's own `run()` additionally calls `strip_until_all_tickers_valid`.
The 10-month SMA and 12-month return leg are therefore computed on
post-trim history; nothing reaches into pre-trim data. This is the
correct contract for this strategy (signals need only concurrently-valid
data), but note the contrast with PAA: an early-^SPGSCI-history signal
is impossible here by construction.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Fully repositioned every month-end (whether or
  not the pick changed).
- **Signal → execution:** the engine computes held-during-day weights
  with an internal `shift(1)`; `run_daily_direct` shifts back one day so
  the returned frame follows **Repo Convention A** (B[t] = weights
  decided at close t) and the runner's `B.shift(1)` reproduces the
  engine's T+1 timing exactly. No lookahead: the month-end close's
  return is not earned.
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

Month-end T. SMA10 status: SPY above, ^FTSE below, FRESX above,
^SPGSCI above, VFITX above. Eligible: SPY, FRESX, ^SPGSCI, VFITX.
AvgRets: SPY +4.1%, FRESX +6.8%, ^SPGSCI +2.2%, VFITX +1.0%.
→ 100% FRESX for the next month. If instead all five were below their
SMA10 → 100% CASH (0% return).

## 11. Reference results (for validation, not for fitting)

From the file docstring (measured, no paper figure on file):

- `ivy`: **6.15% CAGR / 0.3555 Sharpe / −34.44% MaxDD**
  (2008-06-02 → 2026-10-08), vs SPY buy-and-hold 11.85% / 0.60 / −50.7%
  and SPY-200D 9.79% / 0.78 / −24.4% on the same window.

`ivy_sleeves` reference figures (if any appear in dashboards) are
currently the top-1 numbers mislabeled — see §1/§12; do not quote them
as sleeves results.

## 12. Known deviations from the paper / write-up

1. **Top-1, not top-3:** Faber's published GTAA holds the top 3 of 5
   equal-weight; this file rotates 100% into the top 1. (The faithful
   top-3 is `strategy_ivy_top3.py`.)
2. **Extra SMA gate:** the 10M-SMA eligibility filter is this file's own
   addition (Faber used it in the QTAA variant, not in the GTAA
   rotation).
3. **Synthetic 0% cash** instead of T-bills.
4. **`ivy_sleeves` mode is broken as labeled:** the registry entry
   carries `"mode": "sleeves"`, but `IvyRotationFaberAlgo.__init__`
   never reads it — the engine is always built with `mode="top1"`. The
   sleeves branch (`IvyRotationFaberCore.compute_monthly_weights` with
   `mode="sleeves"`) is dead code under the runner. Either the Algo
   class must forward the mode, or the registry entry must be removed/
   relabeled. **Reviewer: confirm intended behavior before quoting any
   `ivy_sleeves` result.**

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 5 tickers (trimmed to common valid)
M = last trading-day row of each calendar month in P      # resample("M").last()
if len(M) < 13: emit all-zero weights; stop
for each month-end T = M[12], M[13], ...:
    for each asset i:
        SMA10[i] = mean of P[i] over the 10 month-ends ending at T
        eligible[i] = P[i](T) > SMA10[i]  (strict, both non-NaN)
        AvgRet[i] = (P(T)/P(T-3) + P(T)/P(T-6) + P(T)/P(T-12))/3 - 1
    E = {i : eligible[i]}
    if E empty or all AvgRet[E] NaN: w = 100% CASH
    else: w = 100% in argmax AvgRet over E (ties -> universe order)
    emit w as decision weights for T   # Convention A; runner shifts +1
```
