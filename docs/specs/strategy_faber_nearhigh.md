# Implementation Spec — Faber Near-High Gate (5% distance-to-high)

**File:** `strategy_faber_nearhigh.py` (class `FaberNearHigh`)
**Source:** Meb Faber (2024), "What is the Safest Investment Asset?" (SSRN
5271323; posted May 2025, written Feb 2024). The paper's core finding: across
U.S. stocks, foreign equities, commodities, REITs, and gold, REMAIN INVESTED
ONLY WHEN AN ASSET IS WITHIN 5% OF ITS ALL-TIME OR 12-MONTH HIGH — reduces
drawdowns and volatility while preserving or enhancing returns.
**Replication status:** LABELED RECONSTRUCTION — the rule is fully specified
in the SSRN abstract (5% distance-to-high gate on the five named asset
classes); the SSRN PDF download was blocked ("Content Blocked") and no
author-hosted copy was found. The abstract publishes no hard performance
table, so there is no numeric target to hit.
**Spec scope:** both registry modes. This file supersedes the deprecated
`strategy_faber12mhigh.py` (same 5%-band rule, plus the ATH variant here;
cash SHY here vs BIL there; universe carries GLD/gold here vs AGG/bonds
there).

## 1. Modes

| Mode | High reference | Rule |
|---|---|---|
| `faber_nearhigh_ath` | All-time high | Hold asset iff month-end close ≥ 0.95 × running all-time high (expanding max, no lookahead) |
| `faber_nearhigh_12m` | Trailing 252-trading-day high | Hold asset iff month-end close ≥ 0.95 × trailing 252d high |
| `faber_nearhigh_ath_ext` | All-time high | Same rule as `faber_nearhigh_ath`, commodities DBC→PCRIX |
| `faber_nearhigh_12m_ext` | Trailing 252-trading-day high | Same rule as `faber_nearhigh_12m`, commodities DBC→PCRIX |

**Batch E2 `_ext` modes (Nov 25, 2026; low-drawdown audit §2):** the
two `_ext` modes are the same rules with DBC→PCRIX in the commodities
sleeve (different commodity index + TIPS collateral — a labeled PROXY,
not a same-index splice). Seam: PCRIX first valid 2002-07-01; windows
start 2004-11-30 (GLD 2004-11-18 + 12m). Measured overlap cost
(total-return legs, 2006-02-06→2026-11-23): PCRIX trails DBC by
−0.53pp/yr CAGR, monthly-return corr 0.907. Runner-verified (FILE_FILTER
trial run 2, Nov 25, 2026, EXIT=0, 79 runs, 0 omitted), monthly leg:
`faber_nearhigh_12m_ext` 2004-11-30→2026-11-23, 8.01%/0.67/MaxDD-d
−23.38% (MaxDD-m −20.39%); `faber_nearhigh_ath_ext` same window,
7.82%/0.64/MaxDD-d −28.79% (MaxDD-m −26.04%). Overlap vs originals
(2006-02-28→2026-11-23): −2.15pp / −1.06pp CAGR — FAIL (bar 0.30pp).
Decomposed by the T3 method (standalone reproduction to 0.0
max|diff|): holdings differ in 103/249 (12m) and 30/249 (ath) overlap
months. The 12m gap is the 2008 commodity episode: 2008-04/05 the
original held 100% DBC while the `_ext` held 100% SHY (PCRIX was not
near its 12m high when DBC was — missed +15.21% vs −1.07% in two
months), and in the 8 months the original holds DBC it beat PCRIX by
+2.59pp/mo on average (+31pp/yr ann. — the mode holds commodities
exactly when they spike, and DBC spikes harder than PCRIX). The ath gap
is the same 2008-03/04/05 episode with fewer flips; its MaxDDs are
IDENTICAL to the original's. KNOWN DISCREPANCY: the `_ext` modes trail
their originals by 1–2pp/yr on the overlap — the PCRIX proxy is a
materially worse commodity sleeve in this near-high rule, not just a
worse leg.

Both modes: capital split EQUALLY among qualifying assets ("remain invested"
in what is near its high); if NO asset qualifies → 100% SHY. Note the paper's
phrasing "within 5% of its all-time or 12-month high": since the ATH is always
≥ the 12m high, the union condition collapses to the ATH gate; the two modes
are the faithful split of the two named references.

## 2. Universe (exact tickers and roles)

Paper's five asset classes → tradeable ETF proxies (shared `_TICKERS` dict;
both modes use identical tickers):

| Role | Ticker |
|---|---|
| `us_stocks` | SPY |
| `foreign` | EFA |
| `commodities` | DBC |
| `reits` | VNQ |
| `gold` | GLD |
| `cash` | SHY (dashboard convention: 3m T-bill proxy) |

`SLOT = 1/5`, `GATE = 0.95`, `HIGH_12M_DAYS = 252`. If any of the 6 tickers is
missing from the input panel, month-end construction raises (no silent
drops).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Month-end closes:** per-asset last observed daily close within each
  calendar month (`month_end` helper); histories are INTERSECTED across the
  five assets — no weights are emitted before every asset has traded
  (no zero-filling through the warmup). First month-end with all five
  trading: **2006-02-28** (DBC inception 2006-02-06).
- **ATH reference:** `cm.expanding(min_periods=1).max()` on the month-end
  close panel — running all-time high through the signal month (includes T;
  no lookahead since it is backward-looking).
- **12m reference:** daily `rolling(252, min_periods=1).max()` per asset,
  sampled at month-end — trading-day precision, backward-looking, the
  month-end close included.
- **Gate:** `near_high = (cm / ref) >= GATE` — boundary inclusive.

## 4. Signal computation (per signal date T)

1. Build the month-end close panel `cm` over the intersected history.
2. Build the reference `ref` (ATH expanding max, or 12m daily rolling max
   sampled at month-end).
3. `qual(T)` = assets with `cm(T)/ref(T) ≥ 0.95`.
4. If qual non-empty: each qualifier gets `1/len(qual)`.
5. If qual empty: 100% SHY.
6. Monthly weights sum to 1.0 by construction (equal split of 1.0, or all to
   SHY).

## 5. Portfolio construction (per signal date T)

- **Concentration, not fixed slots:** capital is concentrated equally in what
  qualifies (1/n_qualifiers), NOT 20%-slot-with-cash — the natural reading of
  the paper's "remain invested" phrasing. A fixed-slot variant would be more
  defensive but is not what the paper's return claim describes (documented
  deviation choice #2).
- **Cash leg:** SHY only when nothing qualifies.
- Weights sum to exactly 1.0 on every signal date.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Gate boundary | `≥ 0.95` — exactly 5% below the high qualifies |
| No qualifier | 100% SHY (both modes) |
| Partial history | Intersected away — no signal until all five assets trade |

## 7. Warmup, validity, and start of track record

- **Warmup is data-driven, not parameter-driven:** `min_history_months = 1`;
  the backtest starts at the first month-end with all five assets trading
  (2006-02-28). Both references use `min_periods=1`, so no rolling-window
  warmup is needed.
- `run_daily_direct` raises `ValueError` if no valid signal exists.
- **Panel contract — FLAGGED, see §10:** the strategy computes its reference
  (especially the ATH expanding max) on the FULL panel it receives and needs
  SHY valid from the strategy's start. For the code's validated behavior the
  runner must hand this strategy the **FULL untrimmed panel** — i.e. the class
  MUST override `prepare_panel` to return the panel as-is. **The override is
  currently missing.** Under the runner's default `prepare_panel` (trim to
  common valid period), on a raw-Yahoo panel the trim binds on SHY
  (inception 2007-11-30): (a) the 2006-02 → 2007-11 signals are dropped
  entirely; (b) the ATH expanding max RESTARTS at the trim date, missing
  pre-trim highs (e.g. SPY's Oct-2007 ATH) and making the gate materially
  more permissive in 2008; (c) the 12m variant additionally loses its first
  252 trading days of signals (≈ first live signal 2008-11 instead of
  2007-02). **Reviewer action required:** add the `prepare_panel` override,
  or formally accept the trim-path behavior and regenerate reference
  results on it.
- **SHY-history hazard (companion flag):** the file's validated path
  (`_load_prices`) reads `data/taa_prices.csv`, whose SHY series is proxied
  back to 2002-07-30. On a raw-Yahoo runner panel SHY starts 2007-11-30; if
  the full panel is passed and a 2006–2007 month goes 100% SHY, SHY prices
  are NaN and `X_d`'s `.fillna(1.0)` silently books 0% instead of T-bill
  yield. The panel the runner provides must therefore carry SHY valid from
  2006-02-28 (or the strategy needs an explicit pre-SHY cash proxy).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on month-end signals.
- **Signal → execution:** month-end signal applied from the **next trading
  day** (T+1) — Convention A, no pre-shift inside this file, no lookahead.
- **Between signals:** weights held constant (forward-filled). No intra-month
  trading.
- **Costs:** none modeled.

## 9. Worked example

At month-end T (12m mode):

| Asset | Close | Trailing 252d high | Close/High | Qualifies? |
|---|---|---|---|---|
| SPY | 410 | 420 | 0.976 | yes |
| EFA | 68 | 75 | 0.907 | no → SHY |
| DBC | 24 | 24.5 | 0.980 | yes |
| VNQ | 88 | 95 | 0.926 | no → SHY |
| GLD | 180 | 195 | 0.923 | no → SHY |

Qualifiers: SPY, DBC → 1/2 each. (Note: this is the concentrated reading —
the non-qualifiers' capital is NOT parked in SHY; only a fully-empty
qualifier set goes to SHY.)

## 10. Reference results (for validation, not for fitting)

Re-measured 2026-10-14 (after the #102 lookahead fix), 2006-02-28 →
2026-10-14, month-end signals, T+1 execution:

- `faber_nearhigh_ath`: **8.74% CAGR / 0.68 Sharpe / −28.79% MaxDD**
- `faber_nearhigh_12m`: **10.69% CAGR / 0.85 Sharpe / −20.59% MaxDD**
- Equal-weight buy-and-hold of the same five ETFs: 8.22% / 0.52 / −46.51%

Both modes confirm the paper's claimed DIRECTION (lower volatility/drawdown,
preserved-or-better returns); the 12m variant beats B&H on all three metrics.
Directional check only — the abstract publishes no hard numbers. Full detail:
`data/faber_nearhigh_validation.csv` (includes the EW benchmark).

## 11. Known deviations from the source

1. **ETF proxies** for the paper's asset classes (the paper's underlying
   series are not named in the abstract).
2. **Equal-weight-among-qualifiers with 100% SHY only when nothing
   qualifies** — the natural reading of "remain invested only when..."; a
   fixed-slot-with-cash variant would be more defensive.
3. **Monthly month-end cadence** (the paper's frequency is not stated in the
   abstract).
4. **Execution:** signal applied from the next trading day (library
   no-lookahead convention).

## 12. Pseudocode

```
INPUT: daily adjusted-close panel P for SPY, EFA, DBC, VNQ, GLD, SHY
       (FULL panel with SHY valid from 2006-02-28 — see §7 flags)
for each asset role r in {us_stocks, foreign, commodities, reits, gold}:
    cm[r] = last trading close of each calendar month (dropna)
idx = intersection of the five assets' month-end indexes     # ≥ 2006-02-28
cm  = month-end close panel on idx                            # no zero-filling
if reference == "ath":
    ref = cm.expanding(min_periods=1).max()                   # running ATH
else:
    ref = daily rolling(252, min_periods=1).max() per asset, sampled at month-end
for each signal date T in idx (chronological):
    qual = [r : cm[r](T)/ref[r](T) >= 0.95]
    if qual:  w[ticker(r)] = 1/len(qual) for r in qual
    else:     w[SHY] = 1.0
    assert sum(w) == 1.0
    emit w for signal date T
# Daily (Convention A — runner applies the one-day execution lag):
px = P[all six tickers] from first signal date; monthly weights forward-filled
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
