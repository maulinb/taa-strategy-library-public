# Implementation Spec — ACA Stocks Sleeve (Stoken ACA pair, standalone)

**File:** `strategy_aca_stockssleeve.py` (class `ACAStocksSleeve`, extends
`ACASingleSleeve` in `strategy_aca_goldsleeve.py`, which extends
`StokenACADaily` in `strategy_aca.py`)
**Source:** Dick Stoken (2012), *Active Combined Asset*; BestFolio strategy
card "ACA Stocks Sleeve (SPY/IEF)" variant, published Aug 7, 2026
(URL: https://bestfolio.app/strategies/aca).
**Replication status:** verified replication.
**Spec scope:** the single `aca_stocks_sleeve` registry mode. Channel
mechanics are inherited unchanged from `ACASingleSleeve.get_signals` /
`StokenACADaily._previous_high` / `_previous_low` (identical engine to the
REIT sleeve; only the pair and no lookback inversion differ — the gold
sleeve inverts to 252/126/126, this file does not).

## 1. Modes

| Mode | risk | defensive | cash | upper_lookback | lower_lookback | defensive_lower_lookback |
|---|---|---|---|---|---|---|
| `aca_stocks_sleeve` | SPY | IEF | BIL | 126 | 252 | 252 |

One mode only. Label: "ACA Stocks Sleeve (SPY/IEF) standalone at 100%".

## 2. Universe (exact tickers and roles)

| Role | Ticker | Purpose |
|---|---|---|
| risk | `SPY` | SPDR S&P 500 ETF — the risk-on leg |
| defensive | `IEF` | iShares 7–10 Year Treasury Bond ETF — the defensive leg |
| cash | `BIL` | SPDR Bloomberg 1–3 Month T-Bill ETF — fallback when IEF itself is below its channel |

Full traded universe = the 3 tickers above (declared in `DATA_SOURCES.yahoo`).
If any of the 3 is missing from the input price panel, `get_signals` raises
`ValueError` (fail loudly — never silently drops a ticker).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (split- and dividend-adjusted). All
  channels and returns are computed from these.
- **Signal calendar:** every trading day. The channel state is evaluated on
  each daily close; there is no monthly clock.
- **Channels are strictly trailing:** the 126/252-day high/low on day `t`
  are computed from closes on days `t−lookback … t−1` only
  (`series.shift(1).rolling(lookback, min_periods=lookback)`), so the
  signal decided at close `t` uses no information from `t`'s own close
  beyond the comparison price itself. No lookahead.
- **Signal computation uses the full, untrimmed panel:** channels are
  computed on the complete daily panel before any trimming. See §8.

## 4. Signal computation (per trading day t)

Let P(t) be the close of the risk asset (SPY) on day t,
Q(t) the close of the defensive asset (IEF) on day t.

**Step 1 — channels (prior-day, exact):**

- `upper(t)` = max{ P(t−126), …, P(t−1) } (126-trading-day prior high;
  requires 126 valid closes)
- `lower(t)` = min{ P(t−252), …, P(t−1) } (252-trading-day prior low;
  requires 252 valid closes)
- `def_lower(t)` = min{ Q(t−252), …, Q(t−1) } (252-trading-day prior low
  of IEF; requires 252 valid closes)

**Step 2 — validity gate.** Day t is a valid signal day iff all of the
following are non-NaN: `upper(t)`, `lower(t)`, `def_lower(t)`, `P(t)`,
`Q(t)`. (Note: the cash leg BIL is NOT validity-gated — see §8 follow-up.)
Invalid days emit zero weights.

**Step 3 — hysteresis state machine.** State is per-pair, initialized to
**risk-on (`True`)** at the first valid signal day (no neutral/cash
initialization).

- If `P(t) > upper(t)` → risk-on.
- Else if `P(t) < lower(t)` → defensive.
- Else (price inside the channel, including exact equality with either
  boundary) → hold the previous day's state.

**Step 4 — defensive destination.** When defensive:

- If `def_lower(t)` and `Q(t)` are non-NaN and `Q(t) >= def_lower(t)`
  → 100% IEF.
- Else → 100% BIL (dynamic bond fallback to cash).

## 5. Portfolio construction (per signal day t)

Binary 100% positions — exactly one of the three tickers holds 100%:

- risk-on → `w_SPY(t) = 1.0`
- defensive with IEF at/above its 252d prior low → `w_IEF(t) = 1.0`
- defensive with IEF below its 252d prior low → `w_BIL(t) = 1.0`

Weight invariant: on every valid signal day the row sums to exactly 1.0
(verified to 1e-10; violation raises `ValueError`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| `P(t) == upper(t)` | NOT a breakout — hold previous state (strict `>`) |
| `P(t) == lower(t)` | NOT a breakdown — hold previous state (strict `<`) |
| `Q(t) == def_lower(t)` | Counts as defensive-OK — 100% IEF (`>=`) |
| Initial state | Risk-on (`True`) at first valid signal day |
| NaN channel/price | Day emits zero weights (except BIL-fallback path, §8) |

## 7. Gates/filters

None beyond the channel state machine itself (§4). There is no
absolute-momentum filter, no volatility filter, and no cash filter on the
risk leg — the only cash path is the IEF-below-its-252d-low fallback.

## 8. Warmup, validity, and start of track record

- **Warmup is panel-relative, not trim-relative:** the 252-day channels are
  computed on the full panel. The first valid signal day is the first
  trading day on which both SPY and IEF have 252 valid trailing closes —
  on the full panel this is ≈ 252 trading days after IEF's inception
  (2002-07-30), i.e. **2003-07-31** (matches the file's own validation
  window).
- Invalid (pre-warmup) days emit **zero weights**; `run()` trims the daily
  weights to the first active (non-zero) day. The track record therefore
  starts at the first valid signal, with positions effective and first
  returns on the **next trading day** (T+1, §9).
- **Panel contract (Oct 18, 2026): RECOMMENDED OVERRIDE — full untrimmed
  panel (warmup-correct opt-out).** This strategy computes 126/252-day
  rolling channels on the full history and trims its own track record
  (zero-weight days). The runner's `dropna(how="any")` pre-trim destroys up
  to 252 trading days of real SPY/IEF history the channels need: it delays
  the first signal from 2003-07-31 to 2008-05-16 (BIL's 2007-05-30
  inception + 252 trading days) and changes every signal whose channel
  window reaches into the trimmed region. The runner must hand this
  strategy the FULL panel; the strategy self-gates via `valid_signal`.
  **Code follow-up pending:** (a) the `prepare_panel` override returning the
  panel untrimmed is not yet implemented (runner change per
  `pretrim_analysis.md` §3 option 1 — branch + PR + Maulin's merge per
  §7.1; strategy code itself must NOT be modified by the spec author);
  (b) the BIL fallback is not gated on BIL price validity, so on a full
  panel a pre-2007-05-30 fallback signal would allocate 100% to a NaN BIL
  price — the fallback path needs a cash-validity gate before the
  full-panel contract is safe.
- Class warmup parameter: none declared beyond the channel `min_periods`.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. The state machine is evaluated every
  trading day; the portfolio holds the resulting 100% position until the
  state flips (hysteresis — no fixed rebalance calendar).
- **Signal → execution (Convention A):** `B[t]` = weights DECIDED at close
  t (unshifted). The runner's `B.shift(1)` applies the one-trading-day
  execution lag: the signal decided at t's close earns returns from t+1.
  No lookahead (the inner double-shift was removed 2026-10-15, #161).
- **Daily returns accounting:** portfolio gross return on day d =
  Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)), weights from the previous trading day.

## 10. Worked example

Suppose on trading day t: SPY closes at 452.10; its prior 126d high is
448.30 and prior 252d low is 381.20; IEF closes at 104.20 with a prior 252d
low of 101.90. Previous state: risk-on.

`P(t) = 452.10 > upper(t) = 448.30` → stays risk-on. Signal: 100% SPY,
effective next trading day.

A month later SPY closes at 379.80 < `lower(t) = 381.20` → defensive.
IEF at 104.20 ≥ `def_lower(t) = 101.90` → 100% IEF. If instead IEF had
closed at 100.50 < 101.90 → 100% BIL.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**
(runner-trimmed panel path — see §8; these numbers will change under the
recommended full-panel contract):

- `aca_stocks_sleeve`: **9.12% CAGR / 0.63 Sharpe / −28.11% MaxDD**
  (2008-05-16 → 2026-10-16).

**History:** the file docstring's own full-panel validation
(2003-07-31 → 2026-10-09: 9.22% / 0.66 / −28.11%) predates the runner
pre-trim and reflects the strategy's own warmup-correct behavior — that
is the target the recommended contract should reproduce, not the
trimmed-panel figures above.

## 12. Known deviations from the paper / write-up

1. **Sleeve decomposition:** the BestFolio card presents this as one third
   of the combined ACA strategy ("analytical sleeve view, not a standalone
   recommendation"); this implementation runs the SPY/IEF pair standalone
   at 100% — labeled as such, not a deviation from the card's rules.
2. **Execution timing:** signals apply from the next trading day
   (library-wide no-lookahead convention); the write-up is silent on
   intra-day timing.
3. **Initial state:** the card does not specify the pre-first-signal state;
   this implementation initializes to risk-on (`True`).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for SPY, IEF, BIL   # FULL panel — NOT pre-trimmed (§8)
for each trading day t in P.index (chronological):
    upper     = max(P_SPY[t-126 .. t-1])   # NaN unless 126 valid closes
    lower     = min(P_SPY[t-252 .. t-1])   # NaN unless 252 valid closes
    def_lower = min(P_IEF[t-252 .. t-1])   # NaN unless 252 valid closes
    if any of {upper, lower, def_lower, P_SPY(t), P_IEF(t)} is NaN:
        emit zero weights; continue
    if P_SPY(t) > upper:        state = RISK_ON
    elif P_SPY(t) < lower:      state = DEFENSIVE
    # else: hold previous state (initialized RISK_ON)
    if state == RISK_ON:                 w = {SPY: 1.0}
    elif P_IEF(t) >= def_lower:          w = {IEF: 1.0}
    else:                                w = {BIL: 1.0}   # needs BIL-validity gate (§8)
    assert sum(w) == 1.0 (tol 1e-10)
    emit w as target weights decided at close t
trim leading zero-weight days; each day's weights take effect next trading day
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
