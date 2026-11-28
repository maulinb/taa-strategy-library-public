# strategy_megacapriskon — Mega-Cap Risk-On: A Three-Vote Trend Filter on the Magnificent 7 (AlphaPilot, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_megacapriskon.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_megacapriskon.py` (also holds the
NOT-promoted `megacapriskon_sameday` sensitivity — see §2).

## 1. Source

- **Site / author:** AlphaPilot (dev.alphapilot.tech), user-contributed
  playbook "Mega-Cap Risk-On: A Three-Vote Trend Filter on the
  Magnificent 7", published 2026-11-18T11:34:13Z.
- **URL:** https://dev.alphapilot.tech/playbooks/mega-cap-risk-on-off-three-trend-votes-190-in-backtest-f15641
- **Replication status:** PRACTITIONER RULE REPLICATION (blog backtest,
  no paper). Rule fully specified, including the formula. Validation:
  PARTIAL — the full-window figures are close (see §9) but the
  Jan-2023 re-entry gap is open and the MaxDD gap is open; both are
  annotated as known discrepancies, not tuned away.
- **Captured source in the repo:**
  `docs/literature/web/alphapilot-megacapriskon/` (`source.md` claims
  ledger + `page-text.md` full page copy, captured 2026-11-24;
  practitioner web source, no PDF). NOTE: the page lives on the
  dev.alphapilot.tech staging subdomain — no canonical
  www.alphapilot.tech copy was found at build time.
- **Author's own caveats (they carry into this spec):** lag (moving
  averages react late; Jan–Mar 2025 lost 9.6%); missed upside (being
  out of the market cost ~65 points of total return vs buy-and-hold);
  turnover (resetting all seven positions daily produced 6,381 trades
  and a 7% fee drag — "the easiest problem to fix"); funding (the
  backtest recorded no funding payments on the perps; a live account
  could pay or receive funding).
- **Promotion:** 2026-11-24 at Maulin's direction ("Implement all and
  annotate where they don't match"). Promotion changes were plumbing
  (data via `ensure_cache`, per-mode tickers dicts, SELF_LOADING /
  DATA_SOURCES, datetime64[ns] normalization, AlgoResult + declared
  `res.fee`) PLUS one bug fix: the sandbox friction overcharged ~2.2x
  (see §6) — the root file's corrected figures supersede the sandbox's
  (see §9). No rule changes: votes, exposure states, universe,
  rebalance, and execution are identical.

## 2. Modes

| Mode | Execution | Meaning |
|---|---|---|
| `megacapriskon` | next-close (vote at close t, position effective close t+1) | The page's rule as published, under the repo's no-look-ahead standard. The only promoted mode. |

Registry: `MEGACAPRISKON_MODE_REGISTRY` in
`strategy_megacapriskon.py`, aliased as `MODE_REGISTRY`. Declared modes:
`MODES = {"MegaCapRiskOn": ["megacapriskon"]}`.

**Held in the sandbox, NOT promoted:** `megacapriskon_sameday` (same
rule, vote at close t applied to day t's own return — the page
formula's literal reading). It prints 67.81%/yr / Sharpe 3.08 /
MaxDD −7.64% (+1973.8% total, +30.9% in the 2022 bear year) — an
impossible number that proves the page does NOT use same-day execution.
It also cannot be expressed through the runner's Convention A
(decision-date B + runner shift(1)): any runner encoding of it would
silently become next-close. The variant stays in the sandbox as a
documented negative; do not promote it without a new execution
convention and Maulin's explicit direction.

### Per-mode parameters — `megacapriskon`

| Parameter | Value |
|---|---|
| vote_windows | (20, 50, 100) trading days, on the basket index L |
| exposure states | votes/3: 100% / 66.7% / 33.3% / 0% |
| per-name weight | exposure / 7 (equal weight) |
| universe | AAPL MSFT GOOGL AMZN NVDA META TSLA (fixed; order in code: AAPL, MSFT, GOOGL, AMZN, NVDA, META, TSLA) |
| cash | none (uninvested = 0 weight; cash earns 0%, D4 — page-faithful, not BIL) |
| friction | 0.03% of daily turnover (declared `res.fee`, per-asset Series; see §6) |
| execution | next_close (D1) |
| warmup | first vote on the first day the 100-day MA of L is defined (D-warmup); first trade 2021-05-26 |
| window | published window 2021-01-04 → 2026-11-17; the file runs from 2021-01-04 through the latest panel date |
| tickers | `{t: t for t in MAG7}` (role == ticker per name) |

## 3. Universe and ticker roles

Fixed 7-name universe (per-mode `tickers = {t: t}` in the registry;
per-algorithm ticker-role convention):

| Role | Members |
|---|---|
| universe (each name its own role) | AAPL, MSFT, GOOGL, AMZN, NVDA, META, TSLA |

The seven largest US growth stocks ("Magnificent 7"). The universe is
NOT point-in-time: it is the author's 2026 list applied back to 2021
(all seven have full price history from 2012-05-18, META IPO, onward —
no inception truncation inside the window). This survivorship/hindsight
bias is inherent to the source and is labeled, not fixed. The page
trades USDC-settled perpetual contracts on the seven stocks; the build
trades the underlying stocks on adjusted closes (D2). Perp funding is
recorded as zero on the page, so no funding term is modelled.

## 4. Data

- One panel: `data/taa_prices.csv` via `ensure_cache("taa_prices.csv")`
  (registered builder `data/pull_taa_prices.py`). Daily adjusted closes.
- `_load_panel()` selects the seven columns, replaces 0 with NaN,
  drops any row missing any name (`dropna(how="any")` — this also drops
  the all-NaN market-holiday rows), and normalizes the index to
  `datetime64[ns]`.
- The strategy is SELF_LOADING: `run()` ignores the runner's panel and
  loads its own. `DATA_SOURCES` declares the seven Yahoo tickers plus
  `taa_prices.csv`.

## 5. Signal pipeline (per trading day t, closes only)

1. **Basket index L.** Daily return of each name `r_{i,t}` (adjusted
   closes, `pct_change`). Mean daily return `m_t = (1/7) Σ_i r_{i,t}`.
   Basket index `L_t = Π_{s≤t} (1 + m_s)` (compounded mean daily
   return; the first day's mean return is filled 0.0 so L starts at 1).
   Formula as printed on the page:
   `L_t = Π (1 + (1/7) Σ r_{i,s})`, `w_i = (1/7)(1/3) Σ 1[L_t > mean_m]`.
2. **Votes.** For each window m ∈ {20, 50, 100}: trailing mean of L
   over m bars (`rolling(m, min_periods=m).mean()`); one vote iff
   `L_t > mean_m(t)`. Vote count 0..3.
3. **Warmup (D-warmup).** The first vote is the first day the 100-day
   MA is defined (100 bars of L history). Before that, exposure is 0.0
   (cash) — exactly as the page states ("held no positions for the
   first few months of 2021"). First trade 2021-05-26. NOTE: the
   page's "105 days" does not reconcile with a 100-trading-day MA
   warmup (first vote ~May 25, 2021) or with "trading began in April"
   (105 calendar days from Jan 1 → Apr 16, 2021). Do NOT "fix" the
   warmup to force the April start without evidence: report the
   first-trade date instead.
4. **Exposure.** `exposure_t = votes_t / 3` (1.0 / 0.667 / 0.333 / 0.0).
5. **Weights (decision-date, Convention A).** `B_dec[t, i] =
   exposure_t / 7` for each name. `B` holds weights DECIDED at close t;
   the runner and `AlgoResult` apply `B.shift(1)` for next-close
   execution. Returning pre-shifted weights would double-lag (#135).
6. **Returns.** `X = prices.pct_change().add(1.0).fillna(1.0)` (price
   relatives; first row 1.0).

Worked example: on a day with L above all three MAs (3 votes),
exposure is 100% and each name gets 14.3%; with 2 votes, 9.5% each and
33.3% cash; with 1 vote, 4.8% each and 66.7% cash; with 0 votes, 100%
cash. The page's own improvement ideas — (1) trade only when the vote
changes, (2) let each stock vote for itself — are NOT implemented; the
build stays page-faithful.

## 6. Accounting

- **Friction (D3).** 0.03% of daily turnover, where turnover is the sum
  of absolute weight changes across the seven names after drift. The
  root file declares it as `res.fee = pd.Series(0.0003, index=MAG7)`:
  `AlgoResult._recalculate` and the runner's `_apply_declared_fee`
  both net it via the shared `to_rebalance(B, X)` turnover, so
  standalone and runner agree. Total friction paid: 2.8% of starting
  capital (published window) vs the page's 7.0% — see §9, discrepancy
  (5): the page's cost model is underspecified from its text alone.
- **FRICTION-BUG NOTE (promotion finding).** The sandbox computed the
  same turnover with the drifted leg normalized to sum 1.0
  (`held.div(held.sum(axis=1))`) while the target weights sum to
  exposure < 1, so on every partial-exposure day it charged a phantom
  (1 − exposure) of turnover — 3.36pp of phantom friction in the
  published window (6.16% charged vs 2.80% true). The library's
  `to_rebalance` normalizes by total portfolio value INCLUDING the
  cash leg (`E = 1 + Σ w(X−1)`), and it agrees with an independent
  economically-true recomputation (93.24 vs 94.21 turnover units, <1%
  apart; corrected published-window figures +215.2% / 21.65% / 1.21 /
  −26.16%, within 0.02pp of the root file). The sandbox's quoted
  figures (+204.8% / 20.96% / 1.18 / −27.00%) are SUPERSEDED — do not
  quote them as the strategy's figures.
- **Cash (D4).** Cash earns 0% (page: "holds only cash", no yield
  stated). The repo's usual BIL-earning convention is NOT applied.
- **No leverage, long only.** Weights sum to exposure ≤ 1.0; the
  remainder is cash (0 weight, no cash ticker).

## 7. Panel contract / warmup

- The strategy self-loads the full panel from 2021-01-04 (START) and
  computes the basket index from day one, so the 100-day MA warmup is
  inside the file, not the runner's panel trim. `prepare_panel` is the
  SELF_LOADING default (panel returned untouched).
- The equity series starts 2021-01-04 with a flat head (0% exposure)
  until the first trade 2021-05-26. The runner trims that flat head
  for its own window via `trim_to_first_position`; the published-window
  figures in §9 keep the flat head, as the page's $10k-start total does.
- Daily bars only; no monthly resampling; no look-ahead (votes use
  closes through t only; positions effective t+1).

## 8. Runner encoding

- No synthetic encoding. The mode returns real per-name `B`/`X`
  (`AlgoResult(X=Xg, B=B_dec)`) plus the declared per-asset fee (see
  §6). The runner recomputes returns as `(B.shift(1) * (X−1)).sum`
  minus the declared fee — identical to the standalone equity (the
  CI test asserts the rebuild, see `tests/test_megacapriskon.py`).
- The runner trims the flat pre-trade head and reports canonical stats
  (CAGR geometric over calendar days, Sharpe = CAGR/vol) on the trimmed
  window through the latest close, so runner figures differ from the
  published-window figures in §9 by window and by stat convention, not
  by logic. Trial (2026-11-24, FILE_FILTER, exit 0): 1/1 modes, 0
  omitted; megacapriskon 23.23%/1.29/−26.18% (2021-05-26→2026-11-23);
  MaxDD identical to standalone; current composition 100% cash/none.
- Tax stats derive from the real weights B and are meaningful for this
  mode (unlike synthetic-encoded cost modes).

## 9. Validation

Published window Jan 2021 → Nov 17, 2026 (root file, repo panel,
stocks, adjusted closes, next-close, 0.03% turnover friction):

| | Total | CAGR | Sharpe | MaxDD | Avg exposure |
|---|---|---|---|---|---|
| Ours (root file) | +215.0% | 21.64%/yr | 1.21 | −26.18% | 63.5% |
| Published (page) | +191.65% | 19.99%/yr | 1.15 | −23.71% | 61% |
| Benchmark (eq-weight Mag7 B&H, same window) | +261.8% | 24.55%/yr | 0.90 | −49.38% | — |
| Published benchmark | +256.6% | ~24%/yr | — | — | — |

Yearly (ours vs page): 2022 −20.2% vs −19.7%; 2023 +70.6% vs +82%;
2024 +45.4%; 2025 +20.5%; 2026 +3.1% (to Nov 17). Months: best
+16.0% / worst −6.6% (page: best Jan 2023 +19.0%, only one month <
−5%). First trade 2021-05-26. The benchmark check (+261.8% vs +256.6%)
confirms the data series is right.

KNOWN DISCREPANCIES (Oct 29 paper-results rule — annotated, not hidden;
same list as the docstring SOURCE section):
1. **MaxDD −26.18% vs −23.71% (−2.47pp deeper).** Our drawdown runs
   2021-11-22..2023-05-16, spanning the 2022 bear AND the slow
   one-vote-at-a-time re-entry; the page's −23.71% is the 2022-bear
   trough alone.
2. **Jan 2023 ours +11.5% vs page +19.0%.** Our exposure rebuilt 0 →
   100% through January as votes came back one at a time; the page's
   +19.0% implies near-full investment most of the month. An
   MA-through-yesterday sensitivity does NOT close the gap (Jan 2023
   +10.6%, total +201.3%), so the re-entry speed reflects an engine
   detail unrecoverable from the page (vote-state history at Dec 2022).
   The gap is concentrated in that one month.
3. **2023 ours +70.6% vs page +82% (−11.4pp).** Same cause as (2).
4. **2022 ours −20.2% vs page −19.7% (−0.5pp).** Vote-lag through the
   early legs of the bear.
5. **Total +215.0% vs +191.65% (+23.4pp); CAGR +1.65pp — ours runs
   HIGHER than published** despite (2)–(4). Causes: stocks-vs-perps
   basis (D2), warmup dating (D-warmup), and the friction level (ours
   2.8% vs page 7.0% — the page's cost model cannot be reconciled to
   7.0% of capital from its text alone: 6,381 trades at 0.03% needs
   trade sizes the page never states).
6. **Sandbox friction bug (promotion finding).** Sandbox figures
   (+204.8% / 20.96% / 1.18 / −27.00%) SUPERSEDED — see §6. No tuning
   was done: the correction moves the total further from published.
7. **Trails its own benchmark** (+215.0% vs +261.8%, −47pp total).
   Design, not a replication failure: ~36% of the account sat in cash
   at 0% yield through a bull market. The page says the same (+191.7%
   vs +256.6%). No drawdown control beyond the vote filter.
8. **Runner-window note.** The runner trims the flat pre-trade head
   (first position 2021-05-26) and reports canonical stats on the
   trimmed window through the latest close — runner figures differ from
   the published-window figures above by window and stat convention.

## 10. Drawdown anatomy (observed, published-window run, 2026-11-24)

- **2021-11-22..2023-05-16, −26.18% (MaxDD).** 2022 tech bear + slow
  one-vote-at-a-time re-entry; equity stayed below its Nov 2021 peak
  until May 2023 (~18 months peak-to-recovery). Lesson: the filter caps
  the loss, it does not avoid it — and slow re-entry extends the
  drawdown.
- **2024-12-27..2025-06-26, −14.6%.** Jan–Mar 2025 chop (−9.6% over
  the quarter) — whipsaw around the vote thresholds. Recovery by
  Jun 26, 2025. Lesson: vote filters pay a whipsaw tax in range-bound
  markets.
- **2024-07-11..2024-11-29, −13.2%.** Summer-2024 pullback with
  repeated vote flips. Recovery by Nov 29, 2024.

## 11. Maintenance

- Any change to votes (20/50/100), basket-index construction,
  execution (D1), warmup (D-warmup), friction (D3), or cash (D4) must
  be re-validated against the published +191.65% / 19.99% / 1.15 /
  −23.71% and the yearly figures (2023 +82%, 2022 −19.7%), and the
  SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections of
  `strategy_megacapriskon.py`, this spec, and the paper-map row must be
  updated together. Do not "fix" the warmup to force the April start
  without evidence. If the canonical www.alphapilot.tech page appears,
  re-verify the rule against it and update SOURCE.
