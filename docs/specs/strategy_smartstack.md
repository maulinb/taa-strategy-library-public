# Algorithm Strat: SmartStack — BestFolio (blog, 2026-04-10; updated 2026-10-18) (smartstack)

Source: BestFolio blog, "How to Add Gold and Managed Futures Without Giving Up Your Equity Upside" (the SmartStack(TM) return-stacking overlay engine).
URL: https://bestfolio.app/blog/smartstack-return-stacking-without-giving-up-equity
Published 2026-04-10; updated 2026-10-18 (backtest cards rerun Oct 15, 2026; managed-futures history pre-KMLM switched to the BTOP 50 index with DBMF from 2019). Page captured 2026-10-21 into `docs/literature/web/bestfolio-smartstack/`.
Inspiration cited by the article: Quantica Capital (Zurich), Mar 2026 research note "If You Can't Beat It, Stack It: How Portable Alpha Overlays May Enhance Equity Returns" (stacking gold + managed futures on the S&P 500 added ~+5.2%/yr and ~+1.7%/yr respectively over ten years).
Build: `strategy_smartstack.py` (promoted 2026-11-11). The sandbox copy (`research/sandbox/sandbox_strategy_smartstack.py`) is kept for provenance.
Status: PROMOTED. LABELED RECONSTRUCTION of a practitioner source. The article publishes the exact 5-step overlay ladder and the four card numbers, but NOT the base strategies' exact ticker universes, so the four base strategies are our labeled reconstructions of BestFolio's HAA, VAA-G4, ADM and Composite Momentum variants.
Verdict: PARTIAL. **Overlay engine validated; 3-of-4 delta patterns match.** Stacking adds +1.06pp / +1.11pp / +1.52pp CAGR on the HAA / ADM / Composite Momentum recons (published +2.0pp / +0.2pp / +3.7pp) at the cost of deeper MaxDD on HAA and CompMom. The VAA-G4 delta DIVERGES (ours −2.10pp vs published +2.7pp) for the documented base-recon reason below — a known discrepancy, not an overlay bug. Absolute levels are not comparable (unpublished base universes); compare DELTAS.

## Universe

Base universes are per-mode (ticker roles live in each `MODE_REGISTRY` entry; the engine reads config, never literals). The overlay legs are shared:

| Role | Ticker / chain | Notes |
|---|---|---|
| gold | GLD (pre-2004-11: GC=F futures, labeled) | Freed capital + synthetic-overlay funding, 50% share |
| managed futures | KMLM <- DBMF <- RYMFX (labeled BTOP50 substitute) | Freed capital + synthetic-overlay funding, 50% share |
| return-stacked bond+MF | RSBT (pre-2023-02: 50% LQD + 50% MF chain, labeled) | Step-1 leg for LQD |
| 3x equity/bond | UPRO (SPY), TQQQ (QQQ), TMF (TLT); pre-inception: underlying daily return x3, compounded monthly (labeled) | Step-2 legs, held at 1/3 weight |
| 2x real estate / developed | URE (VNQ), EFO (VEA); pre-inception: underlying daily return x2, compounded monthly (labeled) | Step-3 legs, held at 1/2 weight |
| cash passthrough | BIL, SHY | Step-5: passes through unchanged, no overlay |

No shorts, ever. Gross exposure exceeds 100% by design (stacking): a fully synthetic-overlaid month runs at 200% gross (base 100% + MF overlay 100%).

## Data

- Shared panel `data/taa_prices.csv` (daily adjusted closes) for every ticker except URE/EFO.
- `data/smartstack_ure_efo_daily.csv` via `ensure_cache` (registered in `data/ensure_cache.py`; builder `data/pull_smartstack_ure_efo.py`). URE/EFO real daily closes; pre-inception months use the labeled 2x proxies.
- Monthly closes are month-end lasts of the daily panel; monthly returns are simple percentage changes. Leveraged-ETF proxies are built from DAILY underlying returns (x multiple, compounded to month-end) so volatility decay is captured; expense ratios are ignored (labeled).
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored. `run()` self-loads the full daily panel, derives the full monthly panel, and computes every signal on that full panel; the track record then starts at the first month where the base has a signal AND the gold/MF chains have returns (compute-then-trim: the trim is the validity gate inside `run()`, not a panel trim — trimming the panel first would shift the start). `Algo.prepare_panel` is never applied to the engine's data because `run()` ignores its argument.
- Costs: 0 bps. Sharpe reported vs zero; the article's cards measure Sharpe above cash.

## Signals (monthly, month-end closes)

All base signals are computed at the month-end close (decision date `t`) and held during month `t+1`. The ladder is then applied to the base month's allocation.

### The 5-step overlay ladder (applied to each base holding, weight `w`)

| Step | Condition | Replacement | Freed capital |
|---|---|---|---|
| 1 | Return-stacked ETF exists | LQD -> RSBT, same weight `w` | none |
| 2 | 3x leveraged ETF exists | SPY -> UPRO, QQQ -> TQQQ, TLT -> TMF, each at `w`/3 | `2w`/3 |
| 3 | 2x leveraged ETF exists | VNQ -> URE, VEA -> EFO, each at `w`/2 | `w`/2 |
| 4 | No leveraged equivalent (DBC, AGG, BND, and by labeled extension EFA, EEM, IWM, VWO, SCZ, TIP, IEF, GLD) | Keep base position at full weight `w` AND add a managed-futures overlay of `w` | none (gross exposure rises) |
| 5 | Cash (BIL, SHY) | Passes through unchanged at `w` | none |

Every unit of capital freed by steps 2–3 is split 50/50 into GLD (gold) and KMLM (managed futures). Weights may sum above 1.0 — that is the point of stacking.

### Base strategy rules (labeled reconstructions; the article does not publish exact universes)

**HAA — ETF G9/T4 recon (`smartstack_haa`).** Offensive SPY/QQQ/IWM/VEA/VWO/VNQ/DBC/IEF/TLT; TIP canary scored, not held; defensive best-of BIL/IEF. Momentum = 13612U (mean of 1/3/6/12-month returns). If the TIP canary's 13612U ≤ 0, hold the defensive leg with the best 13612U (if > 0, else BIL) at 100%; otherwise hold the top-4 offensive names by 13612U at 25% each.

**HAA ext (`smartstack_haa_ext`).** Same HAA G9/T4 recon with VEA→EFA only, BIL kept (defensive-extension program, Nov 24, 2026). EFA has no leveraged equivalent in the ladder, so it takes the step-4 synthetic MF overlay instead of VEA's 2x-at-1/2 (EFO) treatment. Window from Feb 2007 — the honest limit for this mode: the MF overlay chain (RYMFX first return Mar 2007) has no earlier history, and the BIL→VFISX variant crashes (`KeyError: 'BIL'`) and was not attempted.

**VAA-G4 recon (`smartstack_vaag4`).** Offensive SPY/VEA/VWO/AGG; defensive bonds SHY/IEF/LQD. Momentum = 13612W (12·r1 + 4·r3 + 2·r6 + r12). Breadth B = 4: if all 4 offensive names have 13612W ≤ 0, hold 100% of the best defensive bond by 13612W; otherwise hold the top-1 offensive name at 100%.

**ADM — Accelerating Dual Momentum recon (`smartstack_adm`).** Risky SPY vs SCZ by average 1/3/6-month momentum; the winner is held at 100% if its score > 0, else the best 1-month performer of TLT/TIP at 100%.

**Composite Momentum recon (`smartstack_compmom`).** Funds SPY/QQQ/EFA/EEM/VNQ/GLD/TLT/IEF; SPY 200-day-SMA gate. If SPY's month-end close is above its 200-day SMA, hold the top-4 funds by 8-month momentum at 25% each; otherwise hold 60% IEF + 40% GLD.

### Monthly return

At decision month-end `t`, with next-month leg returns `r[t+1]`:

```r_stack[t+1] = sum over stacked legs (B_stack[t] * r[t+1])```

where `B_stack[t]` is the ladder output for the base decision at `t` and `r` is the chain return for ladder legs (GOLD, MF, RSBT, UPRO, TQQQ, TMF, URE, EFO) or the month-end-close return for passthrough tickers. No zero-filling through the warmup: a month is skipped unless the base has a signal and the gold/MF chains have returns.

## Portfolio construction

- Decision at month-end `t` is held during month `t+1` (monthly rebalance, decision-date aligned — Convention A: no inner shift on B; the runner applies the single execution lag).
- Stacked weights sum to 1.0–2.0 depending on how much of the base maps to step 4 (synthetic overlay) vs steps 2–3 (capital-freeing) vs step 5 (cash passthrough).
- The valid return window starts at the first month where the PRIOR month's base signal exists and the current month's gold/MF chain returns exist. The gate shifts the base-signal mask by one month to match return timing; the month before the window is carried as the B/X leading row (see Runner encoding).

## Modes (one row per mode; modes are never collapsed)

| Mode | Base | Window (first → last) | n |
|---|---|---|---|
| `smartstack_haa` | HAA G9/T4 recon | Jul 2008 → Nov 2026 | 221m |
| `smartstack_haa_ext` | HAA G9/T4 recon (EFA proxy) | Feb 2007 → Nov 2026 | 238m |
| `smartstack_vaag4` | VAA-G4 recon | Jul 2008 → Nov 2026 | 221m |
| `smartstack_adm` | ADM recon | Jun 2008 → Nov 2026 | 222m |
| `smartstack_compmom` | Composite Momentum recon | Mar 2007 → Nov 2026 | 237m |

### Per-mode parameter tables

**`smartstack_haa`** — base `haa_g9`

| Parameter | Value |
|---|---|
| Offensive universe | SPY, QQQ, IWM, VEA, VWO, VNQ, DBC, IEF, TLT |
| Canary (scored, not held) | TIP |
| Defensive universe | BIL, IEF (best 13612U if > 0, else BIL) |
| Momentum | 13612U = mean of 1/3/6/12m returns |
| Top-N (risk-on) | 4, equal weight |
| Defensive trigger | TIP 13612U ≤ 0 → 100% defensive |
| Gold / MF overlay legs | GLD / KMLM |

**`smartstack_haa_ext`** — base `haa_g9`, VEA→EFA only (BIL kept)

| Parameter | Value |
|---|---|
| Offensive universe | SPY, QQQ, IWM, EFA, VWO, VNQ, DBC, IEF, TLT |
| Canary (scored, not held) | TIP |
| Defensive universe | BIL, IEF (best 13612U if > 0, else BIL) |
| Momentum | 13612U = mean of 1/3/6/12m returns |
| Top-N (risk-on) | 4, equal weight |
| Defensive trigger | TIP 13612U ≤ 0 → 100% defensive |
| Ladder note | EFA has no leveraged equivalent → step-4 synthetic MF overlay (keep full weight + add MF on top), instead of VEA's 2x-at-1/2 (EFO) |
| Gold / MF overlay legs | GLD / KMLM |
| Honest limit | Feb 2007 — MF chain (RYMFX) has no earlier history; BIL→VFISX variant crashes (`KeyError: 'BIL'`), not attempted |

**`smartstack_vaag4`** — base `vaa_g4`

| Parameter | Value |
|---|---|
| Offensive universe | SPY, VEA, VWO, AGG |
| Defensive bonds | SHY, IEF, LQD (best 13612W) |
| Momentum | 13612W = 12·r1 + 4·r3 + 2·r6 + r12 |
| Breadth B | 4 (all 4 offensive ≤ 0 → 100% best defensive bond) |
| Risk-on holding | Top-1 offensive, 100% |
| Gold / MF overlay legs | GLD / KMLM |

**`smartstack_adm`** — base `adm`

| Parameter | Value |
|---|---|
| Risky pair | SPY vs SCZ |
| Defensive pair | TLT, TIP (best 1m) |
| Momentum | Mean of 1/3/6m returns |
| Risk-on rule | Winner held 100% if score > 0 |
| Defensive rule | Best 1m of TLT/TIP, 100% |
| Gold / MF overlay legs | GLD / KMLM |

**`smartstack_compmom`** — base `compmom`

| Parameter | Value |
|---|---|
| Fund universe | SPY, QQQ, EFA, EEM, VNQ, GLD, TLT, IEF |
| Momentum | 8-month return |
| Top-N (gate on) | 4, equal weight |
| Gate | SPY close vs 200-day SMA (daily) |
| Gate-off allocation | 60% IEF + 40% GLD |
| Gold / MF overlay legs | GLD / KMLM |

## Runner encoding

The library runner recomputes returns from B/X with no per-month cost term, so `run()` returns an `AlgoResult` with the FULL stacked B/X (not the synthetic single-column encoding): B is the stacked weight frame (ladder legs + passthrough tickers) and X is 1 + each stacked leg's monthly return. A leading row at the month-end before the valid window carries the real prior-month weights, so the runner's `B.shift(1)` at the first valid month uses them (prometheus/trinitypub precedent — without it the runner would drop a nonzero first month; Composite Momentum's first stacked month is −0.41%, so the leading row is load-bearing there). X is filled to 1.0 (flat) wherever a leg return is missing; a missing leg contributes 0 either way (skipna in the runner, fillna(0) in the standalone series), so the fill changes no return and only keeps X fully finite. Verified at promotion for all four modes: returns rebuilt from B/X match `port_ret` to 0.00e+00 and final equities are identical (HAA 10.2802, VAA-G4 3.2584, ADM 12.8268, CompMom 3.9916). The real per-leg stacked weights are `res.B` itself; `res.B_base`, `res.B_stack`, `res.equity_base`, `res.equity_stack`, `res.port_ret`, and `res.base_port_ret` are also attached. Runner tax stats for these modes are computed on stacked (gross > 1.0) weights and need care in interpretation.

## Validation (2026-11-11, 0 bps, Sharpe vs zero; cached data through Nov 2026)

Article cards are full-history, ~Oct 18 2026 (Sharpe measured above cash there). Our bases are labeled reconstructions, so compare DELTAS, not absolute levels.

| Mode | Base (ours) CAGR / Sharpe / MaxDD | Stack (ours) CAGR / Sharpe / MaxDD | dCAGR ours vs publ | dSharpe ours vs publ |
|---|---|---|---|---|
| `smartstack_haa` | 12.43% / 1.22 / −10.82% | 13.49% / 1.02 / −15.93% | +1.06pp vs +2.0pp | −0.21 vs −0.05 |
| `smartstack_vaag4` | 8.72% / 0.70 / −24.90% | 6.62% / 0.48 / −31.92% | −2.10pp vs +2.7pp — DIVERGES | −0.22 vs +0.01 |
| `smartstack_adm` | 13.68% / 0.97 / −24.83% | 14.79% / 0.87 / −24.05% | +1.11pp vs +0.2pp | −0.10 vs −0.03 |
| `smartstack_compmom` | 5.74% / 0.66 / −19.57% | 7.26% / 0.60 / −27.07% | +1.52pp vs +3.7pp | −0.06 vs −0.04 |

- Prior smoke 2026-10-21 (window through Oct 2026): HAA dCAGR +1.25pp; VAA-G4 −1.62pp; ADM +1.36pp; CompMom +1.87pp with dSharpe −0.04 EXACT. The Nov 11 re-run extends the window one month (through Nov 2026) and moves each delta by ≤0.5pp; the verdict is unchanged.
- 2022 calendar year (observed, this build): the stack BEAT its base in all four modes — HAA +9.22% vs +2.52%, VAA-G4 −12.98% vs −16.75%, ADM −18.18% vs −23.07%, CompMom +14.18% vs −9.49%. The MF trend leg carried the rate-shock year even where the base was not defensive.
- Ladder mechanics unit-checked (SPY 100% → UPRO 1/3 + GLD 1/3 + MF 1/3; DBC 50% / BIL 50% → DBC .5 + MF overlay .5 + BIL .5 passthrough; LQD → RSBT same weight).
- Extended proxy mode `smartstack_haa_ext` (Nov 24, 2026, Nov-23 panel): stack 13.58% / 0.95 / −15.92% runner-path (2007-02-28 → 2026-11-30); unstacked proxy base 11.92% / 1.16 / −10.76% standalone monthly. Overlap cost nil (13.22% vs 13.22% on the Jul-2008 window). Feb 2007 is the honest limit (MF chain).

### KNOWN DISCREPANCY — VAA-G4 delta (not a code bug; do not "fix" the overlay to chase it)

Our Keller-faithful VAA-G4 recon holds 100% AGG (top-1 offensive) through 2008–2009, so the step-4 synthetic MF overlay runs at full intensity through the crisis and the stack LOSES 2.10pp CAGR vs its base (6.62% vs 8.72%), while the article's VAA-G4 card GAINS 2.7pp (18.7% vs 16.0%) because BestFolio's VAA-G4 goes fully defensive in 2008/2022 ("sidestepped 2008 and 2022 almost entirely"), idling the overlay. The divergence is a base-recon difference (their defensive rule is unpublished), not an overlay-engine defect: the same engine adds +1.06pp / +1.11pp / +1.52pp on the other three bases.

### Drawdown anatomy (observed, this build — monthly data)

- HAA stack worst: peak Jan 2015 → trough Aug 2015, −15.93%, recovery Dec 2017. Base worst over the same era is far shallower (Dec 2008 → Feb 2009, −10.82%, recovery May 2009). Mechanism [inferred]: the 2015–2016 choppy, trendless market is the leverage-tax regime — stacked 3x legs decay while the MF overlay whipsaws, and the three-year recovery is the cost of the extra gross exposure compounding through two flat years. Lesson: the overlay's worst episode is not a crash but a grind.
- VAA-G4 stack worst: peak Jan 2015 → trough Nov 2016, −31.92%, recovery Jan 2018 (base worst: Jan 2018 → Mar 2020, −24.90%, recovery Dec 2020). Mechanism [inferred, same as the known discrepancy]: the AGG holding through 2015–2016 runs the MF overlay at full intensity through a bond/macro chop, so the stack's drawdown is both deeper and longer than its base's. Lesson: step-4 synthetic overlays on a bond sleeve are the most expensive stacking when the base is not defensive.
- ADM stack worst: peak Mar 2022 → trough Dec 2022, −24.05%, recovery Jun 2025 (base worst: Dec 2021 → Sep 2022, −24.83%, recovery Sep 2024). The stack's drawdown is marginally SHALLOWER than its base's here — the one mode where stacking did not deepen the worst episode — but its recovery is nine months longer. Lesson: in a joint stock/bond decline the overlay dampens the trough slightly (MF trend) yet the extra gross exposure stretches the climb back.
- CompMom stack worst: peak Aug 2011 → trough Nov 2016, −27.07%, recovery Aug 2019 (base worst: Jul 2020 → Oct 2022, −19.57%, recovery Aug 2024). Mechanism [inferred]: the 2011–2016 episode is the article's "leverage tax" in miniature — repeated 3x-ETF decay through the post-GFC chop, with the MF overlay unable to offset. The article's own card puts this mode's stack MaxDD at −36.4% (vs −20.3% standard), the same story at larger scale; monthly sampling understates intra-month 3x-ETF drawdowns, so ours (−27.07%) is a lower bound. Lesson: CompMom is the mode where stacking costs the most drawdown per point of added CAGR.
- 2008 GFC [reported by source; to verify in our run]: the article notes the overlay deepens the base's drawdown in the crash leg (stacked equity exposure falls ~3x the daily move while gold/MF overlays only partially offset). In our build the GFC is NOT any mode's worst stack episode — the 2015–2016 grind is — which is consistent with the bases being defensive-or-flat through much of 2008–2009 on these recons.
- Mar 2020 V-reversal [inferred; article cites 2025 as the analogous MF whipsaw]: managed futures whipsawed by the sharp reversal; gold spiked then faded.

## Labeled builder choices (article leaves these open — recorded as deviations, not source rules)

- (D1) Base strategies are reconstructions: HAA = ETF G9/T4 (SPY, QQQ, IWM, VEA, VWO, VNQ, DBC, IEF, TLT; top-4 by 13612U; TIP canary scored not held; defensive best-of BIL/IEF); VAA-G4 = G4/T1 (offensive SPY/VEA/VWO/AGG, top-1 by 13612W, breadth B=4 → 100% best defensive bond SHY/IEF/LQD by 13612W); ADM = Accelerating Dual Momentum (SPY vs SCZ by avg 1/3/6m momentum, winner if >0 else best 1m of TLT/TIP); Composite Momentum = BestFolio's own published rule (top-4 by 8m momentum of SPY/QQQ/EFA/EEM/VNQ/GLD/TLT/IEF, SPY 200d-SMA gate → 60% IEF + 40% GLD), matching `strategy_compositemomentum.py`'s `composite_standard` mode.
- (D2) BTOP 50 index history is not freely downloadable, so the pre-KMLM managed-futures chain is: KMLM (2020-12+) <- DBMF (2019-05+) <- RYMFX (Rydex Managed Futures Strategy Fund, 2007-02+, monthly std ~2.6% — CTA-like; labeled BTOP50 substitute). Same substitution the repo's grdg sandbox builder documents for its pre-2019 DBMF sleeve (`data/pull_grdg_inputs.py`).
- (D3) RSBT starts 2023-02; pre-inception we use a labeled substitute: 50% LQD + 50% managed-futures chain (captures RSBT's bonds+MF semantics).
- (D4) Leveraged ETFs pre-inception use labeled underlying-x-multiple proxies resampled from DAILY returns (captures volatility decay, ignores expense ratios): 3x SPY/QQQ/TLT, 2x VNQ/VEA. URE/EFO real data comes from `data/smartstack_ure_efo_daily.csv` (builder registered in `data/ensure_cache.py`).
- (D5) Gold pre-GLD (2004-11) uses GC=F futures (labeled).
- (D6) Sharpe reported vs zero; the article's current cards measure Sharpe above cash.

## Reproducibility checklist (for the independent reviewer)

1. Run `python3 strategy_smartstack.py` → HAA base 12.43%/1.22/−10.82% vs stack 13.49%/1.02/−15.93%; VAA-G4 base 8.72%/0.70/−24.90% vs stack 6.62%/0.48/−31.92%; ADM base 13.68%/0.97/−24.83% vs stack 14.79%/0.87/−24.05%; CompMom base 5.74%/0.66/−19.57% vs stack 7.26%/0.60/−27.07%; AlgoResult final must equal standalone final for every mode.
2. Rebuild returns from each mode's B/X with `(B.shift(1) * (X − 1)).sum(axis=1)` → matches `port_ret` to 0.00e+00 on the common index (one extra leading row at the month-end before the valid window is intentional; it carries the real prior-month weights).
3. Cross-check the ladder on a single month: a 100% SPY base month must produce UPRO 1/3 + GLD 1/3 + MF 1/3; a 50% DBC / 50% BIL base month must produce DBC .5 + MF overlay .5 + BIL .5 passthrough.
4. Confirm the VAA-G4 divergence is the base recon, not the overlay: the same engine adds CAGR on the other three bases, and the VAA-G4 base holds 100% AGG through 2008–2009 in the recon.
