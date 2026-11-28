# Algorithm Strat: Fan, Kearney, Li & Liu GRJMOM (grjmom)

## Source

- Fan, Minyou, Fearghal Kearney, Youwei Li & Jiadong Liu,
  *Momentum and the Cross-Section of Stock Volatility*, Journal of
  Economic Dynamics and Control 144 (2022) 104524.
  DOI: 10.1016/j.jedc.2022.104524. SSRN working paper (2020):
  Queen's Business School Working Paper 2020/01. Open-access
  publisher PDF read in full 2026-11-07:
  `https://pureadmin.qub.ac.uk/ws/files/380981888/Momentum_and_the_cross_section_of_stock_volatility.pdf`
  (NOT archived in `docs/literature/` by this build — the build
  scope was the sandbox file only).
- Replication status: **VERIFIED from the full text** (not from a
  summary). The paper's rules are implemented as stated; the
  validation below is on a **US ANALOG** universe (S&P 500 PIT
  constituents, 2016+), not the paper's UK universe, so the UK
  numbers are directional validation only.
- Published numbers (Table 6, Panel A, UK stocks, Jan 1965–Jul
  2018; annualised mean / SD / Sharpe / MaxDD of the WML
  portfolio): **GRJMOM 22.4% / 19% / 1.18 / −47%**;
  XSMOM (N = 0) 17.9% / 27% / 0.67 / −90%;
  SRMOM (N = 1) 17.7% / 19% / 0.92 / −71%.
  Winner/loser split: GRJMOM winner 25.5%, loser +2.9% (vs XSMOM
  loser +7.9% — the improvement comes mostly from the short leg).
  Crash evidence (Sec. 5, Table 8): worst XSMOM month Apr 2009
  −75.9%; GRJMOM −17.9% that month (+58pp). Six months to Jun
  2009: XSMOM −86.6%, SRMOM −20.5%, GRJMOM −11.1%.
  $1 in 1971 → Jul 2018: GRJMOM >$10,000 vs XSMOM $557,
  SRMOM $1,877.
- **KNOWN DISCREPANCY (do not hide, do not excuse):** our headline
  levels do NOT replicate — ours +6.10% / Sharpe 0.26 /
  MaxDD −19.72% vs published 22.4% / 1.18 / −47%. This is a genuine
  ours-vs-published shortfall, NOT a bug: the paper's sample is all
  LSE stocks 1965–2018 (a far stronger momentum sample — our own
  XSMOM is −0.72% over the full window), while ours is S&P 500
  large caps 2016–2026, and the headline mode's 69-month window
  misses the two biggest crash months. The STRUCTURE replicates
  (4/5 validation checks — the Sharpe-gap check now fails its +0.05
  threshold at +0.03 after the 2026-11-19 RF-alignment fix; the other
  four still pass), the magnitude does not. Grade:
  **PARTIALLY WORKS**.

## Universe and data

- Price source: `data/sp500_ohlcv.parquet` (daily Close,
  2015-01-02 → present, **price-only, no dividends** — same
  limitation as the repo's other PIT builds; ~1.5–2pp/yr level drag
  on long legs, spread roughly intact).
- Membership (point-in-time): `data/membership/sp500.csv`
  (`date_added` / `date_removed`); a stock is a candidate at
  selection month-end `t` iff added by `t` and not yet removed.
- Risk-free rate (N-selection Sharpe only): `data/french_ff5_monthly.parquet`
  column `RF` (monthly, /100). All three sources via
  `data/ensure_cache.py` (linked, fail-loud).
- `DATA_SOURCES` declares parquet
  `[sp500_ohlcv.parquet, french_ff5_monthly.parquet]` and csv
  `[membership/sp500.csv]`; no Yahoo/FMP/FRED names (the class is
  `PIT_MANAGED_UNIVERSE`, self-loading, ignores the runner panel).
- First holding month is 2016-02 (fixed-N modes); the headline
  `grjmom` mode first trades 2021-02, after its 60-month
  N-selection warmup. No weights are emitted before the warmup
  (no zero-filling through the warmup; the equity curve starts at
  the first traded month).

## Signal computation — per selection month-end t

Definitions (paper Sec. 2.2, Eq. 7; implementation labels A1–A8
in the file docstring):

- **Formation window (12-1):** 11 months of daily data ending at
  month-end(t−1) — the most recent month is skipped. Formation
  return `R_k` = simple cumulative return over that window, from
  daily simple returns (paper aggregates daily → monthly, then
  compounds; identical up to rounding). Raw, not excess, returns
  (the risk-free rate is common across stocks within a month, so
  the excess-vs-raw ranking difference is second-order).
- **Realised volatility (footnote 16):** `sigma_k = sqrt(sum of
  squared daily simple returns)` over the same 11-month window.
  The paper annualises by sqrt(252); the constant cannot change
  any within-month ranking for fixed N, so it is omitted.
- **Eligibility (A4, repo convention — not the paper's
  "continuously traded" screen):** ≥70% valid daily returns AND
  ≥40% non-zero daily returns in the formation window. A month
  with fewer than 20 eligible names (2 × `MIN_LEG`) is skipped.
- **Ranking (Eq. 7):** `score_k = R_k / sigma_k^N`. N = 0 is
  XSMOM (plain return ranking); N = 1 is SRMOM (Sharpe ratio);
  N = 2 is RVMOM (return-to-variance). Ties are broken by stable
  sort order (position in the eligible-name list, which follows
  panel column order) — deterministic for a fixed panel.
- **N selection, headline mode only (Sec. 4.3):** for holding
  month `h`, `N_h` = argmax over the grid N ∈ [0, 4] step 0.1 of
  the Sharpe ratio of that N's WML returns over all holding
  months strictly before `h` (excess over French RF), requiring
  ≥ 60 months of history (`N_INIT_WINDOW`). First max on ties
  (smallest N). **RF-alignment fix (2026-11-19):** the French RF
  series is month-start dated, so it must be shifted to month-end
  (`rf.index += MonthEnd(0)`) before reindexing onto the calendar
  month-end holding index — pre-fix the reindex matched nothing and
  the selection/validation Sharpes were computed on gross returns.
  Selected-N path on our panel: mean 2.86, mode
  3.0 (47 of 69 months), 8 months at the grid cap 4.0, last
  value 1.6 — the selector wants MORE vol penalty than the
  paper's UK full-sample optimum (2.8), consistent with the
  paper's finding that optimal N rises over time.
- **Holding month:** (t, t+1]; month-ends are true calendar
  month-ends only (the partial final month in the daily panel is
  dropped).

## Portfolio construction

- **Legs (Sec. 2.2):** top decile long / bottom decile short,
  equal-weighted within each leg (`kk = max(10, 10% of eligible)`),
  monthly rebalance, 1-month holding. Zero net-investment:
  $1 long winners / $1 short losers (total active position $2);
  NO leverage, NO time-varying position size (unlike Barroso &
  Santa-Clara CVS).
- **Leg return:** equal-weighted buy-and-hold over the holding
  month; a name with no valid holding-month return is excluded
  from its leg (weights renormalised over the valid names).
  Portfolio return = winner-leg return − loser-leg return.
- **Costs:** 0 bps, gross of transaction costs (the paper's
  numbers are also gross).
- **What was deliberately NOT built:** the commodity /
  equity-index / fixed-income samples (no PIT panel for them
  here), the CVS comparison (Table 9), and the factor regressions
  (Tables 7, 10).

## Per-mode parameter table

| Mode | N | Rule | Formation | Legs | Rebalance | Holding |
| --- | --- | --- | --- | --- | --- | --- |
| `grjmom` | time-varying, expanding-window Sharpe, grid 0–4 step 0.1, 60-month initial window (Sec. 4.3) | `score = R / sigma^N`, N picked per month | 12-1 (11 months daily, skip most recent) | Top/bottom decile, equal-weighted, $1/$1 | Monthly, month-end | 1 month |
| `grjmom_n28` | 2.8 fixed (paper's UK full-sample Sharpe-optimal N, Sec. 4.2.1 — a paper value, NOT tuned on our data) | `score = R / sigma^2.8` | Same | Same | Monthly, month-end | 1 month |
| `grjmom_n2` | 2.0 fixed (RVMOM, Eq. 5) | `score = R / sigma^2` | Same | Same | Monthly, month-end | 1 month |

All three modes share the identical formation, eligibility
(≥70% valid / ≥40% non-zero daily returns), decile, and
equal-weight machinery; only N differs. The paper's SRMOM
(N = 1) and XSMOM (N = 0) are NOT promoted modes — they are
computed inside `run_validation()` only, straight from the
per-N WML matrix, as the like-for-like benchmarks.

## Measured results (builder's own, NOT published)

Re-verified 2026-11-11 on the root build with numbers identical
to the 2026-11-07 sandbox run. 12-1 decile WML, S&P 500 PIT,
price-only, gross. Sharpe is on monthly excess over French RF.

Full windows (fixed-N modes 129 months, 2016-02 → 2026-10;
headline `grjmom` 69 months, 2021-02 → 2026-10):

| Mode | Ann. ret | Vol | Sharpe | MaxDD | Worst month |
| --- | --- | --- | --- | --- | --- |
| `grjmom` | +6.10% | 14.73% | +0.26 | −19.72% | −13.35% (2026-07) |
| `grjmom_n28` | +3.55% | 15.09% | +0.16 | −20.30% | −9.23% (2022-01) |
| `grjmom_n2` | +4.39% | 17.58% | +0.21 | −28.82% | −12.51% (2026-07) |
| `srmom` (benchmark) | +1.10% | 21.14% | +0.05 | −45.78% | −20.71% (2020-11) |
| `xsmom` (benchmark) | −0.72% | 23.11% | −0.01 | −48.43% | −22.19% (2020-11) |

Like-for-like on the `grjmom` window (2021-02 → 2026-10, 69m):

| Mode | Ann. ret | Vol | Sharpe | MaxDD |
| --- | --- | --- | --- | --- |
| `grjmom` | +6.10% | 14.73% | +0.26 | −19.72% |
| `grjmom_n28` | +7.49% | 13.13% | +0.37 | −12.32% |
| `grjmom_n2` | +9.56% | 16.27% | +0.45 | −18.84% |
| `srmom` | +7.01% | 19.97% | +0.28 | −21.90% |
| `xsmom` | +5.91% | 23.22% | +0.23 | −25.02% |

Gaps vs XSMOM (common window): vol ratio 0.63 (paper 0.70),
MaxDD ratio 0.79 (paper 0.52), Sharpe gap +0.03 (paper +0.51),
return gap +0.20pp (paper +4.5pp). Fixed-N Sharpe ordering on
the common window: XSMOM 0.23 < SRMOM 0.28 < N = 2 0.45, with
N = 2.8 at 0.37 — the paper's hump shape in N replicates (peak
near N = 2–2.8, not at the grid cap). GRJMOM beats XSMOM in 5/5
overlapping worst months (the other 5 of XSMOM's 10 worst predate
the `grjmom` window).

Validation checks (like-for-like, common window): sharpe-NOT-better,
vol-lower, dd-shallower, ret-higher, n-ordering — **STRUCTURAL
PASS (4/5 checks)**. Return LEVEL vs the paper is reported, not
required (D1 sample mismatch).

## Drawdown anatomy (observed)

- **Nov 2020 vaccine rotation (XSMOM's worst month):** XSMOM
  −22.19% in one month; SRMOM −20.71%; fixed-N GRJMOM halves it
  (N = 2 −11.78%, N = 2.8 −9.11%). Mechanism (paper's): the short
  leg's high-vol rebounders are demoted out of the loser decile
  by the vol penalty. The headline `grjmom` mode has NO reading
  here — its window starts Feb 2021 — so this crash-mitigation
  evidence comes from the fixed-N modes. Same pattern Apr 2020
  (COVID rebound): XSMOM −15.22% vs N = 2 −7.91%, N = 2.8 −6.74%.
- **2020–2022 momentum grind (XSMOM MaxDD −48.43%, peak Mar 2020
  → trough Jan 2022):** NOT a single crash — Mar 2020 itself
  PAID (+17.94% XSMOM); the damage is the rebound grind (Apr 2020
  −15.22%, Nov 2020 −22.19%, Feb 2021 −11.83%). Vol penalty
  compresses the whole episode: N = 2 MaxDD −28.82%, N = 2.8
  −20.30% (same trough Feb 2022). Lesson: the paper's crash story
  replicates as a grind story on this panel.
- **Jul 2026 (XSMOM's worst month inside the `grjmom` window):**
  XSMOM −20.11%; headline `grjmom` −13.35%; N = 2.8 −5.53%
  (best). Headline `grjmom` MaxDD −19.72% is a fresh episode
  (peak Jun 2026 → trough Aug 2026), not the 2020–2022 grind —
  its short window (69 months) means one recent drawdown dominates
  its record.
- **Counter-example (observed, honest): Jan 2022, the vol penalty
  HURT** — `grjmom` −8.90% vs XSMOM −5.64% (N = 2.8 −9.23%,
  worst of the family). High-vol names were the winners that
  month; the penalty demoted the payers. The vol penalty is not a
  free lunch.

## Runner encoding and panel contract

- `run()` returns an `AlgoResult` with `.B` and `.X` following
  the asymstickynco / trinitypub / etfrot precedent: a synthetic
  single-column B/X (B = 1.0 on the mode column, X = 1 + net
  monthly WML return), with a leading flat row at the last
  pre-trading month-end so the runner's `B.shift(1)` reproduces
  the standalone equity exactly (first-row return is 0: no
  position held yet). 0 bps costs, so gross = net.
- The real per-name signed leg weights (decision-date-aligned:
  the row at selection month-end `t` holds the weights decided
  at `t`) are attached as `res.decision_weights`; long leg sums
  to +1.0 and short leg to −1.0 each month. Monthly returns are
  attached as `res.port_ret`, the equity curve as
  `res.equity_curve`; the headline mode also attaches the
  selected-N series as `res.n_selected`.
- **B/X check (promotion, 2026-11-11, standalone per mode):**
  returns rebuilt from `.B`/`.X` via the runner's formula
  `(B.shift(1) * (X - 1)).sum(axis=1)` match the mode's own
  monthly returns with max abs diff 1.11e-16, rebuilt equity
  matches `equity_curve` exactly, legs sum +1/−1, flat first row
  present — **PASS on all 3 modes** (`grjmom` 69 months,
  `grjmom_n28` / `grjmom_n2` 129 months each).
- The strategy is self-loading and ignores the runner panel
  (`PIT_MANAGED_UNIVERSE`). The runner trial (planning all 3
  modes, skipping none) is the coordinator's step, not covered
  here.

## Maintenance

- Any change to logic, thresholds, universe, rebalance, or data
  MUST update this spec, the file's 7-section docstring, and the
  paper-map row together. Stale docs are worse than no docs.
- The N-grid (0–4 step 0.1), the 60-month N-selection warmup, and
  the 12-1 formation are the paper-defining mechanics: changing
  any of them is a new strategy variant, not a parameter tweak.
- The known discrepancy (levels vs the paper) is a property of the
  US-large-cap analog sample, not a defect to be "fixed" by
  retuning N on our data — `grjmom_n28` uses the paper's UK
  optimum (2.8) precisely so it is not tuned on our panel.
