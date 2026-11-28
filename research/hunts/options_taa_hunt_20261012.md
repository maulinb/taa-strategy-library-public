# Options-Based TAA Overlays & Option-Signal Strategies Hunt
**Date:** 2026-10-12 | **Agent:** options hunt subagent

## Objective
Find implementable options-based tactical rules MISSED by the library's 332
strategy files. Constraint: library backtests with ETF prices, not option
prices — overlays must use option-embedded ETFs or CBOE strategy index data.
No historical option-chain data available → anything needing chains is rejected.

## Coverage audit (pre-existing — do NOT rebuild)

| Area | File(s) | Verdict |
|---|---|---|
| VIX term-structure timing (backwardation→defensive) | strategy_vixterm.py (4 modes) | COVERED |
| Fassas & Hourvouliades (2019) backwardation-contrarian | strategy_vixbackward.py | COVERED |
| Backwardation re-entry overlay | strategy_vixbackreentry.py | COVERED |
| I-XTSM (OVX cross-asset TSMOM) | strategy_ixtsm.py | COVERED |
| Variance risk premium timing (BTZ 2009) | strategy_vrp.py | COVERED |
| HAA Gold + VRP early entry | strategy_haavrp.py | COVERED |
| Moreira-Muir (2017) vol-managed | strategy_volmanaged.py | COVERED |
| Vol-of-vol regime timing | strategy_volofvol.py | COVERED (original synthesis) |
| CPPI / TIPP / EPPI portfolio insurance | strategy_portfolioinsurance.py | COVERED |
| Put/call ratio (contrarian vote in canary) | strategy_sentiment_canary.py | PARTIAL — vote only, data/pcr.csv ENDS 2019-10-04 (CBOE paywalls post-2019 history) |
| CBOE 200-day canary filter study | ~/workspace/cboe-canary/ | RESEARCH ONLY — no strategy_ file wraps any CBOE strategy index |
| Options overlay playbook (CSPs, covered calls, put protection, credit spreads) | ~/workspace/options-overlay-playbook.md | RESEARCH ONLY — structures need option chains; NOT backtestable in this library |

**Gap confirmed:** NO strategy_ file replicates or uses ANY CBOE options strategy
index (BXM buy-write, PUT put-write, CLL collar, PPUT put protection, VXTH
tail hedge, CNDR condor, ...). This is the build target.

## Data availability checks

- CBOE CDN `https://cdn-api.cboe.com/api/global/us_indices/daily_prices/{T}_History.csv`
  works (no auth). Histories: PPUT/PUTY/CLLZ/BXMD 1986-06→2026-10-09;
  PUT 1991-03-04→; BXM 2002-03-22→; CLL 2008-08-26→; WPUT 2006-01-31→;
  BXY 1988-06-01→. (Full fetch results below.)
- ^VIX spot: data/vix_cache.csv (1990→). VIX3M: data/vix3m_cache.csv (2006-07-17→).
- taa_prices.csv has ^VIX/VIX3M/VIXM columns; SPY/TIP/BIL/SHY all present.

## Rejects (with reasons)

1. **Standalone put/call-ratio timing** — data/pcr.csv ends 2019-10-04; CBOE
   paywalls post-2019 history (DataShop). A live timing signal cannot be
   maintained → REJECT (data). Partial coverage remains via sentiment_canary vote.
2. **Skew-based allocation (CBOE SKEW)** — no published timing rule with
   specified thresholds found (literature links skew to tail risk; no tradable
   rule) → REJECT (no published rule).
3. **0DTE / gamma-exposure (GEX) / dealer-positioning timing** — no published
   mechanical TAA rule; requires intraday option chains → REJECT (data + no rule).
4. **Israelov & Nielsen (2015) risk-managed covered call** — requires
   option-implied decomposition of covered-call returns (needs option data);
   the implementable takeaway ("covered call ≈ low-beta equity") is a
   comparison, not a new strategy → REJECT (data).
5. **Systematic tail-hedge TIMING** ("buy puts when VIX spikes") — no published
   timing rule with demonstrated edge (playbook §3: protection must be bought
   before the event; no canonical timing paper) → REJECT (no published rule).
   Structural protection IS implementable → built as PPUT/VXTH sleeves instead.
6. **Bond buy-write ETF (TLTW-type)** — no such product exists → REJECT.
7. **Long-vol VRP harvesting via VXX/VIXM timing** — covered by
   strategy_vixterm.py vixterm_longvol → REJECT (duplicate).
8. **Bear call / bull put credit spreads (Regime A overlay)** — needs option
   chains for strikes/management → REJECT (data). No CBOE spread index exists.
9. **Target-outcome buffer indexes (SPRO/SPEN)** — FLEX-option mechanics;
   investable only via issuer ETFs with short histories; no backtestable index
   total-return need met by chains → REJECT (deferred; revisit if CBOE publishes
   longer history or ETF proxies added to price panel).

## Builds

### 1. strategy_cboe_optidx.py — CBOE Options Strategy Index Sleeves & TAA Overlays
- New cache: data/cboe_optidx_cache.csv via data/pull_cboe_optidx.py
  (registered in data/ensure_cache.py).
- Sleeve modes = CBOE-published index methodologies, replicated via official
  daily total-return history (no chains needed):
  optidx_bxm, optidx_bxmc (VIX-conditioned buy-write: full ATM call VIX≥20 /
  half VIX<20 — a PUBLISHED VIX-gated option rule), optidx_bxmd,
  optidx_put, optidx_wput, optidx_pput, optidx_collar (CLLZ zero-cost),
  optidx_vxth (tail hedge: SPX TR + 30-delta VIX calls), optidx_lovol
  (40% BXM + 60% VXTH), optidx_condor (CNDR iron condor), optidx_smile
  (put/call price-ratio flip rule).
- Overlay modes (TAA timing + option sleeves):
  optidx_haa_pput / optidx_haa_collar — Keller & Keuning (2023) HAA-Simple
  gate (TIP canary + SPY 13612U momentum; defensive leg = PPUT / CLLZ
  instead of cash/IEF — the overlay substitution is ours, labeled);
  optidx_vxth_gate — SPY normally, 100% VXTH when VIX > trailing-252d 80th
  pct (trigger ours, labeled).
- Validation targets: Maulin's measured figures in cboe-strategy-indexes.md
  (BXM 6.23%/-40.14% 2002→; BXMD 10.67%/-47.01% 1986→; PUT 9.35%/-37.09%
  1991→; WPUT 4.84%/-28.62%; CLLZ 8.14%/-47.22%; CLL 6.98%/-26.29%;
  PPUT 8.03%/-41.96%) + Bondarenko (2016) PUT 10.13% CAGR 1986–2015
  (our PUT starts 1991 — subset validation, window noted).

## Build log

### 2026-10-12 — strategy_cboe_optidx.py BUILT, VALIDATED, committed+pushed
- New cache `data/cboe_optidx_cache.csv` via `data/pull_cboe_optidx.py`
  (registered in `data/ensure_cache.py`): 17 CBOE strategy indexes, daily
  total-return history, 1986→2026-10-09 (PUT from 1991-03-04, BXM from
  2002-03-22, WPUT/VXTH/LOVOL from 2006, CLL from 2008-08-26).
- 19 modes, all smoke-tested (month-end signals, next-day execution via
  runner's B.shift(1); no weights before index inception / warmup).
- Bugs caught in testing: (1) sparse early PUT history (3,987 NaN days) —
  pct_change().fillna(1.0) was zeroing gap jumps, PUT CAGR printed 3.25%;
  fixed with ffill-before-pct_change → 9.35%. (2) taa_prices.csv carries
  weekend rows → dropped in standalone panel (were poisoning 252d rolling
  windows and diluting daily vol). (3) HAA overlay treated NaN canary
  momentum as defensive → now warmup-skipped per plotting rule.

Sleeve validation vs Maulin's independent CBOE scrape (cboe-strategy-indexes.md):
| mode | ours (→2026-10-12) | Maulin's scrape | verdict |
|---|---|---|---|
| optidx_bxm | 6.22%/-40.14% | 6.23%/-40.14% | MATCH |
| optidx_bxmc | 9.73%/-42.40% | 9.73%/-42.40% | MATCH |
| optidx_bxmd | 10.68%/-47.01% | 10.67%/-47.01% | MATCH |
| optidx_put | 9.35%/-37.09% | 9.35%/-37.09% | MATCH |
| optidx_wput | 4.84%/-28.62% | 4.84%/-28.62% | MATCH |
| optidx_pput | 8.02%/-41.96% | 8.03%/-41.96% | MATCH |
| optidx_collar (CLLZ) | 8.15%/-47.22% | 8.14%/-47.22% | MATCH |

Validation vs published studies:
- PUT 1991–2015 (our window): 9.76% vs SPY 8.95% (+0.8pp), MaxDD -37.09% vs
  -55.19% — consistent with Bondarenko (2016): PUT 10.13% vs 9.85% S&P 500
  (1986–2015), vol 10.16% vs 15.26%, MaxDD -32.7% vs -50.9%.
- BXMD 1988–2004: 13.90% vs SPY 10.76% (+3.1pp) — consistent with
  Ibbotson (2004)/Callan (2006) buy-write findings (BXM ≈ SPY return at ~2/3
  vol; 30-delta beats outright). NOTE: published figures are for BXM, ours
  is BXMD (30-delta) — labeled as such.

Overlay results (2004-12-31→2026-10-12, same window):
- HAA-Simple/SPY/BIL diagnostic: 10.55%/0.94/-18.99%
- optidx_haa_pput: 10.95%/0.74/-40.44% (defensive 33% of days)
- optidx_haa_collar: 10.57%/0.64/-48.27%
- VERDICT: swapping the option sleeve into HAA's defensive leg adds +0.4pp
  CAGR (PPUT) / nothing (CLLZ) but destroys the defensive leg's purpose:
  MaxDD -19% → -40%/-48%, Sharpe 0.94 → 0.74/0.64. The option sleeves keep
  equity beta; the defensive leg exists to avoid drawdowns. Documented as a
  weak overlay (honest negative), consistent with the playbook's warning.
- optidx_vxth_gate: 14.22%/0.82/-44.36% (2006-03-31→); in VXTH 19.9% of days;
  2020 +119.7% (month-end gate caught VXTH's Mar-Apr vol-spike convexity:
  VXTH +49% in Mar 2020, +112% full year — verified against raw index).
  Caveat: 2022 -26.8% (gate never triggers in grinding bears — it's just SPY).

Standouts among sleeves: optidx_smile 8.40%/0.77/-31.63% (best Sharpe of the
premium sleeves); optidx_condor 5.38%/0.68/-19.82% (shallowest drawdown);
optidx_butterfly 3.65%/0.33/-54.92% kept as documented negative.
Tradability caveat (in docstring + map): sleeves replicate CBOE INDEXES;
live implementation needs an ETF proxy (no VXTH/PPUT/CLLZ ETFs exist;
PUTW→PUTW ETF, buy-write→QYLD/XYLD are the closest listed proxies).

Files: strategy_cboe_optidx.py (19 modes), data/pull_cboe_optidx.py,
data/cboe_optidx_cache.csv, data/cboe_optidx_validation.csv,
data/ensure_cache.py (registry line), data/paper_algorithm_map.csv (+19 rows),
docs/PAPER_ALGORITHM_MAP.md (regenerated).
