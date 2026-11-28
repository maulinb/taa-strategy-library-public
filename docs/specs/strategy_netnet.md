# Implementation Spec — Graham Net-Nets

**File:** `strategy_netnet.py` (class `NetNet`)
**Source:** Benjamin Graham, "The Intelligent Investor" (1949), Ch. 15 (net-nets:
buy stocks trading below 2/3 of net current asset value); validation reference:
Oppenheimer, H.R. (1986), "Ben Graham's Net Current Asset Values: A Performance
Update", Financial Analysts Journal — 29.4%/yr 1970–1983 vs 11.5% NYSE-AMEX.
**Replication status:** labeled reconstruction (NOT "verified replication").
**Spec scope:** all three registry modes (`netnet`, `netnet_half`, `netnet_sc`).

## 1. Modes

| Mode | Universe | NCAV threshold | Notes |
|---|---|---|---|
| `netnet` | PIT S&P 500 | price < 2/3 × NCAV/share | baseline Graham rule |
| `netnet_half` | PIT S&P 500 | price < 1/2 × NCAV/share | deeper-value variant (OUR variant, not Graham's) |
| `netnet_sc` | PIT S&P SmallCap 600 | price < 2/3 × NCAV/share | faithful universe (Graham fished in small caps) |

Per-mode parameter table (from `MODE_PARAMS`):

| Parameter | netnet | netnet_half | netnet_sc |
|---|---|---|---|
| `universe` | `sp500` | `sp500` | `sp600` |
| `thresh` | 2/3 | 1/2 | 2/3 |
| `tickers.cash` | `None` (episodic sleeve; no qualifiers → cash at 0% return) | same | same |
| `gamma` | 0.0002 (2 bps half-turnover) | same | same |

`MAX_NAMES = 50` (all modes): diversification cap — if more than 50 qualify, keep the
50 cheapest by P/NCAV.

## 2. Universe (exact tickers and roles)

| Role | Value |
|---|---|
| `tickers.cash` | `None` — no cash ticker; empty qualifier set → all-zero weights (cash at 0% return) |

The traded universe is **the PIT index membership itself** (S&P 500 or S&P SmallCap 600
via `data.investable_universe.members_on`), intersected with tickers present in both
the OHLCV panel and the fundamentals panel. There are no fixed ticker roles — the
basket is selected annually from the screen.

## 3. Data inputs and point-in-time timing

- **Prices:** self-loaded OHLCV panels — `data/sp500_ohlcv.parquet` (786 names, 2015+)
  or `data/sp600_ohlc.parquet` → actually `data/sp600_ohlcv.parquet` (886 names, 2019+).
  Closes AND opens are used (next-open execution); both from the same OHLCV pull
  (never adjusted-Close mixed with raw Open).
- **Fundamentals:** `data/fundamentals_ttm_pit.parquet` (PIT quarterly balance sheets),
  fields: `ca` (current assets), `ta` (total assets), `equity` (stockholders' equity),
  `shares` (diluted shares). Loaded via `ensure_cache` at import with a loud-failure
  fallback path.
- **NCAV definition:** `NCAV = currentAssets − (totalAssets − equity)` (total liabilities
  = total assets − stockholders' equity); `NCAVPS = NCAV / shares`.
- **PIT discipline:** at December formation date T, fundamentals are the **latest quarterly
  balance sheet with `acceptedDate <= T`**, reindexed to month-ends; price is T's close.
  Membership via `members_on(universe, T)`.
- `DATA_SOURCES` for the runner: yahoo/fmp/fred all empty; parquet lists the three
  self-loaded files. **Nothing comes from the common price panel.**

## 4. Signal computation (per formation date T — December only)

Rebalance dates: Decembers `T` with `T >= months[12]` (≥13 months of panel history);
for `sp600` additionally `T >= 2020-12-31`.

For each December T:

1. `members` = PIT index members on T that exist in both the closes panel and the
   fundamentals panel.
2. `ncavps = (ca − (ta − equity)) / shares` at T; keep rows with finite values,
   `ncavps > 0`, `shares > 0`, finite positive price.
3. **Qualifiers:** `price(T) < thresh × ncavps`.
4. Rank qualifiers by **P/NCAV ascending** (cheapest first); take up to `MAX_NAMES = 50`.
5. **Equal-weight** the picks: `w = 1/N`. Empty qualifier set → all-zero row (cash).

`_coverage[T] = (n_members_screened, n_qualifiers)` is recorded for diagnostics.

## 5. Portfolio construction

- `B_m` is annual (December) × all-panel-tickers; qualifier rows hold `1/N`, else 0.
- The **annual cohort rides all year** — no intra-year trading; the next December's
  formation fully replaces the book (next-open execution).
- **Weight invariant:** non-empty rows sum to exactly 1.0 (equal weights).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Qualifier cutoff | strict `price < thresh × ncavps` |
| >50 qualifiers | cheapest 50 by P/NCAV (`sort_values` ascending; pandas tie order) |
| NCAVPS validity | finite, `> 0`, `shares > 0`, finite positive price — all required |
| Empty set | all-zero row (cash at 0%, no T-bill yield) |

## 7. Warmup, validity, and start of track record

- No `min_history_months` set (`super().__init__()` → base default 0).
- Effective warmup: ≥13 months of OHLCV history (`months[12]`); `sp600` mode starts
  no earlier than December 2020. The binding constraint is fundamentals coverage
  (S&P 500 panel 2015+, S&P 600 panel 2019+).
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True` — the strategy
  **self-loads its own OHLCV + fundamentals panels** in `run(S)` and ignores the
  runner's price frame; the runner supplies only a minimal frame. The runner's
  trim-to-common-valid-period default is **moot** (the contract is effectively moot
  for self-loading strategies — stated explicitly per the spec requirements).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** annual, December formation only.
- **Signal → execution:** **next-open** — the December-T cohort is bought at the open
  of the first trading day after T (`trade_map` via `searchsorted(T, side="right")`),
  with **2 bps half-turnover cost** (`gamma = 0.0002`) applied to turnover at the open.
- **Overnight/intraday accounting:** the custom `_run_open` engine compounds overnight
  (close→open) and intraday (open→close) legs separately; positions evolve with price
  (`b_hat` renormalized by leg relatives); trades at the open pay the turnover cost.
- **Between signals:** the cohort is held all year (buy-and-hold within the cohort).
- **Empty formations trade to cash:** an all-zero December row enters
  `trade_map` like any other formation — the engine exits to cash at that
  next open (paying the exit turnover cost). Fixed Nov 17, 2026:
  `_run_open` previously skipped all-zero rows (`w.sum() > 0` guard), so
  `equity_net` held the stale basket through empty years while the
  runner's `B_d` path went to cash (verified divergence on the Oct 2026
  vintage: equity_net final 0.2528 vs runner-path 1.3201). Post-fix
  validation (netnet_sc, 2021-01-04 → 2026-10-09): 5.37% CAGR /
  −44.27% MaxDD, vs −21.24% / −89.69% pre-fix.
- The returned `AlgoResult` carries `res.execution = "open"`, `res.equity_net`
  (authoritative track record), and `res.daily_turnover`; `B_d`/`X_d` are
  month-end-ffill diagnostics.

## 9. Reference results (for validation, not for fitting)

Not recorded in the docstring — the docstring states the validation target is
Oppenheimer's 29.4%/yr (1970–1983) and that our window/universe differ completely, so
numeric match is not expected. **Do not quote own CAGR/Sharpe/MaxDD from the docstring;
re-run before quoting.** Per-mode results are written by `__main__` to
`data/netnet_validation_20261012.csv` (avg qualifiers, turnover, CAGR/Sharpe/MaxDD per mode).
Survivorship note: delisted ever-members missing from FMP history cannot be traded —
**CAGRs are UPPER BOUNDS**. Net-nets are rare in large caps — thin/empty qualifier sets
on the S&P 500 are an honest expected finding.

## 10. Known deviations from Graham/Oppenheimer

- **Quarterly PIT NCAV** (latest quarter with acceptedDate ≤ T) vs annual reports.
- **Cap 50 names** ranked by cheapest P/NCAV (Graham: "diversified group", ~30+ names;
  Oppenheimer held all qualifiers).
- **`netnet_half`** (1/2 threshold) is OUR variant, not Graham's.
- **Universe** is PIT S&P 500 / S&P 600 vs Graham's all-cap (mostly tiny) hunting ground —
  the `sc` mode is the closer match.
- Annual December formation with next-open execution (2 bps) vs the paper's annual
  holding assumptions.

## 11. Ambiguity flags (code is normative; say so)

1. **`_TICKERS` is defined but unused by the class:** the module-bottom
   `{"cash": None}` dict is documentation-only. The per-mode `MODE_PARAMS` dicts
   do carry `"tickers": {"cash": None}` but it is passed through `**kwargs` unused;
   `NetNet.__init__` takes `universe`, `thresh`, `gamma` directly from
   `MODE_PARAMS`. Builders must wire modes from `MODE_PARAMS`, not `_TICKERS`.
2. **`MODE_REGISTRY` built twice:** initialized as `{k: None ...}` before the class,
   reassigned to `{k: NetNet ...}` after. Follow the final assignment.
3. **Empty qualifier set → 0% cash return:** the code holds literal zero weights
   (no T-bill yield) in empty years. A builder adding a BIL yield would deviate.
4. **`main()` imports `_metrics` from `taa_common.metrics`** at module bottom —
   import-time side effects are nil, but the import must succeed for `__main__` runs.

## 12. Pseudocode

```
INPUT: self-loaded OHLCV (closes+opens) for the index panel; PIT quarterly fundamentals
for each December T (≥13m history; sp600: T ≥ 2020-12-31):
    members = PIT index members(T) ∩ OHLCV tickers ∩ fundamentals tickers
    ncavps = (currentAssets − (totalAssets − equity)) / shares   # latest acceptedDate ≤ T
    qual = members with finite ncavps>0, shares>0, price>0, and price < thresh × ncavps
    picks = 50 cheapest qualifiers by price/ncavps (equal-weight 1/N)
    emit w for T (0 row if no qualifiers)
trade at next open after T (a 0 row trades to cash); 2 bps half-turnover on open turnover
hold cohort all year; overnight+intraday compounding with price-drifted positions
```

## Quarantined modes (Oct 31, 2026)

netnet, netnet_half moved to `research/sandbox/sandbox_strategy_netnet.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
