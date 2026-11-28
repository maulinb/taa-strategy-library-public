# Implementation Spec — Multi-MA Voting with Graduated Allocation (original research)

**File:** `strategy_mavote.py` (class `MAVote`)
**Source:** ORIGINAL RESEARCH — Maulin's idea, 2026-10-12. No paper
publishes this exact rule. Building blocks are textbook: moving averages
as trend filters (Murphy 1999; Faber 2007's 10-month MA), and
graduated/partial de-risking instead of binary switches (cf.
`strategy_200dmadefense.py`'s `dma200_graduated` mode).
**Replication status:** original research — not a replication; there is
no source claim to validate against. Results are reported as-is.
**Spec scope:** the `MAVote` class and its 3 registry modes
(`MAVOTE_MODE_REGISTRY`, aliased as module-level `MODE_REGISTRY`).

## 1. Modes

| Mode | Votes (`n_votes`) | Rule |
|---|---|---|
| `ma_vote_5` | 5, graduated | Equity weight = votes/5, remainder in BIL |
| `ma_vote_3` | 3, graduated | Equity weight = votes/3, remainder in BIL |
| `ma_vote_binary` | 5, binary | ≥3 votes → 100% SPY, <3 votes → 100% BIL (control: isolates the value of graduation) |

The three modes form a controlled comparison: 5-vote graduated vs 3-vote
graduated vs 5-vote binary (isolates the graduation effect and the
MA-count effect separately).

## 2. Universe (exact tickers and roles)

Per-mode `tickers` dict (identical for all 3 modes):

| Role | Ticker |
|---|---|
| `equity` | SPY |
| `cash` | BIL |

Declared in `DATA_SOURCES["yahoo"]`: BIL, SPY. (`DATA_SOURCES["csv"]`
additionally lists `mavote_validation_20261012.csv` and `taa_prices.csv`
— the latter is the strategy's standalone fallback price source.)

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for SPY and BIL. In the runner path the panel
  arrives via `run(S)` → `run_daily_direct(S)`; standalone
  (`prices_daily=None`) the strategy loads `data/taa_prices.csv` itself
  (`_load_prices`, requires SPY and BIL columns or `ValueError`).
- **Calendar-day hygiene:** `_compute_weights` works on
  `px[cols].dropna()` — the price cache carries calendar-day rows (NaN
  on weekends/holidays); they are dropped so the rolling MAs see
  consecutive **trading** days. Panels shorter than 201 rows return
  empty (no signal).
- **Signal timing:** daily. All MA inputs are causal (rolling means use
  only data through day t). Signal computed on day t's close, applied
  next trading day (one shift, no lookahead — §8).

## 4. Signal computation (per trading day t)

`MA_WINDOWS_5 = (20, 50, 100, 200)`; `BINARY_THRESHOLD = 3`.

**5-vote signal** (`ma_vote_5`, `ma_vote_binary`): one bullish vote each
for `SPY > MA20`, `MA20 > MA50`, `MA50 > MA100`, `MA100 > MA200`,
`SPY > MA200`. **Strict `>` — ties count bearish.** Valid only where
the 200-day MA exists (`valid = ma200.notna()`); votes are NaN before
that.

**3-vote signal** (`ma_vote_3`): votes for `SPY > MA50`, `MA50 > MA200`,
`SPY > MA200`; valid where `ma200.notna() & ma50.notna()` (the MA50
condition is redundant given MA200 — both need ≥200 observations;
harmless).

**Weight mapping:** graduated → `w_equity = votes / N`; binary →
`w_equity = 1.0` iff `votes >= 3` else `0.0`. `w_cash = 1 − w_equity`.

## 5. Portfolio construction

- `B[SPY] = w`, `B[BIL] = 1 − w` on every valid day; weights sum to 1.0
  (asserted to 1e-10, else `RuntimeError`).
- **Trim pre-history:** rows before the first valid signal are dropped
  (`B = B.loc[start:]` where `start` = first non-NaN equity weight) — no
  zero-filling through the 200-day warmup.
- Long-only; fully invested across the two legs (no leverage).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| MA comparison ties | Strict `>` — a tie (price == MA, or MA == MA) counts BEARISH (no vote) |
| Binary threshold | `votes >= 3` → 100% equity (3 of 5 is bullish) |
| Pre-200-day history | Votes NaN → no weights emitted (trimmed, not zero-filled) |
| Panel < 201 rows | Empty signal → `RuntimeError` ("no valid weights") |

## 7. Warmup, validity, start of track record, and panel contract

- `min_history_months = 12` (class-level); the binding warmup is the
  **200-trading-day MA** — first valid signal ≈ 200 trading days after
  the first all-valid date.
- In the reference data: track record starts **2008-03-14** (BIL
  inception 2007-05-30 + 200 trading days).
- **Panel contract:** the strategy does **not** override
  `Algo.prepare_panel` → the **default** applies: runner trims to the
  common valid period (`dropna(how="any")` over SPY, BIL). `run(S)`
  does not call `strip_until_all_tickers_valid`, but `_compute_weights`
  opens with `px[[SPY, BIL]].dropna()` — the effective start is the
  first date both legs have data regardless of panel padding.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. The vote count — and therefore the
  equity weight — is recomputed every trading day.
- **Signal → execution (Convention A):** `B[t]` = position decided at
  day-t close; the runner applies the single execution shift
  `B.shift(1)`. The Oct-2026 fix removed the strategy's old internal
  `w.shift(1)`, which had delayed every daily signal by an extra day.

## 9. Costs

- No transaction-cost term in the code. Reported figures are **gross of
  costs** (daily-rebalanced graduated weights; turnover from vote
  flicker is unmodeled).

## 10. Reference results (for validation, not for fitting)

From the file docstring / `data/mavote_validation_20261012.csv`
(window 2008-03-14 → 2026-10-12):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `ma_vote_3` | 8.82% | 0.82 | −18.87% |
| `ma_vote_binary` | 9.23% | 0.77 | −20.66% (worst episode: peak 2022-01-03 → trough 2023-03-17, recovered 2024-01-29) |
| `ma_vote_5` | (see CSV) | — | −20.00% (worst episode: peak 2020-02-19 → trough 2020-03-23, recovered 2020-11-16) |

Observed claims: `ma_vote_3` beats the classic monthly 200DMA→BIL
(7.06%/0.77/−19.22%) on all three metrics; binary has the highest CAGR
but the lowest Sharpe — graduation trades a little return for a
smoother ride; graduation re-risks faster after V-shaped recoveries.

**STALE — re-run before quoting.** The validation CSV is dated
2026-10-12 and the file documents the Oct-2026 internal-shift removal
(§8); the figures predate the Oct-13 library-wide T+1 execution
standardization and cannot be confirmed on the present code path. Do
not quote 8.82%/0.82/−18.87% as current until regenerated.

## 11. Known deviations from the source

- N/A — original rules; no source to deviate from. Design notes
  recorded in the file: vote-count graduation is a linear confidence
  scale (not distance bands as in `dma200_graduated`); MA-stack votes
  (20>50>100>200 alignment) measure trend *structure* in addition to
  price-vs-MA votes; strict `>` (ties bearish) is an implementation
  choice.

## 12. Pseudocode

```
INPUT: daily closes for SPY, BIL (runner panel, default-trimmed; or taa_prices.csv standalone)
px = panel[[SPY, BIL]].dropna()          # trading days only; first all-valid date
if len(px) < 201: fail
ma20, ma50, ma100, ma200 = rolling means of SPY close
for each trading day t:
    if n_votes == 5:
        votes(t) = (SPY>MA20) + (MA20>MA50) + (MA50>MA100) + (MA100>MA200) + (SPY>MA200)   # strict >
        valid(t) = MA200(t) is not NaN
        w(t) = votes/5                       if graduated
        w(t) = 1.0 if votes >= 3 else 0.0     if binary
    else:  # n_votes == 3
        votes(t) = (SPY>MA50) + (MA50>MA200) + (SPY>MA200)
        valid(t) = MA200(t) and MA50(t) not NaN
        w(t) = votes/3
    B[t, SPY] = w(t); B[t, BIL] = 1 - w(t)    # NaN where not valid
B = B trimmed to first valid t; assert row sums == 1.0 (tol 1e-10)
# runner applies B.shift(1): day-t signal effective from next trading day
portfolio daily return: r(d) = w(d-1)*(SPY(d)/SPY(d-1)-1) + (1-w(d-1))*(BIL(d)/BIL(d-1)-1)
```

**Maintenance note for AI agents:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching docstring sections in
`strategy_mavote.py`; stale docs are worse than no docs — mark "needs
review" over wrong.
