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
| `ivy_sleeves` | Faber's original 5×20% sleeves: each asset above its 10M SMA is held at 20%, each ineligible sleeve goes to T-bills. **Live since the Nov 20, 2026 wiring fix** (`IvyRotationFaberAlgo.from_registry` now forwards the registry's `"mode": "sleeves"` to the engine; before the fix the sleeves branch was dead code and the mode misreported top-1 figures — see §12). |
| `ivy_sleeves_ext` | Same rule as `ivy_sleeves`, US leg SPY→VFINX |

**Batch E2 `_ext` mode (Nov 25, 2026; low-drawdown audit §2):**
`ivy_sleeves_ext` is the `ivy_sleeves` rule with SPY→VFINX (both track
the S&P 500 — a same-index fund splice). Seam: VFINX first valid
1980-01-02; window starts 1992-11-02 (VFITX 1991-10-28 + 13 monthly
rows; runner-verified). Measured overlap cost (total-return legs,
1993-01-29→2026-11-23): VFINX vs SPY 0.00pp/yr CAGR, daily-return corr
0.985. Cash leg is already the synthetic DTB3 T-bill series — no cash
work. Runner-verified (FILE_FILTER trial run 2, Nov 25, 2026, EXIT=0,
79 runs, 0 omitted): 1992-11-02→2026-11-23, 7.10%/1.08/MaxDD-d −11.29%
(MaxDD-m −7.97%), monthly leg. Overlap vs `ivy_sleeves`
(1994-01-31→2026-11-23) −0.01pp CAGR — PASS (reproduces to the digit
at 2dp).

Both registry entries share the same universe and the same `"tickers"`
dict. The modes differ only in the selection rule (§4 Step 3).

## 2. Universe (exact tickers and roles)

**Ivy universe (5 assets):**
`SPY` (US total stock market), `^FTSE` (foreign stocks — index series, not
an ETF), `FRESX` (US REITs), `^SPGSCI` (commodities — index series, not an
ETF), `VFITX` (intermediate Treasuries).

**Cash leg:** `TBILL` — a synthetic T-bill total-return series built
from FRED DTB3 (same PIT-fixed construction as
`strategy_shu_jump.py`). Cash months earn the 3-month Treasury rate.
(Nov 2026 cash-leg fix; was `CASH`, a flat price-1.0 pseudo-asset
earning 0% — documented Oct 12, 2026, fixed Nov 2026. BIL the fund
starts 2007 and would truncate the 1994 start, so the DTB3 series is
used instead. Validated Nov 2026: the synthetic series tracks BIL at
1.52% vs 1.39% CAGR over 2007-05-30→2026-11-10, gap ≈ BIL's expense
ratio.)

Per-mode ticker roles (identical for both modes): `{"cash": "TBILL"}`.

The engine fails loudly if any of the 5 universe tickers is missing from
the price panel (indexed directly; no silent drops).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (adjusted). Forward-filled, then
  rows that are all-NaN dropped.
- **Signal calendar:** `px.resample("ME").last()` — the last observed
  trading-day row within each calendar month (actual last trading day,
  not a weekend calendar label).
- **Signal computation uses the trimmed panel** (see §8): the SMA-10 and
  the 12-month return leg are computed on the panel AFTER the
  common-valid trim — warmup restarts at the trim date.
- **Costs:** none modeled. Cash earns the 3-month T-bill rate (TBILL
  synthetic series from FRED DTB3; Nov 2026 fix, was 0%).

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

**Step 3 — selection (mode-dependent):**

- `ivy` (top-1): if at least one eligible asset, invest 100% in the
  eligible asset with the highest AvgRet; if no eligible asset, or all
  eligible AvgRets are NaN: 100% TBILL.
- `ivy_sleeves`: each eligible asset gets 20%; each ineligible asset's
  20% sleeve goes to TBILL. (AvgRet is computed but not used for
  selection in this mode; the SMA eligibility gate is the only
  selector.) Verified Nov 2026: sleeve weights are exactly {0.0, 0.2},
  mean TBILL weight 30.0%, 112 days fully in cash over 1994–2026.

**Warmup gate:** no weights at all are emitted until the monthly panel
has ≥ 13 month-ends (loop starts at index 12, so R12 has its full
lookback).

## 5. Portfolio construction

- `ivy`: single 100% position: the selected asset, or TBILL.
  Weights are binary (1.0 / 0.0); no partial positions, no leverage.
- `ivy_sleeves`: five 20% sleeves; each sleeve is 20% in its asset if
  eligible, else 20% TBILL. Sleeve weights are exactly {0.0, 0.2}
  (verified Nov 2026); the TBILL weight is 0.2 × (number of ineligible
  sleeves), mean 30.0% over 1994–2026.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Eligibility | Strict `P > SMA10`; exactly equal does not count |
| Top-1 pick | `idxmax` over eligible AvgRets → first in universe order wins ties |
| All-NaN eligible AvgRets | → 100% TBILL |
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
SMA10 → 100% TBILL (3-month T-bill rate).

## 11. Reference results (for validation, not for fitting)

From the file docstring (measured, no paper figure on file).
Runner trials, Nov-20-2026 panel (Yahoo closes through 2026-11-19
plus Nov-20 partial rows; FRED DTB3 through 2026-11-07, ffill'd),
`--strategy strategy_ivy`, 3 runs, 0 omitted:

- `ivy`: **6.62% CAGR / 0.3643 Sharpe / −38.74% MaxDD**
  (2008-06-02 → 2026-10-08), vs SPY buy-and-hold 11.85% / 0.60 / −50.7%
  and SPY-200D 9.79% / 0.78 / −24.4% on the same window (as previously
  recorded). Full window (1994-01-31 → 2026-11-20):
  **8.16% / 0.4646 / −38.74%**.
- `ivy_sleeves` (first honest measurement, after the Nov 20, 2026
  wiring fix): **4.98% / 0.6918 / −11.26%** (2008-06-02 → 2026-10-08);
  full window (1994-01-31 → 2026-11-20): **6.93% / 1.0361 / −11.26%**.
  Lower return than top-1, far shallower drawdown (worst trough
  2011-08-08).

Superseded figures (do not quote): the recorded 6.15% / 0.3555 /
−34.44% was never reproduced on the Nov-10 or Nov-20 panels
(data vintage drift); the pre-fix `ivy_sleeves` figures identical to
`ivy` (8.16% / 0.4646 / −38.74%) were the wiring bug, not sleeves
results. Before/after on one consistent panel: `ivy` bit-identical
8.16% / 0.4646 / −38.74% (top-1 path untouched); `ivy_sleeves`
8.16% / 0.4646 / −38.74% → 6.93% / 1.0361 / −11.26%.

Cash-leg fix (Nov 2026, same 2008-06-02 → 2026-10-08 window, canonical
stats, Nov-10-2026 panel): 6.57% / 0.3615 / −38.77% → 6.62% / 0.3643 /
−38.74%. Full-window runner trial (1994-01-31 → 2026-11-20):
8.16% / 0.4647 / −38.77% → 8.19% / 0.4663 / −38.74%; start date
unchanged. The effect is small because the cash leg is rarely held
(86 days at 100% cash in 1994–2026 for top-1; mean weight ~1%). NOTE:
the 6.15% / −34.44% recorded above was not reproduced on the Nov-10 panel
(the pre-fix trial already reads 6.57% / −38.77%) — pre-existing data
vintage drift, not caused by this fix; the before/after here are on one
consistent basis. NOTE (Nov 20, 2026 refresh): `ivy` reads 8.16%, not
the cash-leg trial's 8.19%, on the Nov-20 panel because the Nov 11–19
sessions were down for the holdings (runner equity 13.64 → 13.23 over
Nov 10 → 19); the validation-window figure reproduces exactly
(6.62% / 0.3643 / −38.74%).

## 12. Known deviations from the paper / write-up

1. **Top-1, not top-3:** Faber's published GTAA holds the top 3 of 5
   equal-weight; this file rotates 100% into the top 1. (The faithful
   top-3 is `strategy_ivy_top3.py`.)
2. **Extra SMA gate:** the 10M-SMA eligibility filter is this file's own
   addition (Faber used it in the QTAA variant, not in the GTAA
   rotation).
3. **Synthetic T-bill cash** (Nov 2026 cash-leg fix): the cash leg is
   a synthetic T-bill total-return series from FRED DTB3, earning the
   3-month Treasury rate. Previously a flat 0%-return `CASH` — cash
   months earned 0% vs ~T-bill yield in Faber's backtests.
4. **`ivy_sleeves` mode was broken as labeled — FIXED Nov 20, 2026:**
   the registry entry carried `"mode": "sleeves"`, but
   `IvyRotationFaberAlgo.__init__` never read it — the engine was
   always built with `mode="top1"`. `from_registry` now forwards
   `mode=cfg.get("mode", "top1")` and `__init__` passes it to
   `IvyRotationFaberCore`. Measured on the Nov-20 panel (runner,
   3 runs, 0 omitted): `ivy` bit-identical 8.16% / 0.4646 / −38.74%
   before/after; `ivy_sleeves` 8.16% / 0.4646 / −38.74% (mislabeled
   top-1) → 6.93% / 1.0361 / −11.26% (true sleeves). All pre-fix
   `ivy_sleeves` figures are superseded — do not quote them as
   sleeves results.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 5 tickers (trimmed to common valid)
M = last trading-day row of each calendar month in P      # resample("ME").last()
if len(M) < 13: emit all-zero weights; stop
for each month-end T = M[12], M[13], ...:
    for each asset i:
        SMA10[i] = mean of P[i] over the 10 month-ends ending at T
        eligible[i] = P[i](T) > SMA10[i]  (strict, both non-NaN)
        AvgRet[i] = (P(T)/P(T-3) + P(T)/P(T-6) + P(T)/P(T-12))/3 - 1
    E = {i : eligible[i]}
    if mode == "sleeves": w[i] = 0.20 for i in E, w[TBILL] = 0.20 * (5 - |E|)
    elif E empty or all AvgRet[E] NaN: w = 100% TBILL
    else: w = 100% in argmax AvgRet over E (ties -> universe order)
    emit w as decision weights for T   # Convention A; runner shifts +1
```
