# Correlation-Select Round 2 (corrselect2) — builder-grade spec

Status: sandbox only, original research (Maulin's ideas 3–5, Oct 24, 2026).
NOT a paper replication. No result here is attributable to any paper.
Companion to `docs/specs/corrselect.md` (ideas 1–2, same engine).

## Baseline being attacked

`strategy_hqm.py` at root (promoted Oct 24, 2026), mode `hqm_base`:
PIT S&P 500, 2000+ window, 11.01% CAGR / 0.51 Sharpe / −58.83% MaxDD,
0.1% one-way slippage. Weakness: the top 8 by momentum score
concentrate in one factor cohort and fall together.

## Signal (identical to hqm_base for all modes)

- Universe: PIT S&P 500 membership at the signal date, from
  `data/membership/sp500.csv`, intersected with columns of
  `data/taa_prices.csv` (builder `data/pull_taa_prices.py`).
- Signal dates: calendar month-end dates that are themselves trading
  days in the panel (a month whose month-end falls on a weekend/holiday
  gets no signal). This is hqm's actual rule, documented at promotion.
- Score: for each candidate, percentile rank (0–100) within candidates
  on 21/63/126/252 trading-day returns. Price at a lag point = last
  valid close at or before the lag point, looking back at most 5
  trading days (PIT-clean: all data ≤ the lag date). Gate: drop any
  stock below the 25th percentile on ANY horizon. Score = mean
  percentile across the four horizons, descending.
- Execution: daily post-decision weight engine copied from hqm via
  corrselect. Weights set at the signal date earn returns from the
  next trading day. Slippage 0.1% one-way on traded notional at each
  signal. No regime overlay (hqm_regime is not part of this experiment).
- Each pick occupies one of 8 equal slots at 1/8 weight. Modes that
  pick fewer than 8 names hold the unfilled slots in cash — picks are
  NOT grossed up to 1/n.

## Correlation input (corrk modes and the holding-corr diagnostic)

- Trailing 252 trading days of daily returns ending AT the signal
  date: window `[loc−251, loc]` in panel coordinates. Pearson
  correlation. Columns with < 126 valid daily returns in the window
  are dropped from the correlation step. Missing pairwise values are
  filled with 0.0 (stated convention, not a data fill).
- No look-ahead: correlations, ranks, membership, rank histories,
  prior holdings, and SPY returns all use data with timestamps ≤ the
  signal date only. No full-sample or same-month correlation is used
  anywhere. One labeled exception: the sector labels in
  `rankwin_z_sect` (see below) — a label caveat, not a price
  look-ahead.

## Idea 3 — Rank persistence

Modes: `persist_1m`, `persist_3m`, `persist_6m`, `stable_gate`.

- `persist_1m`: current signal's HQM score only. Engine-replication
  mode: must equal hqm_base exactly.
- `persist_3m`: mean HQM percentile over the current signal and the
  prior 2 signals. `persist_6m`: mean over the current signal and
  the prior 5. A name must have a (gated) HQM score at EVERY signal
  in the window to be eligible — missing from any prior window signal
  means excluded, not averaged over fewer signals. Signals before
  enough history exists hold cash. Top 8 by the window mean.
- `stable_gate`: a name must have been top-50% (score ≥ median of
  the eligible scores) in at least 2 of the last 3 signals including
  the current one. A signal where the name had no score counts as NOT
  top-50%. Survivors are ranked by the CURRENT HQM score, top 8.

## Idea 4 — Momentum per unit of correlation-adjusted risk

Modes: `corrk_div`, `corrk_spy`. Formulas fixed BEFORE running.

- `corrk_div`: candidate set = top 20 eligible names by HQM score.
  For each candidate c, mean_corr(c) = mean trailing-252d correlation
  of c to the OTHER 19 names in the top 20. Adjusted score = HQM
  percentile(c) / (1 + mean_corr(c)). Rank adjusted scores
  descending, top 8. A name ranked 21st by HQM cannot enter,
  however low its correlation.
- `corrk_spy`: for every eligible name, corr_spy = trailing-252d
  Pearson correlation of its daily returns to SPY (SPY column of the
  panel; verified present, so the mode is built — no proxy invented).
  Pairs with < 126 overlapping valid daily returns get corr 0.
  Adjusted score = HQM percentile / (1 + corr_spy). Rank descending,
  top 8.

## Idea 5a — Winsorized z-scores

Modes: `rankwin_z`, `rankwin_z_sect`.

- For each horizon, take the raw returns of the candidates (the same
  set the percentile frame is built on), winsorize cross-sectionally
  at the 1st/99th percentiles, convert to z-scores (mean 0, std 1,
  ddof=1; a horizon whose winsorized std is 0 or NaN contributes
  z=0 to every name), then mean z across the four horizons. The
  ≥25th-percentile gate is applied exactly as in HQM. Rank by mean z
  descending, top 8.
- `rankwin_z_sect`: identical, but winsorizing and z-scoring are done
  WITHIN sector groups from `data/sp500_sectors.csv`. CAVEAT
  (labeled, non-PIT): that file is a STATIC current snapshot
  (ticker → sector, no dates), applied retrospectively to the whole
  2000+ window. Sector assignments change rarely but do change, so
  this mode carries mild label staleness. Names with no label go in
  an "Unknown" group; a group with fewer than 2 names contributes
  z=0 to its members.

## Idea 5b — Decay-weighted multi-horizon percentiles

Modes: `decay_recent`, `decay_distant`, `decay_equal`.

- Weighted mean of the four horizon percentiles, weights on
  (21d, 63d, 126d, 252d): recent (0.4, 0.3, 0.2, 0.1), distant
  (0.1, 0.2, 0.3, 0.4), equal (0.25, 0.25, 0.25, 0.25).
  `decay_equal` is an engine-replication mode: must equal hqm_base
  exactly.
- TIE-BREAK (diagnosed during the build): mean percentiles tie
  EXACTLY (rank-based percentiles), so the 8th slot is decided by
  the sort's tie-break. The first attempt used a stable sort and
  read 11.07% vs 11.01% CAGR — picks differed on 31 of 385
  signals, mostly order swaps inside the top 8 plus a few 8th-slot
  swaps (e.g. DOV vs BKR, 1996-04-30). `decay_equal` therefore
  uses pandas' default sort, identical to `_hqm_scores`; every other
  mode in this file uses kind="stable" as a stated tie-break choice.

## Idea 5c — Turnover / cost-aware ranking

Modes: `costpen_0`, `costpen_5`, `costpen_10`.

- score_adj = HQM percentile − penalty if the name was NOT held at
  the prior signal (penalty 0 / 5 / 10 percentile points). "Held at
  the prior signal" means in the picks of the immediately preceding
  SIGNAL. At the first signal there is no prior holding, so the
  penalty applies to every name equally (no ranking effect).
  `costpen_0` is an engine-replication mode: it returns the current
  top 8 unchanged (no re-sort), so it must equal hqm_base exactly.

## Validation

Window and stats convention: equity sliced to ≥ 2000-01-01 and
renormalized (the slice rule used at hqm's promotion to reproduce
hqm_base 11.01% / 0.51 / −58.83% exactly). CAGR by calendar years,
Sharpe = mean/std × √252, MaxDD from the equity curve.
Diagnostics per mode: mean one-way turnover per signal, mean pairwise
trailing correlation of holdings (averaged over signals), mean number
of picks (all signals and 2000+ signals).

| Mode | CAGR | Sharpe | MaxDD | Turnover | Holding corr | Mean n (2000+) |
|---|---|---|---|---|---|---|
| persist_1m (replication) | 11.01% | 0.51 | −58.83% | 0.522 | 0.311 | 8.00 |
| persist_3m | 10.53% | 0.50 | −64.91% | 0.362 | 0.333 | 8.00 |
| persist_6m | 11.86% | 0.58 | −55.20% | 0.285 | 0.381 | 8.00 |
| stable_gate | 10.93% | 0.51 | −62.62% | 0.509 | 0.317 | 8.00 |
| corrk_div | 12.24% | 0.58 | −58.35% | 0.500 | 0.224 | 8.00 |
| corrk_spy | 7.56% | 0.42 | −62.26% | 0.467 | 0.224 | 8.00 |
| rankwin_z | 11.13% | 0.49 | −60.77% | 0.454 | 0.300 | 8.00 |
| rankwin_z_sect | 13.34% | 0.60 | −55.28% | 0.461 | 0.268 | 8.00 |
| decay_recent | 10.57% | 0.50 | −57.51% | 0.560 | 0.309 | 8.00 |
| decay_distant | 9.76% | 0.46 | −61.69% | 0.467 | 0.314 | 8.00 |
| decay_equal (replication) | 11.01% | 0.51 | −58.83% | 0.522 | 0.311 | 8.00 |
| costpen_0 (replication) | 11.01% | 0.51 | −58.83% | 0.522 | 0.311 | 8.00 |
| costpen_5 | 10.57% | 0.49 | −60.28% | 0.450 | 0.310 | 8.00 |
| costpen_10 | 11.78% | 0.53 | −59.05% | 0.381 | 0.308 | 8.00 |

Baseline for comparison: hqm_base 11.01% / 0.51 / −58.83%.
persist_1m, decay_equal, and costpen_0 each reproduce hqm_base
exactly on the 2000+ slice — the engine-copy check passes.
Full-window (1981-03-31 → 2026-10-22) figures are in the strategy
file's `__main__` output; the 2000+ window is the comparable one.
Every mode fills all 8 slots on every 2000+ signal (mean n = 8.00).

Drawdown anatomy (2000+ slice; worst episode peak/trough, and
peak-to-trough drawdown inside each calendar window):

| Mode | Worst episode | GFC | COVID | 2022 |
|---|---|---|---|---|
| persist_1m (= hqm_base) | −58.83%, 2007-10-18 → 2009-05-28 | −58.83% | −43.29% | −32.64% |
| persist_3m | −64.91%, 2007-11-06 → 2009-03-05 | −64.91% | −38.46% | −26.85% |
| persist_6m | −55.20%, 2007-07-19 → 2008-11-20 | −53.04% | −36.99% | −17.75% |
| stable_gate | −62.62%, 2007-10-18 → 2009-07-08 | −62.62% | −41.62% | −34.23% |
| corrk_div | −58.35%, 2007-10-18 → 2009-03-09 | −58.35% | −43.08% | −24.18% |
| corrk_spy | −62.26%, 2007-10-23 → 2009-03-09 | −62.26% | −38.31% | −23.75% |
| rankwin_z_sect | −55.28%, 2007-10-15 → 2009-03-05 | −55.28% | −42.82% | −22.62% |
| costpen_10 | −59.05%, 2007-10-23 → 2009-03-05 | −59.05% | −40.56% | −28.97% |

## Tuning caveat

Every parameter is a small a-priori grid, fixed before the run and
not changed after seeing results: persistence windows (1/3/6),
stable-gate (2-of-3, top-50%), corrisk formulas (fixed before
running), winsorization (1%/99%), decay weights (two tilts + equal),
turnover penalties (0/5/10). Even so, all parameters were evaluated
on the same 2000+ window they are judged on. No mode here is
out-of-sample validated. A mode winning only at one parameter value
and losing at its neighbours (e.g. persist_3m up, persist_6m down;
costpen_5 up, costpen_10 down) is a likely tuning artefact.

## Verdict

- No mode in this round SOLVES the drawdown problem the way
  corrclust_c70 did (−41.99%). The best drawdown cuts here are
  small (persist_6m −55.20%, rankwin_z_sect −55.28%).
- persist_6m — PARTIAL, flagged likely tuning artefact: 11.86% /
  0.58 / −55.20%, turnover nearly halved (0.285). The cut is
  consistent across all three episodes (GFC/COVID/2022), which is
  more than a single-episode artefact — but persist_3m loses on
  every dimension (10.53% / 0.50 / −64.91%), and the window length
  was one of only two values tried. Needs an out-of-sample check.
  Note the mechanism is slower rotation, NOT diversification:
  holding correlation ROSE to 0.381, the highest in the set.
- rankwin_z_sect — PARTIAL, most promising on numbers (13.34% /
  0.60 / −55.28%) but carries the non-PIT sector-label caveat
  (static current snapshot) and has no neighbour variant to check
  against. Needs a PIT sector rebuild + out-of-sample check
  before it is anything more than a lead.
- corrk_div — PARTIAL: 12.24% / 0.58, holdcorr 0.224, but no
  drawdown cut (−58.35%). The ratio re-ranking buys return without
  buying protection.
- costpen_10 — PARTIAL, flagged likely tuning artefact: 11.78% /
  0.53 / −59.05%, turnover 0.381, no drawdown cut; costpen_5 loses
  (10.57% / 0.49 / −60.28%). The turnover saving is mechanical and
  real; the return edge at one of two penalty values is not
  trustworthy without OOS.
- Honest NEGATIVES: corrk_spy (7.56% / 0.42 / −62.26% — favouring
  low-market-correlation names loads the weaker momentum names);
  decay_distant (9.76% / 0.46 / −61.69%, worst of the decay
  family); stable_gate (10.93% / 0.51 / −62.62% — the gate barely
  binds, turnover 0.509 vs 0.522, changes almost nothing);
  rankwin_z (11.13% / 0.49 / −60.77% — return magnitude adds
  noise, not signal).
- The flat mean of percentiles stands: neither decay tilt beats it
  on CAGR (recent 10.57%, distant 9.76% vs equal 11.01%), and the
  turnover penalty only pays at one of two values.
