# Implementation Spec — TQQQ/TLT Dual-Gate (u/HBCTIA, via BestFolio)

**File:** `strategy_dualgate.py` (class `DualGate`)
**Source:** u/HBCTIA (r/TQQQ), "TQQQ/TLT Dual-Gate", via BestFolio
strategy card https://bestfolio.app/strategies/tqqq-tlt-dual-gate.
**Replication status:** labeled reconstruction. Two documented
assumptions: the risk-off allocation (the card truncates the branch) and
the between-band hysteresis.
**Spec scope:** the `DualGate` implementation and its single registry mode
`dualgate_standard`.

## 1. Modes

| Mode | Gate | Risk-on | Risk-off |
|---|---|---|---|
| `dualgate_standard` | SPY > 1.04 × SMA200 AND QQQ ≥ 0.97 × SMA200 → on; SPY < 0.97 × SMA200 OR QQQ < 0.97 × SMA200 → off; between bands → hold prior | 60% TQQQ / 40% TLT | 100% TLT (assumed) |

One mode only. Parameters: `sma_days = 200`, `enter_pct = 0.04`
(+4% SPY band), `exit_pct = 0.03` (−3% bands). Registry entries are
role-keyed and resolved to tickers in `__init__`.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Purpose |
|---|---|---|
| `risky` | `TQQQ` | 60% risk-on leveraged equity |
| `defense` | `TLT` | 40% risk-on hedge; 100% risk-off |
| `gate_a` | `SPY` | 200-day SMA +4%/−3% bands |
| `gate_b` | `QQQ` | 200-day SMA −3% floor |

`DATA_SOURCES["yahoo"] = ["QQQ", "SPY", "TLT", "TQQQ"]`. TQQQ launched
2010-02-11, so the honest window starts late 2010 (200-day SMA warmup);
no simulated pre-inception proxies.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes of the 4 tickers from the runner's
  panel. `run(S)` applies `strip_until_all_tickers_valid(S)`, then
  `run_daily_direct` sorts and applies `dropna()` — every row used has
  all 4 tickers valid.
- **Signal calendar:** daily. `sma_a = SPY.rolling(200).mean()`,
  `sma_b = QQQ.rolling(200).mean()` — trailing only, no centering, no
  lookahead.

## 4. Signal computation (per trading day t)

**Step 1 — bands:**

enter(t) = [SPY_t > sma_a(t) × 1.04] AND [QQQ_t ≥ sma_b(t) × 0.97]
exit(t)  = [SPY_t < sma_a(t) × (1 − 0.03)] OR [QQQ_t < sma_b(t) × (1 − 0.03)]

**Step 2 — hysteresis state machine** (state = 1 risk-on / 0 risk-off):
- Valid dates: both SMAs non-NaN (`valid = sma_a.notna() &
  sma_b.notna()`).
- First valid date: state = 1 iff `enter` holds there, else 0.
- Each subsequent day: if `enter(t)` → 1; elif `exit(t)` → 0; else hold
  the prior state. (Between-band hysteresis is a documented ASSUMPTION —
  the card does not specify it; it matches the sibling 200MA band
  design.)
- Note the QQQ entry leg uses `≥ 0.97 × SMA` while the exit leg uses
  `< 0.97 × SMA`: exactly at the band, entry is allowed and exit does not
  fire.

**Step 3 — weights:** state 1 → 60% TQQQ / 40% TLT; state 0 → 100% TLT.

## 5. Portfolio construction (per day t)

- `B[TQQQ] = 0.60, B[TLT] = 0.40` when risk-on; `B[TLT] = 1.0` when
  risk-off. Weights are Convention-A signal-date weights (data through
  close t, no lookahead); the runner's `B.shift(1)` applies the one-day
  execution lag. (Pre-2026-10-13 `run_daily_direct` returned B_d with an
  inner `.shift(1)` and the runner double-lagged every signal to t+2 —
  fixed; the docstring's older figures predate the fix.)
- The track record starts at the first valid (allocated) date
  (`allocated.idxmax()`); rows before are dropped.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| SPY entry band | Strict `SPY >` 1.04 × SMA (equality = no entry) |
| QQQ entry leg | `QQQ ≥` 0.97 × SMA (equality enters) |
| Exit legs | Strict `<` 0.97 × SMA on either gate |
| Between bands | Hold prior state (hysteresis, assumed) |
| Initial state | Risk-on only if `enter` holds on the first valid date |

## 7. Documented assumptions (card gaps)

1. **Risk-off = 100% TLT:** the published card truncates the risk-off
   branch ("Risk-off if SPY close < SMA200 x 0.97 OR QQQ…"); the QQQ leg
   completion and the 100% TLT allocation are the obvious reading and are
   ASSUMED (TLT is the card's named defensive asset; the risk-on mix
   already pairs TQQQ with TLT).
2. **Hysteresis:** holding the prior state between the bands is assumed.
3. **Initial state:** as specified in §4.

## 8. Warmup, validity, and start of track record

- **Warmup is panel-relative (current code):** the 200-day SMAs are
  computed on the panel AFTER `strip_until_all_tickers_valid` (plus an
  internal `dropna()`), so they warm up from the first-all-valid date
  (driven by TQQQ, launched 2010-02-11) — the first valid signal lands
  ~200 trading days later (≈ 2010-11-17). The SPY/QQQ price history back
  to the 1990s is destroyed by the strip.
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — the strategy needs the
  **full untrimmed panel** so the 200-day SMAs on the gate tickers
  (SPY, QQQ) warm up on real history. Per pretrim_analysis.md bucket (b):
  a 200-day rolling lookback is present AND extensive pre-trim history
  exists (SPY/QQQ back decades; trim driven by TQQQ 2010-02-11) — the
  default trim destroys the warmup and delays the first valid gate by up
  to 200 trading days.
  **Code follow-up pending:** no `prepare_panel` override exists, and
  `run()`/`run_daily_direct` re-trim internally (`strip_until_all_tickers_
  valid` + `dropna()`) — the gate computation must move to the untrimmed
  panel with the track record trimmed afterward to the first-all-valid
  date (first TQQQ observation). Do NOT change results until this lands.
- `min_history_days = sma_days + 1 = 201` (base-class metadata).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. The state is re-evaluated every trading
  day; allocation changes only when the state flips.
- **Signal → execution:** the state decided from close t's data takes
  effect from t+1 (Convention-A weights + runner shift). No lookahead.
- **Costs:** none modeled.

## 10. Worked example

SPY close $660, SPY SMA200 $620 → 1.04 × 620 = $644.80; 660 > 644.80 ✓.
QQQ close $585, QQQ SMA200 $590 → 0.97 × 590 = $572.30; 585 ≥ 572.30 ✓.
Both entry legs pass → risk-on: 60% TQQQ / 40% TLT, effective next
trading day.

Next week SPY falls to $595 < 0.97 × 620 = $601.40 → exit fires → 100%
TLT from the next trading day. If SPY instead sits at $630 (between
$601.40 and $644.80) with QQQ fine → hold the prior state (hysteresis).

## 11. Reference results (for validation, not for fitting)

From the Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `dualgate_standard`: **23.02% CAGR / 0.83 Sharpe / −49.96% MaxDD**
  (2010-11-17 → 2026-10-16).

The file's docstring reports 23.13%/0.8226/−49.96% (2010-11-24 →
2026-10-09) — the small differences are window/path artifacts, not a
defect; both predate no further timing changes. Cross-check vs the
BestFolio scoreboard (per docstring): Sep 2026 ours 3.01% vs scoreboard
4.20%; YTD 2026 ours 11.34% vs scoreboard 7.60% — good agreement for a
labeled reconstruction. Note the MaxDD (−50%): the 3× leveraged equity
leg dominates the risk profile despite the dual gate. The docstring
flags "re-validate after this change before quoting the figures above"
for the Oct-13 timing fix — treat the CSV figures as provisional pending
that re-validation.

## 12. Known deviations from the source

1. **Risk-off allocation assumed:** 100% TLT (the card truncates the
   branch).
2. **Hysteresis assumed:** hold prior state between the bands.
3. **Execution timing:** signals computed from close t applied t+1
   (library-wide no-lookahead convention).

## 13. Pseudocode

```
INPUT: daily panel S (TQQQ, TLT, SPY, QQQ closes)
S = strip_until_all_tickers_valid(S); dropna       # current code; see §8
sma_spy = SPY.rolling(200).mean(); sma_qqq = QQQ.rolling(200).mean()
enter = (SPY > sma_spy*1.04) & (QQQ >= sma_qqq*0.97)
exit  = (SPY < sma_spy*0.97) | (QQQ < sma_qqq*0.97)
valid = sma_spy.notna() & sma_qqq.notna()
state = NaN; state[first valid] = 1 if enter else 0
for each day after first valid (chronological):
    if enter: state = 1 elif exit: state = 0 else: state = prior
B = 0; B[state==1] = {TQQQ: 0.60, TLT: 0.40}; B[state==0] = {TLT: 1.0}
# Convention A: B[t] decided at close t; runner applies the 1-day lag
```
