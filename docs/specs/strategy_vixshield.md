# Implementation Spec — VIX Shield (BestFolio Original, 2025)

**File:** `strategy_vixshield.py` (class `VIXShield`)
**Source:** BestFolio Original (2025), "VIX Shield (BestFolio card)";
URL: https://bestfolio.app/strategies/vix-shield.
**Replication status:** LABELED RECONSTRUCTION. The published card
truncates the Calm branch; the Leveraged variant's exact rule is not
published (SPY→UPRO substitution is an ASSUMPTION). Monthly Sep-2026
scoreboard figures are NOT reproducible from the public rules
(ours −2.02% vs scoreboard +10.30%).
**Spec scope:** the `VIXShield` implementation and its 2 registry modes.

## 1. Modes

| Mode | Equity leg | Alt leg | Gold leg | Signal index |
|---|---|---|---|---|
| `vixshield_standard` | `SPY` | `DBMF` | `GLD` | `^VIX` |
| `vixshield_leveraged` | `UPRO` | `DBMF` | `GLD` | `^VIX` |

The leveraged mode is identical to the standard mode except that every
`SPY` allocation is replaced by `UPRO` (ASSUMPTION — the card's
"max-drawdown" note references a simulated 3x series, implying 3x equity
exposure in the risk-on state). All regime thresholds are identical.

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (from `VIXSHIELD_MODE_REGISTRY[<mode>]["tickers"]`):

| Role | Standard | Leveraged | Purpose |
|---|---|---|---|
| `equity` | `SPY` | `UPRO` | risk-on leg |
| `alt` | `DBMF` | `DBMF` | managed-futures diversifier |
| `gold` | `GLD` | `GLD` | gold diversifier |
| `vix` | `^VIX` | `^VIX` | signal index only (never held) |

Investable columns in B and X: the three legs only (`equity`, `alt`,
`gold`); `^VIX` is a signal asset. `run_daily_direct` raises
`ValueError` if any of the 4 required tickers is missing from the panel.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo; `DATA_SOURCES` yahoo =
  `DBMF, GLD, SPY, UPRO, ^VIX`).
- **Signal:** spot VIX (`^VIX`) daily closes; the 10-day SMA uses closes
  through day t only.
- **Runner default panel contract** (no `prepare_panel` override): the
  runner trims to the common-valid period.
- **Real fund history only:** DBMF launched 2019-05-08, so the honest
  backtest window starts 2019-05 (code takes the first row where ALL
  required tickers are valid, then adds 10 days). No simulated
  pre-inception proxies.

## 4. Signal computation (per trading day t)

`sma10(t)` = 10-day simple moving average of spot VIX through t.
`vx(t)` = spot VIX close.

Regimes are evaluated in this order (the Panic Reversal check runs first
and takes precedence over the others):

| Regime | Condition | Allocation (equity / alt / gold) |
|---|---|---|
| **Panic Reversal** | `vx(t) > 35` AND `vx(t) < sma10(t)` | 70% / 15% / 15% |
| **Crisis** | `sma10(t) ≥ 30` (and not panic) | 20% / 40% / 40% |
| **Elevated** | `sma10(t) ≥ 20` (and not panic/crisis) | 50% / 25% / 25% |
| **Calm (fallback)** | `sma10(t) < 20` (and sma10 not NaN) | 100% / 0% / 0% |

Constants: `VIX_SMA_DAYS = 10`, `PANIC_VIX = 35.0`, `CRISIS_SMA = 30.0`,
`ELEVATED_SMA = 20.0`.

- Panic condition is strict on both sides: `vx > 35` AND `vx < sma10`.
  Note that panic requires spot VIX to be *below* its own 10-day average
  while above 35 (a sharp reversal from an even higher spike).
- Crisis/elevated thresholds use `≥` on the SMA. The masks are mutually
  exclusive by construction (`~panic & (sma10 >= 30)`, etc.).
- Days where `sma10` is NaN (the first 9 trading days of the trimmed
  panel) get **all-zero weights** (no row matches any regime, including
  calm which requires `sma10.notna()`). They are warmup, not errors.
- The Calm branch (100% equity) is an ASSUMPTION — the published card
  truncates it ("Calm (fallback): VIX...").

## 5. Portfolio construction (per day t)

- Panic: 0.70 equity / 0.15 DBMF / 0.15 GLD.
- Crisis: 0.20 equity / 0.40 DBMF / 0.40 GLD.
- Elevated: 0.50 equity / 0.25 DBMF / 0.25 GLD.
- Calm: 1.00 equity.
- Weights always sum to 1.0 on regime days (B starts as zeros and each
  regime writes a complete row).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| `vx == 35` exactly | Not panic (strict `>`) |
| `sma10 == 30` exactly | Crisis (`≥`) |
| `sma10 == 20` exactly | Elevated (`≥`) |
| `vx == sma10` in the panic check | Not panic (strict `<`) |
| Regime priority | Panic > Crisis > Elevated > Calm |
| Leveraged equity leg | `UPRO` everywhere `SPY` appears (assumption) |

## 7. No additional gate

No recession gate, no secondary filter.

## 8. Warmup, validity, and start of track record

- `min_history_days = VIX_SMA_DAYS + 1 = 11`.
- `run_daily_direct`: `first_valid` = first row where all required tickers
  are non-NaN; `start = first_valid + 10 calendar days`; panel sliced
  `px.loc[start:]`.
- **QUIRK (as-is):** `+ pd.Timedelta(days=10)` is *calendar* days, not
  trading days — across a weekend/holiday stretch this can start the panel
  slightly before 10 *trading* days of VIX history exist, in which case the
  first 1–2 rows get all-zero weights (the `sma10.notna()` calm guard).
  No error; the runner's leading-zero trim handles it.
- The track record is fully invested from the first day `sma10` is valid
  (~2019-05-20 in the reference window).

## 9. Rebalance schedule and execution timing

- **Frequency:** daily. `B_d[t]` = weights decided at close t (Convention
  A: the code does NOT pre-shift; the comment documents an Oct 12, 2026
  fix that removed an internal shift which had produced a 2-day lag in
  library numbers while `main()` reported 1-day).
- **Signal → execution:** the runner's `B.shift(1)` applies the signal
  from the next trading day (no lookahead). `main()` replicates with
  `rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()`.
- `X_d = px[investable].pct_change().add(1.0).fillna(1.0)`.
- **Quirk (as-is):** `main()` does `prices = prices.ffill()` *before*
  calling `algo.run(prices)`; `run()` then applies
  `strip_until_all_tickers_valid`, so the ffill only matters for
  intra-panel gaps, not for the start date.

## 10. Worked example

Day t: spot VIX close = 36, 10-day SMA = 38.

- Panic check: `36 > 35` ✓ and `36 < 38` ✓ → Panic Reversal.
- Standard mode: 70% SPY / 15% DBMF / 15% GLD decided at close t,
  effective t+1. Leveraged mode: 70% UPRO / 15% DBMF / 15% GLD.

Same day with VIX close = 24, SMA = 26 → not panic; `26 ≥ 30`? No;
`26 ≥ 20`? Yes → Elevated: 50% SPY / 25% DBMF / 25% GLD.

## 11. Reference results (for validation, not for fitting)

Re-run 2026-10-12, Convention A t+1, yfinance data, 2019-05-20 → 2026-10-12:

- `vixshield_standard`: **15.75% CAGR / 1.17 Sharpe / −20.78% MaxDD**.
- `vixshield_leveraged`: **32.47% / 0.87 / −47.49%**.

FLAG — previously mislabeled figures are superseded: the numbers
32.29%/0.8614/−47.49% that once appeared on the standard mode's line were
the LEVERAGED mode's (corrected Oct 12, 2026); do not quote them for the
standard mode.

Scoreboard cross-check (NOT reproducible): Sep-2026 scoreboard row for
"VIX Shield Leveraged" claims Sep +10.3% / YTD +29.4% / 1Y +28.1%; our
replication gives Sep −2.02% / YTD 24.99% — the Sep figure is NOT
reproducible from the public rules.

## 12. Known deviations from the source / assumptions

1. **Calm branch (100% equity):** assumed — the card truncates it.
2. **Leveraged variant (SPY→UPRO in all four states):** assumed — the
   variant's exact rule is not published.
3. **Execution:** daily close signals, next-trading-day execution
   (library convention).
4. **Backtest starts 2019-05** (DBMF inception); no proxies.

## 13. Pseudocode

```
INPUT: daily closes for SPY/UPRO, DBMF, GLD, ^VIX
start = first date all four have data + 10 calendar days
sma10(t) = mean(VIX closes, trailing 10) through t
for each day t ≥ start:
    if VIX(t) > 35 and VIX(t) < sma10(t):      W = (0.70, 0.15, 0.15)
    elif sma10(t) ≥ 30:                         W = (0.20, 0.40, 0.40)
    elif sma10(t) ≥ 20:                         W = (0.50, 0.25, 0.25)
    elif sma10(t) is not NaN:                   W = (1.00, 0.00, 0.00)   # calm, assumed
    else:                                       W = (0, 0, 0)            # warmup
# equity column is SPY (standard) or UPRO (leveraged)
# B is decision-date; execution is t+1 via runner's B.shift(1)
portfolio daily return: r(d) = Σ_i B_i(d−1) × (X_i(d) − 1)
```

**CODE QUIRKS / DOC ISSUES (as-is):**
- The `ALGORITHM INTUITION` paragraph ("Bets that price above its long
  moving average...") describes a generic price-vs-moving-average trend
  filter, not this strategy's VIX-regime logic — **stale/copy-pasted
  documentation**, flagged as needing rewrite.
- `+ pd.Timedelta(days=10)` in `run_daily_direct` is calendar days, not
  10 trading days (§8).
