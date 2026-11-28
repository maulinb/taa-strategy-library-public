# strategy_whiteknuckle — White Knuckle (Carter, via BestFolio, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_whiteknuckle.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_whiteknuckle.py`.

## 1. Source

- **Site / author:** BestFolio Research (practitioner source),
  "Seven Leveraged Tactical Strategies: How They Work, What Breaks
  Them", published 2026-05-22, corrected through 2026-10-22, §6.
  https://bestfolio.app/blog/leveraged-tactical-strategies-release
  The strategy is David Alan Carter's, as published by BestFolio;
  NOT an academic paper.
- **Replication status:** VERIFIED. The published rule is complete
  except one unstated parameter (the inverse-volatility lookback,
  labeled **A1** in §5); our run replicates the published levels,
  window, and failure mechanism (§9).
- **Published rule (verbatim substance):** monthly; 50% in a
  leveraged risk-parity core (inverse-volatility weighted across
  SPXL 3x S&P, TQQQ 3x Nasdaq, TMF 3x long bonds) + 50% in a
  momentum rotation that picks the single best 3-month return from
  an 8-candidate hedge universe (EUO, IVOL, UUP, USDU, YCS, SPXL,
  TQQQ, TMF). **No trend filter** ("You hold the leveraged core
  through everything, including drawdowns").
- **Published claims (2019–2026 only):** 11.95% CAGR / −49.07%
  MaxDD / 0.44 Sharpe (monthly, above cash) / 0.68 Sortino / 0.24
  Calmar. The post calls the 0.44 Sharpe "the lowest in the release
  for a reason"; the short window is because the hedge-sleeve funds
  did not exist earlier (IVOL incepted 2019-05-14).
- **Literature:** `docs/literature/web/bestfolio-seven-leveraged/`
  (`source.md` + `paper-page.md`). **No PDF** — the capture note in
  `source.md` explains (no headless PDF toolchain in this
  environment; the complete article text is preserved in
  `paper-page.md`).
- **Dedup (checked 2026-10-22):** NO duplicate at root or in the
  paper map. Distinct from `strategy_carter12.py` (Carter's 12%
  Solution: 60/40 equity/bond momentum, different rule) and from
  the library's risk-parity files (`strategy_riskparitytf.py`
  et al.: unlevered, trend-gated, different universes). No other
  library strategy combines a leveraged inv-vol core with a
  best-of-8 currency/vol hedge rotation.
- **Promotion:** 2026-10-22 at Maulin's direction (the
  promote-genuinely-work follow-on set), from
  `research/sandbox/sandbox_strategy_whiteknuckle.py`. Promotion
  changes were plumbing only (§8); no rule changes.

## 2. Modes

| Mode | A1 vol lookback | Meaning |
|---|---|---|
| `whiteknuckle_standard` | 60 trading days | Headline mode: the published rule with the labeled A1 choice (~3 months, matching the rotation horizon). |
| `whiteknuckle_vol12m` | 252 trading days | A1 sensitivity ablation (not in the source): measures how much the unstated lookback matters. It barely does (§9). |

Registry: `WK_MODE_REGISTRY` in `strategy_whiteknuckle.py`,
aliased as `MODE_REGISTRY`. Both modes share every parameter
except `vol_days`. **Modes are never collapsed** — each mode is
its own row everywhere modes are displayed.

### Per-mode parameters — `whiteknuckle_standard`

| Parameter | Value |
|---|---|
| vol_days (A1) | 60 |
| tickers.core_spxl / core_tqqq / core_tmf | SPXL / TQQQ / TMF |
| tickers.hedge_euo / hedge_ivol / hedge_uup / hedge_usdu / hedge_ycs | EUO / IVOL / UUP / USDU / YCS |
| core weight | 0.50, split ∝ 1/σ over the 3 core legs (σ = trailing 60d daily-return stdev × √252, sampled at the signal month-end) |
| rotation weight | 0.50 in the single best-3m candidate of the 8-name hedge universe |
| momentum (A2) | month-end close / month-end close 3 month-ends earlier − 1 |
| overlap (A3) | rotation winner may be a core leg; weights ADD |
| rebalance | monthly, last trading day of each month |
| trend filter | none |
| costs | 0 bp (gross, the post's convention) |

### Per-mode parameters — `whiteknuckle_vol12m`

Identical to `whiteknuckle_standard` except:

| Parameter | Value |
|---|---|
| vol_days (A1) | 252 |

## 3. Universe and ticker roles

- **Core (3, always held, 50% of book):** SPXL (3x S&P 500),
  TQQQ (3x Nasdaq-100), TMF (3x long Treasuries), weighted by
  inverse realized volatility.
- **Hedge/rotation universe (8, exactly one held at 50%):** EUO
  (inverse euro), IVOL (rate vol), UUP (long USD), USDU (long USD
  basket), YCS (inverse yen), plus the three core legs SPXL /
  TQQQ / TMF (overlap by design, A3 — the winner can take the book
  to ~65–80% in one 3x fund).
- Per-mode `tickers` dicts carry the roles (`core_*`, `hedge_*`);
  the logic reads tickers from the registry config, never literals
  (the `_load_panel` panel/Yahoo split keys off the panel membership
  TQQQ/TMF/UUP, as in the sandbox).

## 4. Data

- `data/taa_prices.csv` — repo panel; TQQQ / TMF / UUP read from it.
  Loaded via `ensure_cache("taa_prices.csv")` (registration
  `"taa_prices.csv": "pull_taa_prices.py"` already in
  `data/ensure_cache.py` — **no new registration needed**).
- **Live Yahoo pulls (per run):** SPXL, EUO, IVOL, USDU, YCS are
  not in the repo panel; `yfinance.download(..., start="2008-01-01",
  auto_adjust=True)["Close"]` (adjusted closes). Because these five
  legs are live pulls, the tail of the run can drift slightly as
  Yahoo revises/extends its data — this is the documented cause of
  the two validation vintages in §9.
- Panel assembly: panel columns de-duplicated (first kept) and
  sorted; Yahoo frame merged in by column; index normalized to
  `datetime64[ns]`, tz-naive; weekends dropped (`dayofweek < 5`);
  zeros → NaN, then forward-fill (holidays); leading pre-inception
  NaNs stay (they gate the first valid signal, §7).

## 5. Signal pipeline (monthly rebalance)

Notation: `px` = daily adjusted closes on the 8 tickers;
`me_dates` = last trading day of each calendar month present in
`px` (`trading_calendar.last_trading_days`); `me = px[me_dates]`.

Per signal month-end `T` in `me_dates`:

1. **Core vol:** `σ_i = stdev(daily returns of core leg i, trailing
   vol_days) × √252`, sampled at `T` (`vol_days` = 60 standard /
   252 vol12m — labeled **A1**, the one parameter the post leaves
   open; vol input is the real 3x funds' own returns, **A4**).
2. **Rotation momentum (A2):** `mom3[T] = me[T] / me[T − 3
   month-ends] − 1` over all 8 hedge-universe names.
3. **Validity:** `T` is a signal date iff `mom3[T]`, the core vol
   at `T`, and `me[T]` are all non-NaN for every leg. (Binding
   constraint: IVOL, incepted 2019-05-14 — first valid signal
   2019-08-31, so the equity window opens 2019-09-02.)
4. **Core weights:** `w_i = (1/σ_i) / Σ_j(1/σ_j) × 0.50` over
   SPXL/TQQQ/TMF.
5. **Rotation weight:** `winner = argmax mom3[T]` over the 8
   names; `w[winner] += 0.50` (**A3**: adds to any core weight —
   no exclusion).
6. **Monthly weights** `B_m[T]` = the 8-name vector from steps
   4–5 (row sum exactly 1.0). `picks[T] = winner` is recorded.

## 6. Accounting

- Daily weights `B` = `B_m` forward-filled over the daily index
  from the first signal date; `X` = daily gross returns
  (`pct_change + 1`, NaN → 1.0) of the 8 legs.
- Portfolio daily return: `Σ_i B[i, t−1] · (X[i, t] − 1)`
  (Convention A, decision-date weights, `B.shift(1)`); equity =
  `cumprod(1 + port)`, sliced to dates **after** the first signal
  date (the signal day itself earns nothing). 0 bp, gross of taxes
  (**A5** — the post's convention; the post warns the thin hedge
  funds' spreads would lower real rotation returns).
- Stats in `run_validation()` (`_stats`): CAGR by calendar years
  (`days/365.25`), Sharpe = mean/std of daily equity returns ×
  √252 at rf=0 (the post's 0.44 is monthly, above cash — not the
  same convention).
- Observed average total weights (standard): TQQQ 33.9%, TMF
  26.0%, SPXL 25.1%, YCS 9.2%, EUO 3.4%, IVOL 1.7%, UUP 0.6%,
  USDU 0.0% — in practice a leveraged-equity book with a currency
  hedge overlay (A3 at work).

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel is
  ignored; data self-loads via `ensure_cache` + live Yahoo (§4).
- The strategy's own contract is **compute-then-trim on the full
  panel**: vol and 3-month momentum are computed on the complete
  history, and only the **output** (B, X, equity) is sliced to
  start after the first valid signal month-end (2019-08-31 →
  equity from 2019-09-02).
- No weights are emitted before the first valid signal — no
  zero-filling through the warmup. `Algo.__init__` receives
  `min_history_days = vol_days + 70` (sandbox value, unchanged).

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **Paths:** `REPO_ROOT` resolves as the file's own directory
   (sandbox: three directories up from `research/sandbox/`).
2. **Declarations:** `SELF_LOADING = True` and `DATA_SOURCES`
   added (`yahoo`: the five live-pull tickers; `csv`:
   `taa_prices.csv`). The sandbox relied on its sandbox location
   being outside the runner's declare-then-use gate.
3. **Registry hygiene:** `from_registry` / `__init__` copy the
   mode dict and the nested `tickers` dict; the instance keeps the
   copy as `self.config` / `self.tickers`. The sandbox's `run()`
   read the registry entry directly (logic unchanged — it reads
   the same `vol_days` / `tickers` values).
4. **Docs:** the 7-section docstring carries the canonical
   MAINTENANCE NOTE wording (copied from
   `strategy_finlabmombreadth.py`; the sandbox's note was a custom
   variant covering the same triggers) and WHERE TO FIND RESULTS
   was rewritten for the root locations, recording both validation
   vintages (§9).
5. **Nothing else:** `_load_panel`, the signal pipeline (§5), the
   accounting (§6), the results dataclass (`B`, `X`, `equity`,
   `monthly_B`, `picks` — what the runner consumes), `run()` /
   `run_validation()` logic, and all parameters are the sandbox's,
   verbatim. No runner-contract fix beyond items 1–3 was needed.

## 9. Validation

Window 2019-09-02 → 2026-10-22, 87 signal months, both modes,
both vintages. Rotation picks identical in every run: TQQQ=36,
YCS=16, SPXL=13, TMF=12, EUO=6, IVOL=3, UUP=1, USDU=0.

| Build / vintage | Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| Sandbox, Oct-22 sweep | standard | 13.65% | 0.52 | −46.94% |
| Sandbox, Oct-22 sweep | vol12m | 13.47% | 0.52 | −46.41% |
| Sandbox, promotion re-run (×2 stable) | standard | **13.59%** | **0.52** | **−46.94%** |
| Sandbox, promotion re-run (×2 stable) | vol12m | **13.43%** | **0.51** | **−46.41%** |
| Published (BestFolio, 2019–2026) | — | 11.95% | 0.44 (monthly) | −49.07% |

**Data-vintage drift (accepted by the coordinator):** between the
sweep and the promotion re-run, the standard CAGR moved −0.06pp
(vol12m −0.04pp, −0.01 Sharpe) while the window, all 87 picks, the
monthly weights, MaxDD, and the standard Sharpe are identical.
The five non-panel legs (SPXL/EUO/IVOL/USDU/YCS) are pulled live
from Yahoo per run (§4); small revisions/extensions in that data
move the CAGR tail without touching any signal. This is a data
vintage difference, not a logic change — no tuning was applied to
chase the sweep figure.

**Vs published:** promotion vintage runs +1.64pp CAGR, +0.08
Sharpe, 2.13pp shallower MaxDD on an essentially identical window
(ours starts one signal month after IVOL's 3-month warmup).
Residual gap is consistent with the labeled choices (A1 lookback,
A2 month-end sampling, Yahoo vs source data, Sharpe convention).

**A1 ablation:** 60d vs 252d changes CAGR by 0.16pp (promotion
vintage) with identical picks in all 87 months — the unstated
lookback is a safe labeled choice, not a tuning lever.

**Verdict: VALIDATED.** Levels, window, and the failure mechanism
(2022: hedge picks YCS/EUO, yet the unfiltered core dominates the
loss; calendar 2022 −42.60%) all replicate.

## 10. Drawdown anatomy (observed, 2019-09-02 → 2026-10-22)

- **COVID crash (worst):** −46.94%, peak 2020-02-19 → trough
  2020-03-18. The unfiltered 50% core rode 3x equities into the
  fastest crash on record; the Feb-28 rotation signal moved the
  hedge 50% into TMF, which spiked then crashed in the mid-March
  rates whipsaw — the hedge leg added pain at the exact trough.
  Fast recovery (Feb–Apr 2020 net +3.25%): the defense is recovery
  beta, not crash avoidance.
- **2022 joint stock/bond bear:** calendar-year −42.60%, in-year
  MaxDD −44.9%. The post's own stated failure, reproduced: SPXL,
  TQQQ and TMF all fell together and the core stayed invested; the
  rotation found the hedge trend (YCS 7 of 12 signals, EUO 3) but
  a 50% hedge sleeve cannot offset a 50% core at 3x falling on
  both legs.
- **2025 tariff crash:** in-year MaxDD −34.08%, year netted
  +9.46% — deep fast drawdown, V-recovery harvested by the
  always-on core (the 2020 pattern).

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, or data sources MUST update, in the same change: this
spec (§§2–9), the file's 7-section docstring, the CI test if any
asserted number moves, and the paper-map rows'
`results_comparison` if the validation story changes. Stale docs
are worse than no docs — mark "needs review" rather than leaving
wrong numbers.
