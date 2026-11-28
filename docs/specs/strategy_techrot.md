# strategy_techrot — Tech Stock Momentum Rotation with Trend Filter and Volatility Brakes (AlphaPilot, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_techrot.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_techrot.py`.

## 1. Source

- **Site / author:** AlphaPilot (alphapilot.tech), user-contributed
  playbook "Tech Stock Momentum Rotation with Trend Filter and
  Volatility Brakes", published 2026-10-04.
- **URL:** https://www.alphapilot.tech/playbooks/tech-stock-momentum-rotation-with-trend-filter-and-volatility-brakes-5ddcac
- **Replication status:** LABELED RECONSTRUCTION of a practitioner
  playbook (rules fully specified in text). Validation: VERIFIED-STRONG
  on the author's window (see §9). Captured source in the repo:
  `docs/literature/web/alphapilot-techrot/` (`source.md` claims ledger +
  `page-text.md` full page copy; practitioner web source, no PDF).
- **Author's own caveats (they carry into this spec):** hindsight-picked
  universe of today's winners; ~2.2-year test window; 30.7%/day
  turnover so costs matter; concentrated correlated tech names.
- **Promotion:** 2026-10-21 at Maulin's direction, after re-validation
  reproduced the sandbox numbers exactly. Promotion changes were
  plumbing only (data location + ensure_cache, per-mode tickers dicts,
  SELF_LOADING/DATA_SOURCES, datetime64[ns] normalization, runner
  encoding for the cost mode — §8). No rule changes.

## 2. Modes

| Mode | Cost | Meaning |
|---|---|---|
| `techrot_base` | 0 bp | The author's rule exactly as published (author published costs-excluded numbers). |
| `techrot_10bp` | 10 bp of traded notional per day (turnover × 0.001) | Honest headline: the author's turnover warning quantified. Runner-facing synthetic encoding — see §8. |

Registry: `TECHROT_MODE_REGISTRY` in `strategy_techrot.py`, aliased as
`MODE_REGISTRY`.

### Per-mode parameters — `techrot_base`

| Parameter | Value |
|---|---|
| cost_bps | 0.0 |
| sma_window | 50 |
| mom_window | 63 |
| top_n | 6 |
| vol_window | 20 |
| cap | 0.30 |
| brake_ratio | 1.3 |
| brake_vol_short / brake_vol_long | 20 / 100 |
| min_qualifiers | 3 |
| cash | none (uninvested = 0 weight; no cash ticker) |
| tickers.universe | AAPL MSFT GOOGL AMZN META NVDA TSLA AVGO AMD ORCL NOW PLTR COST NFLX QCOM MU INTC SMH |

### Per-mode parameters — `techrot_10bp`

Identical to `techrot_base` except:

| Parameter | Value |
|---|---|
| cost_bps | 0.001 (10 bp, charged daily as turnover × 0.001) |

## 3. Universe and ticker roles

Fixed 18-name universe (per-mode `tickers = {"universe": [...]}` in the
registry; per-algorithm ticker-role convention):

| Role | Members |
|---|---|
| universe | AAPL, MSFT, GOOGL, AMZN, META, NVDA, TSLA, AVGO, AMD, ORCL, NOW, PLTR, COST, NFLX, QCOM, MU, INTC, SMH |

17 large US tech/growth stocks + SMH (semiconductor ETF). The universe
is NOT point-in-time: it is the author's 2026 hand-picked list applied
back to 2015 (names enter when their price history starts — e.g. PLTR
from 2020-09-30 — and become eligible once they have ~64 days of
history: SMA50 + 63-day momentum + 20-day vol, see §5 step 2; PLTR was
first held 2020-12-30). This survivorship/hindsight bias is inherent
to the source and is labeled, not fixed.

## 4. Data

- One Yahoo daily frame per ticker: `data/techrot_<TICKER>_daily.csv`,
  read with `header=[0,1]` (Price/Ticker multiindex header as yfinance
  writes it); **Adj Close** used (Close fallback).
- Builder: `data/pull_techrot_inputs.py` (yfinance from
  `start="2015-01-01"`, idempotent, `--force` to rebuild, fails loudly
  on empty downloads). The 2015 start reproduces the validated sandbox
  caches exactly — downloading full history would move the start date
  and change the numbers. All 18 files registered in
  `data/ensure_cache.py`; the strategy calls `ensure_cache(...)` per
  ticker at load.
- Panel assembly (`_load_prices`): per-ticker Adj Close series combined
  on the union of dates, sorted, de-duplicated (first kept), zeros →
  NaN then forward-filled, weekends dropped, index normalized to
  `datetime64[ns]`.
- Every file starts 2015-01-02 except PLTR (2020-09-30, its IPO); the
  strategy's effective start is set by the indicator warmup (§7).

## 5. Signal pipeline (per trading day t, closes only)

For each name i:

1. **Indicators** (trailing, closes ≤ t): SMA50; 63-day return
   `P_t / P_{t-63} − 1`; 20-day vol = std(daily returns, 20) × √252;
   100-day vol likewise.
2. **Eligibility:** close > SMA50 AND 63-day return > 0 AND 20-day
   vol defined. That is ~64 days of history (the binding constraint
   is the 63-day momentum: 64 closes). **vol100 is NOT an eligibility
   condition** — it enters only the series-start gate (§7) and the
   brake average (step 5). Verified: PLTR was held on 32 days from
   2020-12-30, before its vol100 first exists (2021-02-24). Names
   failing any test are out that day.
3. **Ranking:** eligible names ranked by 63-day return, descending;
   keep top 6.
4. **Sizing (before risk scale):** inverse-vol weights
   `u_i = (1/σ20_i) / Σ_j (1/σ20_j)` over the kept names, then the 30%
   cap via **iterative cap-and-redistribute**: clip at 0.30,
   redistribute the excess pro-rata over uncapped names, renormalize;
   repeat ≤ 10 passes until no breach (converges ≤ 2 passes with 6
   names). LABELED DEVIATION: the page prints a single-pass
   cap-then-rescale formula; the iterative version is the standard
   reading of "capped at 30% and then rescaled" and was used in the
   validated build — do not change without re-validation.
   **The cap is SOFT, exactly as the source warns** ("not a hard limit
   when only a few names qualify"): the final renormalization lifts
   weights above 0.30 on few-pick days. Measured on the validated run:
   6 picks (2,175 days) → max weight 0.30000000; 5 picks → 0.30001
   (iterative-loop residue); 4 picks → 0.3004; 3 picks → up to 0.40;
   2 picks → 0.35; 1 pick → 0.50 (the
   single name at 1.0 × the 0.5 breadth brake). Overall max weight
   0.50; 212 invested days exceed 0.30 — 210 of them with ≤ 4 picks
   and 2 with 5 picks (the 0.30001 iterative-loop residue).
5. **Risk scale s (the two volatility brakes):**
   - Universe vol ratio: mean over all names with a price that day
     and both vols defined (the code averages the σ20/σ100 ratio over
     `prices.loc[t]` names, NaN ratios dropped). If mean ratio > 1.3
     → s ×= 0.5.
   - Breadth: if #eligible < 3 → s ×= 0.5.
   - If #eligible = 0 → all cash (weights all 0).
   - Final weights = s × capped weights; uninvested remainder = cash
     (0 return). Exposure steps: 100% / 50% / 25% / 0%.
6. **Execution timing (labeled deviation (a)):** weights decided at
   close t are applied from day t+1's return (`B.shift(1)` in the
   accounting). The playbook trades "at each daily close"; next-day
   application is the conservative reading and matches the validated
   build.

## 6. Accounting

- `X` = gross daily returns per name (`pct_change + 1`, NaN → 1.0, so
  a held name's first panel day contributes a 0 return); gross
  portfolio return `Σ_i B_{i,t-1} (X_{i,t} − 1)`.
- `techrot_10bp` cost: daily turnover `Σ_i |B_{i,t} − B_{i,t-1}|`
  (absolute weight changes across all 18 names; buys and sells both
  count, so a full rotation ≈ 2× notional) × 0.001, subtracted from the
  day's gross return.
- Equity = cumprod(1 + net daily return). Sharpe = mean/std of daily
  net returns × √252 (population std, as in the `__main__` block).
- Measured average daily turnover ≈ 30.6% (matches the author's
  30.7%/day); at 10 bp the drag is ≈ 9.4 pp of CAGR per year.

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel is ignored;
  prices self-load via ensure_cache (DATA_SOURCES lists the 18 CSVs).
- Warmup: the result series starts at the first day ANY name has ALL
  FOUR indicators defined (`valid` mask: sma50 & mom63 & vol20 &
  vol100, per-indicator ANY across names; vol100 is the binding one —
  100 return observations). That day is **2015-05-28** on current
  data, and the result is sliced from it (`B.loc[first:]`). Per-name
  ELIGIBILITY is a lower bar (~64 days, §5 step 2) — the 100-day
  figure gates only the series start (and the brake average), never
  whether a specific name can be held. No weights are emitted before
  the start day (no zero-filling through warmup). Zero-weight ROWS
  after the start are real decisions (brakes at 0% / no eligible
  names = all cash), not warmup filler.
- `res.weights` always carries the real per-name decision weights.

## 8. Runner encoding (techrot_10bp only)

The library runner recomputes returns as `(B.shift(1)·(X−1)).sum(1)`
and has no per-day cost term, so returning the real B/X for the cost
mode would print GROSS numbers — hiding the mode's whole point. For
`techrot_10bp`, `run()` therefore returns a synthetic single-column
encoding (precedent: `strategy_schwarzvol.py`,
`strategy_defabsret.py`):

- `B` = 1.0 on a single column `"TECHROT"`; `X` = 1 + net daily return.
- The runner then reproduces the standalone net RETURNS from day 2
  onward; the equity LEVEL differs by the first day's entry cost
  (−0.1%: standalone equity starts at 0.999 because day 1 pays full
  entry turnover × 10 bp, and the runner's `B.shift(1)` drops that
  first return — the caveat is also in the code comment in `run()`).
  CAGR / Sharpe / MaxDD therefore agree: the CI test asserts the
  10bp runner-encoded CAGR and MaxDD within 0.005 of standalone. (The
  <1e-6 runner-accounting equity assertion applies to `techrot_base`,
  whose real B/X reproduce its standalone equity with max relative
  deviation 0.0.)
- Consequences, disclosed: runner tax stats for this mode are computed
  on the synthetic B and are NOT meaningful; per-name attribution for
  this mode lives in `res.weights`.
- `techrot_base` returns the real B/X; runner accounting reproduces
  its standalone equity to <1e-6 (asserted in the CI test).

## 9. Validation

Run 2026-10-21 (current caches), standalone `__main__`:

**Author window 2024-06-03 → 2026-08-20:**

| | Total return | Sharpe | MaxDD | Avg daily turnover |
|---|---|---|---|---|
| Ours (0 bp) | +116.4% | 1.27 | −27.7% | 30.6% |
| Author | +109.8% | 1.48 | −27.9% | 30.7% |

Total within 7 pp, MaxDD within 0.2 pp, turnover within 0.1 pp —
STRONG replication. Sharpe gap (1.27 vs 1.48) is likely
annualization/trade-level convention in the author's engine.

**Full history 2015-05-28 → 2026-10-20 (n = 2867 days):**

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| techrot_base | 33.20% | 1.27 | −36.76% |
| techrot_10bp | 23.85% | 0.97 | −39.92% |

**Library runner** (`run_all_strategies.py --strategy strategy_techrot`,
2026-10-21; `data/final_summary_report.strategy_techrot.csv`): both
modes OK, 3 runs incl. SPY benchmark, 0 omitted / 0 unexpected,
2015-05-28 → 2026-10-20:

| Mode | Runner CAGR | Runner Sharpe | Runner MaxDD | Standalone |
|---|---|---|---|---|
| techrot_base | 33.13% | 1.32 | −36.76% | 33.20% / 1.27 / −36.76% |
| techrot_10bp | 23.81% | 0.94 | −39.92% | 23.85% / 0.97 / −39.92% |

MaxDD exact under both conventions; CAGR within 0.07 pp; Sharpe
differences are the runner's own convention. Critically, the two modes
DIFFER in the runner (33.13 vs 23.81 CAGR) — the §8 encoding carries
the cost drag into runner accounting, as designed.

## 10. Drawdown anatomy (observed, full-history run)

- **2022 tech bear (worst):** MaxDD −36.76%, trough 2022-10-18;
  calendar-2022 −34.5%, intra-year MaxDD −36.1%. Grinding decline
  whipsawed SMA50 eligibility; brakes paced the loss, didn't avoid it.
- **2020 COVID:** intra-year MaxDD only −15.6%, calendar-2020 +99.7% —
  the brakes' designed moment.
- **2025 (author window):** −27.7% inside a bull market — correlated
  tech selling off together breaks several trends the same week.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, cost handling or data sources MUST update, in the same
change: this spec (§§2–8), the file's 7-section docstring, the CI
test if any asserted number moves, and the paper-map rows'
`results_comparison` if the validation story changes. Stale docs are
worse than no docs — mark "needs review" rather than leaving wrong
numbers.
