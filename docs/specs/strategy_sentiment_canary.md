# Implementation Spec — Sentiment Canary (behavioral vote layer)

**File:** `strategy_sentiment_canary.py` (class `SentimentCanary`)
**Source:** AAII Sentiment Survey; CBOE put/call ratio; Baker-Bloom-Davis EPU
(policyuncertainty.com). "Original (Oct 2026)" construction on those sources.
**Replication status:** community spec (no published strategy figures).
**Spec scope:** both registry modes (`sentiment_vote`, `sentinel_sentiment`).

## 1. Modes

| Mode | Rule | Parameters |
|---|---|---|
| `sentiment_vote` | Standalone 3-canary vote: AAII bull-bear spread (contrarian) + CBOE put/call (contrarian) + EPU spike (confirmer) | funds=[SPY, BIL]; thresholds in §4 |
| `sentinel_sentiment` | 7-vote combo: the 4 multi-canary macro/market votes (TIP + stress + VIX + HY, mirroring strategy_multicanary.py) + the 3 sentiment votes | funds=[SPY, BIL, TIP]; thresholds in §4 |

Registry `tickers`: `sentiment_vote` → {equity: SPY, cash: BIL};
`sentinel_sentiment` → {equity: SPY, cash: BIL, canary: TIP}. (In
`sentinel_sentiment`, TIP is a signal input only — monthly weight rows only
ever assign SPY/BIL; the TIP column stays 0.0.)

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| `equity` | `SPY` | risk-on destination |
| `cash` | `BIL` | risk-off destination; also the default when all canaries abstain |
| `canary` | `TIP` | signal-only input for the 4 macro votes (`sentinel_sentiment`) |

DATA_SOURCES declares yahoo: ["BIL", "SPY", "TIP", "^VIX"], fred:
["BAMLH0A0HYM2"], csv: ["aaii_sentiment.csv", "epu.csv", "pcr.csv"].

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner's panel (`self.funds`).
- **AAII** (`data/aaii_sentiment.csv`, weekly, via Wayback snapshots — AAII
  blocks bots): columns bullish/bearish → `spread = bullish − bearish`.
  Loads only if ≥12 rows, else abstains. Warns loudly if the last observation
  is >60 days stale but still uses it. **4-week average spread**, and at a
  month-end the code takes the last observation **strictly before month-end**
  (`spread_4w.loc[:month_end − 1 day]`) — no lookahead.
- **PCR** (`data/pcr.csv`, CBOE — direct fetch blocked, manual update; header
  documents the format): if the file is missing, has <30 rows, or is
  unpopulated, the canary **abstains (vote 0) — never faked**. 5-day average
  of the daily series, sampled at month-ends.
- **EPU** (`data/epu.csv`, policyuncertainty.com, monthly): if missing or
  <30 rows, abstains. **One-month publication lag**: the vote at month-end M
  uses the EPU value for month M−1.
- **Multi-canary inputs (`sentinel_sentiment` only):**
  - TIP: 13612U momentum on monthly closes:
    `(pct_change(1)+pct_change(3)+pct_change(6)+pct_change(12))/4` > 0 → +1 else −1.
  - Stress: `strategy_stress_ensemble.StressEnsemble().stress_score` on SPY
    daily, month-end sampled; < 40.0 → +1 else −1. (A failed stress-score
    load raises and aborts the run — Nov 2026 attempt-34 fix; it no longer
    leaves the vote at 0.)
  - VIX: `^VIX` downloaded at runtime via yfinance; < trailing 252-day
    median → +1 else −1 (causal, history strictly through the month-end).
    A failed/empty download raises and aborts the run (Nov 2026
    attempt-34 fix).
  - HY: `BAMLH0A0HYM2` via `load_fred_with_fallback`; < trailing 504-day
    median (min_periods=252) → +1 else −1.

## 4. Signal computation (per month-end T)

Each canary outputs +1 (risk-on), −1 (risk-off), or 0 (abstain/neutral):

| Canary | +1 (risk-on) | −1 (risk-off) | 0 |
|---|---|---|---|
| AAII | 4w avg spread < −20% (extreme pessimism) | 4w avg spread > +20% (excessive optimism) | |spread| ≤ 20%, or no data |
| PCR | 5d avg PCR > 1.0 (fear = buy) | 5d avg PCR < 0.4 (greed = sell) | in between, or no data |
| EPU | never (confirmer only) | EPU > trailing 24m 80th pct (1-month lag) | below threshold, or no data |
| TIP | 13612U mom > 0 | ≤ 0 | (missing → −1 path: see note) |
| Stress | score < 40 | ≥ 40 | load failure → run aborts (Nov 2026) |
| VIX | < 252d median | ≥ median | load failure → run aborts (Nov 2026) |
| HY | < 504d median | ≥ median | load failure |

**`sentiment_vote` (3 votes)** — follow the CODE (see §11 for the
docstring conflict):
- s = sum of the 3 votes.
- s ≥ +1 → 100% SPY.
- s ≤ **−2** → 100% BIL (the code requires −2, not −1, so that EPU alone
  (−1) can never trigger defensive — per spec A3).
- Else (s = −1 or 0) → 50% SPY / 50% BIL.
- If ALL votes are 0 (total abstention) → **100% BIL** (code default), not 50/50.

**`sentinel_sentiment` (7 votes)** — count-based, thresholds SCALED to the
number of non-abstaining votes (follow the code; docstring says "≥4 of 7 /
≤2 of 7", which only holds when all 7 are active):
- active = votes ≠ 0; scale = len(active)/7.
- n_on = #(votes == +1), n_off = #(votes == −1).
- n_on ≥ max(2, round(4 × scale)) → 100% SPY.
- elif n_off ≥ max(1, round(2 × scale)) → 100% BIL.
- else → 50% SPY / 50% BIL.
- If all 7 abstain → 100% BIL.
- Example: 5 active votes (AAII+PCR abstaining) → SPY needs ≥3 of 5,
  BIL needs ≥1 of 5.

Note: in `_multicanary_votes`, a missing TIP value votes −1 (the code maps
`v > 0 → +1 else −1` whenever the column exists — missing data is NOT an
abstain for TIP/HY; a failed stress-score or ^VIX load now raises and aborts
the run, Nov 2026 attempt-34 fix, instead of leaving the vote at 0).

## 5. Portfolio construction

`run_daily_direct(prices_daily)`:
- Monthly weights B (signal-date weights, Convention A).
- `start` = `compute_valid_start_date`: `px.index[25 × 21]` on the
  dropna funds panel (525 trading days).
- `B_d` = monthly weights ffilled onto daily dates ≥ start, columns =
  investable. Rows summing to < 1e-12 are set to 100% BIL (safety net;
  the monthly builder already defaults all-abstain months to BIL).
- Returns `AlgoResult(X_d, B_d)`. **No turnover cost charged in-code.**
- `run(S)` applies `strip_until_all_tickers_valid` first.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule (code) |
|---|---|
| AAII spread | Strict `> +20` → −1, strict `< −20` → +1; exactly ±20 → 0 |
| PCR | Strict `> 1.0` → +1, strict `< 0.4` → −1 |
| EPU | Strict `>` trailing 24m 80th pct → −1; never +1 |
| sentiment_vote sum | `≥ +1` → SPY; `≤ −2` → BIL; else 50/50 |
| sentinel scaling | `max(2, round(4·scale))` / `max(1, round(2·scale))`; ties impossible (counts are integers) |
| TIP/stress/VIX/HY | Strict inequalities throughout |

## 7. Warmup, validity, and start of track record

- Constructor: `min_history_months=25`.
- Effective start: 525 trading days (`25 × 21`) on the dropna funds panel.
  Docstring validation window starts 2009-06 (AAII history availability
  pushes the effective start past the pure price warmup).
- AAII votes begin only once ≥12 weekly rows and a 4-week average exist;
  PCR once ≥30 daily rows exist; EPU once ≥30 monthly rows and a 24-month
  percentile window exist — each canary abstains independently before that.

## 8. Rebalance schedule and execution timing

- **Monthly rebalance** at month-end closes; weights held constant between
  signals. (A4: month-end signals, next-month application, no lookahead.)
- Convention A decision-date weights; the runner applies `B.shift(1)`.

## 9. Panel contract

- The strategy does NOT override `Algo.prepare_panel`; the price panel
  (SPY/BIL/TIP) comes from the runner (DATA_SOURCES yahoo), subject to the
  runner's default trim; `run(S)` also self-strips.
- Sentiment inputs are loaded from `data/*.csv` files and (VIX) via
  yfinance at runtime — outside the panel contract. Stale AAII data
  (>60 days) produces a loud console warning but is still used.

## 10. Reference results (for validation, not for fitting)

Docstring: **5.06% CAGR / 1.10 Sharpe / −9.49% MaxDD (2009-06 → 2026-10)**,
"best defensive sleeve in library; run standalone until more history".
The docstring does NOT attribute these figures to a specific mode —
"standalone" implies `sentiment_vote`, but this is an inference (flagged
in §11). `sentinel_sentiment`: not recorded in docstring — re-run before
quoting.

## 11. Known deviations and ambiguity flags

1. **BIL trigger, code vs docstring:** the registry citation and header
   comment say `sum <= −1 → BIL`; the CODE requires `sum <= −2`
   (EPU-as-confirmer rule A3: EPU alone at −1 must not trigger defensive).
   **Follow the code** (−2).
2. **Scaled thresholds, code vs docstring:** the `sentinel_sentiment`
   citation says "≥4/7 → SPY, ≤2/7 → BIL"; the CODE scales thresholds by
   the active-vote fraction with floors (max(2,…)/max(1,…)). **Follow the
   code** — with abstentions the effective thresholds differ from 4/2
   (e.g. 5 active votes → ≥3 for SPY, ≥1 for BIL).
3. **All-abstain default:** all canaries abstaining → 100% BIL in code,
   unstated in the docstring. **Follow the code.**
4. **Numbers not mode-attributed:** the 5.06%/1.10/−9.49% figures are not
   tied to a mode in the docstring; "standalone" suggests `sentiment_vote`.
5. **PCR monthly mapping (latent):** the PCR block looks up
   `pcr_m.get(date)` against a PeriodIndex with what is typically a
   DatetimeIndex month-end — if `data/pcr.csv` is ever populated, verify
   this mapping actually matches rows; today PCR abstains because the CSV
   is unpopulated, so the path is untested in production.
6. **Stress threshold 40 vs the ensemble's usual 60:** this file's macro
   vote uses `< 40.0` (code). Follow the code.
7. Correlation with the macro canaries measured at −0.058 (additive) per
   the docstring.

## 12. Pseudocode

```
INPUT: daily closes (SPY, BIL[, TIP]); data/aaii_sentiment.csv, data/pcr.csv, data/epu.csv
# per month-end T (all causal):
aaii(T) = -1 if 4w-avg spread(T-1d) > +20; +1 if < -20; else 0     (abstain if no data)
pcr(T)  = +1 if 5d-avg PCR > 1.0; -1 if < 0.4; else 0              (abstain if no data)
epu(T)  = -1 if EPU(M-1) > 24m 80th pct; else 0                   (never +1; 1m pub lag)
# sentiment_vote:
s = aaii + pcr + epu
B(T) = 100% SPY if s >= +1; 100% BIL if s <= -2; else 50/50
(all-zero votes -> 100% BIL)
# sentinel_sentiment adds 4 macro votes (TIP 13612U>0; stress<40; VIX<252d med; HY<504d med):
active = nonzero votes; scale = |active|/7
n_on >= max(2, round(4*scale)) -> SPY; n_off >= max(1, round(2*scale)) -> BIL; else 50/50
(all abstain -> BIL)
```
