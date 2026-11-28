# Implementation Spec — Goldman Sachs Bull/Bear Market Indicator (goldman_bb)

**File:** `strategy_goldmanbb.py` (class `GoldmanBullBear`)
**Source:** Goldman Sachs Global Investment Research, "Bear Market
Indicator" — Peter Oppenheimer's team, first published Feb 2017, updated
in-window (2018/2020/2022/2024 refreshes). The GS note itself is
client-only; reconstructed from secondary coverage
(Finimize, Jul 2024, summarizing the six factors, percentile-rank
averaging, and 70%/40% bands).
**Replication status:** **LABELED RECONSTRUCTION** — GS never published
the exact percentile window, factor transforms, or vintage handling; every
such choice is OUR specification and is flagged `[OUR SPEC]` in the file.
No published GS return figure for a mechanical 70/40 switching rule exists
to validate against (GS publishes the indicator level, not a tradable
backtest).
**Spec scope:** the single mode `goldman_bb` in `GOLDMANBB_MODE_REGISTRY`
(with top-level `MODE_REGISTRY` alias).

## 1. Modes

| Mode | Rule | Allocations |
|---|---|---|
| `goldman_bb` | 6-factor composite (0–100%): > 70% → defensive; < 40% → equities; between → hold current | 100% BIL / 100% SPY |
| `goldman_bb_ext` | 6-factor composite, same thresholds; defensive leg is the DTB3-accrued TBILL series (§14) | 100% TBILL / 100% SPY |

The hysteresis band dominates the profile: only 3 allocation changes in 26
years in the reference data.

## 2. Universe (exact tickers and roles)

Per-mode `"tickers"` dict: `{"equity": "SPY", "cash": "BIL"}`.

Roles: `equity` = SPY, `cash` = BIL. The class stores both
`self.tickers` (list of values) and `self.roles` (the dict);
`required_tickers()` returns {SPY, BIL}.

DATA_SOURCES declares yahoo: BIL, SPY; fred: CPILFESL, DGS1, DGS2, DGS3MO,
GDP, GPDI, GSAVE, INDPRO, UNRATE; csv: cape_monthly.csv, fred_cache.csv,
goldmanbb_cache.csv.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes of SPY and BIL (the traded legs).
- **Macro composite** (`_load_macro`, module-level cache `_MACRO_CACHE`;
  `GBB_CACHE = ensure_cache("goldmanbb_cache.csv")` is evaluated at
  **import time** — importing the module requires the cache to exist or be
  buildable):
  - Shiller P/E (CAPE): `data/cape_monthly.csv`.
  - DGS1, DGS2, INDPRO, GDP, UNRATE: `data/fred_cache.csv` (monthly).
  - DGS3MO, CPILFESL, GSAVE, GPDI: `data/goldmanbb_cache.csv` (registered
    builder: `data/pull_goldmanbb.py`).
- **Six factors** (each oriented so a HIGH value = bearish), indexed by
  month Period:
  1. `cape` — Shiller P/E (higher = bearish).
  2. `fwd_spread` — 18m-forward 3m Treasury rate minus current 3m bill
     (inverted/negative = bearish). [OUR SPEC] forward rate from linear
     zero interpolation: `z18 = DGS1 + (DGS2−DGS1)×0.5`,
     `z21 = DGS1 + (DGS2−DGS1)×0.75`,
     `fwd = (z21×21 − z18×18)/3`; `fwd_spread = fwd − DGS3MO`.
     Par yields used as zero-coupon approximations. Factor percentile
     taken on `−fwd_spread`.
  3. `indpro_yoy` — industrial-production 12m % change. [OUR SPEC] ISM
     Manufacturing PMI is proprietary and not on FRED; proxied by
     INDPRO yoy. Orientation kept: a hot economy ranks as bearish (GS's
     counter-intuitive late-cycle logic).
  4. `balance` — (gross private saving − gross private domestic
     investment) / GDP (`(GSAVE − GPDI)/GDP`), quarterly ffill'd to
     monthly. Negative balance (spending > income) = bearish; percentile
     on `−balance`.
  5. `core_yoy` — core CPI (CPILFESL) 12m % change (higher = bearish).
  6. `unrate` — unemployment rate (LOWER = bearish, late-cycle
     tightness); percentile on `−unrate`.
- **Percentile ranks (PIT-safe):** each factor is ranked within its
  **expanding history** (`_expanding_percentile`: `expanding(min_periods=120)
  .rank(pct=True).iloc[-1] × 100`), so the rank at month T uses only values
  ≤ T. Minimum 120 monthly observations per factor
  (`MIN_HISTORY_MONTHS = 120` module constant).
- **1-month publication lag:** the whole percentile frame is `shift(1)` —
  the composite at month T uses macro data for T−1.
- **Composite:** row-wise mean of the six percentiles (0–100%); rows with
  any factor missing are dropped (`dropna`), so the composite starts when
  the last-starting factor (18m-forward spread, DGS2 from 1976) has 120
  months of history — ~Nov 1997 in the reference data.

## 4. Signal computation (per month-end) — hysteresis state machine

`_monthly_signal()` iterates the composite in chronological order with
persistent state `cur` (initialized to `"risk"` — [OUR SPEC] first signal
with no prior state defaults to risk-on/SPY):

- `v > 70.0` (DERISK) → `cur = "def"` (100% BIL).
- `v < 40.0` (RISK_ON) → `cur = "risk"` (100% SPY).
- Between (40–70) → `cur` unchanged (hold current position — the band is a
  hysteresis zone, not a third allocation).

Both comparisons are strict: exactly 70.0 or 40.0 holds the prior state.
`run_daily_direct` maps each month-end to its composite Period
(`sig.get(me.to_period("M"), "risk")` — months with no composite value
default to "risk"), then zeroes all weights before the first real signal
date (`sig.index[0]`, ~Nov 1997) so nothing is allocated on lookahead-free
grounds before the indicator exists.

## 5. Portfolio construction

Single-state, all-or-nothing: 100% SPY or 100% BIL, held for months/years
at a time. In the reference data the rule made only 3 allocation changes
in 26 years: derisked Nov 1997–Dec 2008, risk-on Dec 2008–May 2018,
derisked since May 2018.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Derisk | strict `composite > 70` |
| Re-risk | strict `composite < 40` |
| Band interior (incl. exactly 40.0 / 70.0) | hold prior state |
| Initial state | `"risk"` (SPY) — [OUR SPEC] |
| Month-end with no composite value | defaults to `"risk"` in the lookup, but weights are zeroed before the first real signal date |
| Weight invariant | all-or-nothing by construction |

## 7. Gates/filters

The composite's 70/40 bands ARE the gate; there is no separate Sahm,
trend, or vol filter in this file. The 1-month publication lag and the
expanding-window percentiles are the anti-lookahead devices.

## 8. Warmup, validity, and start of track record

- The operative warmup is the composite's: 120 monthly observations per
  factor + 1-month publication lag. In the reference data the first signal
  is ~Nov 1997 (first print was > 70%, hence "derisked Nov 1997").
- `run_daily_direct`: `B` is zeroed for all dates before the first signal
  date — no allocation before the indicator exists.
- **Panel contract (Oct 18, 2026):** GoldmanBullBear does **not** override
  `Algo.prepare_panel` — the runner's default trim applies
  (`dropna(how="any")` over SPY/BIL). The macro composite is built from
  the FRED/cape caches independently of the price panel, so no indicator
  reaches behind the price-panel trim; the default contract is safe.
  `required_tickers()` returns {SPY, BIL} so the runner prices exactly the
  two traded legs.
- Note: `GBB_CACHE = ensure_cache("goldmanbb_cache.csv")` runs at module
  import — the runner must have built (or be able to build) that cache
  before importing the strategy.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, but effectively event-driven — the
  portfolio only trades when the composite crosses a band edge.
- **Execution:** monthly state is forward-filled onto the daily index with
  **decision-date convention** (no internal shift — "the runner's
  B.shift(1) applies each month-end decision from the next trading day —
  Convention A; NO pre-shift here"). Between decisions the allocation is
  held constant.

## 10. Worked example

Composite at Nov-1997 month-end = 74% > 70 → 100% BIL. It stays 100% BIL
through every subsequent month-end until the composite prints < 40%
(Dec-2008 month-end) → 100% SPY, held until the composite prints > 70%
again (May-2018 month-end) → 100% BIL, held since. A composite print of
55% in any month changes nothing.

## 11. Reference results (for validation, not for fitting)

Our backtest (2007-06-01 → 2026-10-13, Convention A), from the file
docstring:

- `goldman_bb`: **8.30% CAGR / 0.72 Sharpe / −27.13% MaxDD** vs SPY
  buy-and-hold 10.74% / 0.55 / −55.19% over the same window — about half
  the drawdown at a ~2.4pp annual return cost.

Sanity vs GS's published indicator: composite > 70 before the 2000 top,
2007–08, and 2021–22; < 40 in 2009 and briefly in 2020 — directionally
consistent. **KNOWN DEVIATION (not tuned away):** our composite stays
structurally elevated (persistent US private-sector deficit pins the
balance factor near its bearish extreme; CAPE near all-time highs), so it
has not printed < 40% since 2009 and sat in BIL through the entire
2019–2021 bull market (+2.3% vs SPY +99.7%). GS's published indicator falls
below 40 more readily — their exact percentile windows/transforms are
undisclosed, so the level gap is expected.

## 12. Known deviations from the paper

1. **All [OUR SPEC] choices** (§3–§4): INDPRO-yoy PMI proxy; par-yield
   18m-forward spread; (GSAVE−GPDI)/GDP balance; expanding percentile
   window with 120-month minimum (GS's window undisclosed); 1-month
   publication lag; first-signal default to SPY.
2. The mechanical 70/40 switching backtest is our construction — GS
   publishes the indicator level, not a tradable backtest.
3. Execution follows the library's Convention A (next trading day).

## 13. Pseudocode

```
INPUT: monthly macro caches (fred_cache, goldmanbb_cache, cape_monthly);
       daily closes for SPY, BIL
# Composite (built once, cached):
for each factor f in {cape, -fwd_spread, indpro_yoy, -balance, core_yoy, -unrate}:
    pct_f[t] = percentile rank of f[t] within f[..t]   # expanding, min 120 obs
composite = mean(pct_f) over the 6 factors, dropna rows
composite = composite.shift(1)                          # 1-month publication lag
# Hysteresis state machine:
cur = "risk"
for each composite month t (chronological):
    v = composite[t]
    if v > 70:  cur = "def"
    elif v < 40: cur = "risk"
    state[t] = cur
# Daily weights:
for each month-end me in price panel:
    st = state.get(me as Period, "risk")
    Bm[me] = 1.0 on (SPY if st=="risk" else BIL)
B = Bm ffwd onto daily index; B[dates < first signal date] = 0
X = daily gross returns (SPY, BIL)
# runner evaluates (B.shift(1) * (X - 1)).sum(axis=1)
```

## 14. Low-drawdown `_ext` mode (Nov 25, 2026, batch D1)

Same 6-factor composite, same 70/40 hysteresis thresholds; only the
defensive leg changes from BIL to TBILL, the synthetic DTB3-accrued
T-bill series (FRED DTB3, monthly rate accrued at the prior month-end
rate, spread geometrically over the month's trading days — the
`strategy_ivy.py` pattern; DTB3 in `data/fred_cache.csv` covers
1954-01-04→2026-11-06). TBILL earns 1.52%/yr vs BIL 1.41%/yr over
2007-05-30→2026-11-23 (gross). The runner's panel never contains
TBILL; `run_daily_direct` injects it after column selection and
before the 2-column check (required because `required_tickers()`
makes the runner hand a SPY-only panel).

| Mode | Defensive leg | Full window (total-return leg) | Overlap window 2007-05-31→2026-11-23 |
|---|---|---|---|
| `goldman_bb_ext` | TBILL | 9.48% / 0.95 / −19.35% / −16.22%, 1993-01-29→2026-11-23 | 9.95% / −19.35% / −16.22% vs original 9.92% / −19.35% / −16.22% (+0.04pp) |

Figures are CAGR / Sharpe / MaxDD-daily / MaxDD-monthly from the
FILE_FILTER trial grading output (55 ran, 0 omitted). MaxDD matches
the original exactly on both windows — the drawdown episode is
unchanged; the cash swap is a pure yield residual.
