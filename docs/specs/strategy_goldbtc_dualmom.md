# Implementation Spec — Dual Momentum Allocation Between Physical Gold and Bitcoin (goldbtc_dualmom)

**File:** `strategy_goldbtc_dualmom.py` (class `GoldBtcDualMomentum`,
results dataclass `GoldBtcDualMomResults`)
**Source:** Radovan Vojtko & Cyril Dujava (Quantpedia own-research note,
6 May 2026), "Dual Momentum Allocation Between Physical Gold and Bitcoin
(Digital Gold)"
(URL: https://quantpedia.com/dual-momentum-allocation-between-physical-gold-and-bitcoin-digital-gold/;
PDF snapshot `docs/literature/web/goldbtc-dualmom-quantpedia/paper-page.pdf`,
2026-10-17).
**Replication status:** implemented from the public rules as stated in the
article — a **labeled reconstruction of a practitioner research note, not
a peer-reviewed paper**. Deviations D1–D5 below.
**Spec scope:** all 4 modes in `GOLDBTC_DUALMOM_MODE_REGISTRY`.
⚠️ Registry has **no top-level `MODE_REGISTRY` alias** in this file.
⚠️ UNUSUAL ENGINE: `run()` is **overridden** (it does not define
`run_daily_direct`) and returns a `GoldBtcDualMomResults(B, X, equity)`
named tuple — NOT an `AlgoResult`. Equity is computed internally with a
T+1 shift.

## 1. Modes

| Mode | Lookbacks | Vol cap | Label |
|---|---|---|---|
| `gb_4w` | [4] | none | 4-week lookback sleeve of the published composite |
| `gb_8w` | [8] | none | 8-week headline (published 79.91% CAGR / 1.64 / −43.94%) |
| `gb_12w` | [12] | none | 12-week lookback sleeve of the published composite |
| `gb_comp_4812` | [4, 8, 12] | 0.20 | signal-average of 4/8/12w with 20% vol cap (published 12.01% / 1.37 / −12.27%) |

(Published figures: Dec 2018–Apr 2026, from the source article.)

## 2. Universe (exact tickers and roles)

Per-mode `"tickers"` dict (shared `_GB_TICKERS`):

| Role | Ticker | Note |
|---|---|---|
| `gold` | GLD | physical gold leg |
| `crypto` | BTC-USD | digital gold leg |
| `cash` | BIL | absolute-filter fallback — earns the 3-month T-bill rate; the unallocated weight (absolute-filter months + vol-cap scale-down remainder) sits in BIL |

Cash leg (Nov 2026 fix, D5): the cash role is BIL, loaded from the
runner panel like any other ticker. `required_tickers()` returns
`[GLD, BTC-USD, BIL]` and `run()` assigns `B[BIL] = 1 − B[GLD] −
B[BTC-USD]` (clipped at 0). Previously the role was a virtual `CASH`
earning 0% and the absolute filter was implemented as zero weight on
both legs (the runner synthesized a flat-1.0 CASH series). DATA_SOURCES
declares yahoo: BTC-USD, GLD, BIL.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes of GLD, BTC-USD and BIL (Yahoo). Dedupe index
  (keep first); zeros replaced with NaN and ffill'd. BTC is
  session-aligned to GLD's NYSE calendar; the library runner drops weekend
  bars (deviation D2).
- **Signal calendar:** **Wednesday closes** — `prices.resample("W-WED").last()`
  (dropna how="all"), i.e. the last available bar on or before each
  Wednesday (holiday-safe, D2). Weekly rebalance cadence.
- **Momentum:** trailing total return over the lookback in WEEKLY bars:
  `ret = wc / wc.shift(n) - 1`.
- **Vol cap:** trailing 26-week (`VOL_WINDOW_WEEKS = 26`) annualized
  realized vol (×√52) of the composite sleeve's weekly returns.

## 4. Signal computation (per Wednesday decision date)

For each lookback n, the sleeve emits 100% / 100% / BIL:

```
valid = ret_gold and ret_crypto both non-NaN
hold_gold   = valid AND (ret_gold >= ret_crypto) AND (ret_gold >= 0)
hold_crypto = valid AND (ret_crypto > ret_gold) AND (ret_crypto >= 0)
```

- Relative winner = higher trailing return; **ties go to gold** (`>=`).
- Absolute filter: the winner's trailing return must be ≥ 0, else BIL
  (100% cash leg). With a two-asset universe this equals "cash when both
  lookbacks print negative".
- The composite (`gb_comp_4812`) averages the three sleeve weight frames
  (each leg's composite weight ∈ {0, 1/3, 2/3, 1}; row sum ≤ 1, remainder
  is BIL).
- **Vol cap (composite only, D3):** `scale = min(1, 0.20 / trail_vol)`,
  composite weights multiplied by scale. The article does not spell out
  the scaling mechanics — `min(1, target/vol)` is our implementation.
- **Signal-defined gate:** no weights are emitted before the first
  Wednesday on which the sleeve signal is defined for **EVERY** lookback
  (AND, not OR) AND the vol scaler is defined (when capped). B and X are
  both trimmed to start there.

## 5. Portfolio construction

Weekly target: 100% of the winning sleeve's leg (or BIL), or the
signal-averaged composite scaled to the 20% vol cap (remainder in BIL).
Single/dual sleeve — never a blend of gold AND crypto in one sleeve
(each sleeve is all-or-nothing; the composite is the average of three
all-or-nothing sleeves).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Relative leg ties | `ret_gold >= ret_crypto` → gold wins ties |
| Absolute filter | winner's trailing return ≥ 0 required; exactly 0.0 stays invested |
| Both negative | BIL (100% cash leg) |
| Missing weekly data | sleeve invalid → BIL for that sleeve |
| Composite definedness | ALL lookbacks defined (AND); otherwise zero weights |
| Vol scaler | `min(1, 0.20/trail_vol)`; NaN vol → zero weights (via gate) |

## 7. Gates/filters

The absolute-momentum filter (winner's trailing return < 0 → BIL) is the
only regime gate; there is no Sahm gate or trend filter in this file.

## 8. Warmup, validity, and start of track record

- Constructor: `min_history_days = (max_lb + 26) × 7` (the 26 = vol-cap
  window in weeks): gb_4w → 210d, gb_8w → 238d, gb_12w → 280d,
  gb_comp_4812 → 266d.
- The signal-defined gate (§4) is the operative warmup: first Wednesday
  with all lookback returns and (if capped) the vol scaler defined.
- **Panel contract (Oct 18, 2026):** GoldBtcDualMomentum does **not**
  override `Algo.prepare_panel` — the runner's default trim applies
  (`dropna(how="any")`). `run()` additionally trims B and X to the first
  signal-defined Wednesday. No indicator reaches behind the trim date
  (weekly momentum needs n weekly bars from the panel as given), so the
  default contract is safe.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** weekly, at Wednesday's close (last bar on or
  before Wednesday).
- **Execution:** Wednesday decisions are forward-filled onto the daily
  index (decision-date convention); `run()` itself computes
  `port = (B.shift(1) × (X − 1)).sum(axis=1)` — **positions take effect
  the next trading day, computed inside the method** (no lookahead). The
  returned `equity = (1 + port.fillna(0)).cumprod()`. `B` carries an
  explicit BIL column (`1 − GLD − BTC` weight); `X` carries BIL daily
  gross returns from the panel.
- No transaction costs modeled (the paper likewise reports gross, D4).

## 10. Worked example (gb_8w, Wednesday d)

8-week trailing returns: GLD +12%, BTC +25%. Relative winner = BTC
(25% > 12%) and 25% ≥ 0 → 100% BTC-USD effective the next trading day.
If GLD −5%, BTC −15% → both negative → 100% BIL.
In `gb_comp_4812`, the 4w/8w/12w sleeves vote independently; e.g. sleeves
{gold, crypto, cash} → 1/3 GLD + 1/3 BTC + 1/3 BIL, then scaled by
min(1, 0.20/trail_vol).

## 11. Reference results (for validation, not for fitting)

Published by the source (Dec 2018–Apr 2026):

- `gb_8w` (headline): **79.91% CAGR / 1.64 Sharpe / −43.94% MaxDD**
- `gb_comp_4812`: **12.01% CAGR / 1.37 Sharpe / −12.27% MaxDD**
- Benchmark context (same window): BTC buy-and-hold −77.49%, GLD −20.71%,
  50/50 −50.99%.

Drawdown anatomy (from source): 8-week headline −43.94% — the absolute
filter cannot react within a week to a joint waterfall, and failed
leadership flips whipsaw the weekly rebalance. Composite −12.27% — the
vol cap, not the signal, does most of the drawdown work.

Our validation (same Dec 2018–Apr 2026 window, canonical stats,
weekday calendar, Nov-10-2026 panel vintage) — cash leg = BIL (D5 fix,
Nov 2026):

- `gb_8w`: **81.84% CAGR / −50.48% MaxDD** (was 81.28% / −50.74% with
  zero-yield cash) vs published 79.91% / −43.94%.
- `gb_comp_4812`: **43.55% / −34.06%** (was 42.10% / −34.44%) vs
  published 12.01% / −12.27% — the composite gap is the D3 vol-cap
  interpretation, unchanged by the cash-leg fix.
- Full-window runner trial (first signal → 2026-11-20): gb_4w 63.94%,
  gb_8w 75.45%, gb_12w 68.50%, gb_comp_4812 37.19% (was 63.42% / 75.42% /
  67.98% / 36.03% with zero-yield cash). Start dates unchanged except
  gb_8w, 2014-12-03 → 2014-11-12: the first three weeks were 100% cash,
  which previously returned exactly 0% and was trimmed as a leading flat
  stretch; with BIL they accrue T-bill yield, so the track now starts at
  the first signal date.

## 12. Known deviations from the paper

1. **D1:** BTC data is BTC-USD daily closes (Yahoo) session-aligned to
   GLD's NYSE calendar; the paper resampled Bitfinex hourly BTC to GLD
   closing timestamps.
2. **D2:** weekday-only calendar (the library runner drops weekend bars);
   the paper's Wednesday-close logic is replicated as "last bar on or
   before Wednesday".
3. **D3:** the 20% vol cap scaling mechanics (`min(1, 0.20/trail_vol)`) are
   our implementation — the article does not spell them out.
4. **D4:** no transaction costs modeled (paper likewise reports gross).
5. **D5 (Nov 2026 cash-leg fix):** cash leg = BIL (3-month T-bill
   rate). The article parks the sleeve in cash on the absolute filter;
   the original build left the unallocated weight earning 0% (virtual
   `CASH`, zero weight on both legs). Per the library cash-leg
   principle every cash leg earns the 3-month Treasury rate. Effect is
   small (+0.0–1.2pp CAGR on the full window; +0.5–1.4pp on the paper
   window) — see §11.

## 13. Pseudocode

```
INPUT: daily closes for GLD, BTC-USD (deduped; zeros -> NaN -> ffill)
wc = Wednesday closes (resample W-WED last, dropna all)
for each lookback n:
    ret_g = wc[GLD]/wc[GLD].shift(n) - 1 ; ret_c likewise
    sleeve_n = 1.0 on GLD where (both valid and ret_g >= ret_c and ret_g >= 0)
               1.0 on BTC where (both valid and ret_c > ret_g and ret_c >= 0)
               0.0 elsewhere                                    # ties -> GLD
w_wk = mean of sleeves over lookbacks
if vol_cap is not None:
    wk_rets = (w_wk.shift(1) * wc.pct_change()).sum(axis=1)
    trail_vol = wk_rets.rolling(26, min_periods=26).std() * sqrt(52)
    w_wk = w_wk * min(1, 0.20/trail_vol)
first = first Wednesday with every sleeve defined (and vol scaler defined if capped)
B = w_wk ffwd onto daily index, trimmed to start at first
B[BIL] = 1 - B[GLD] - B[BTC-USD]                       # cash leg earns BIL (D5)
X = daily gross returns incl. BIL, trimmed to start at first
port = (B.shift(1) * (X - 1)).sum(axis=1)          # T+1 execution, inside run()
equity = (1 + port.fillna(0)).cumprod()
```
