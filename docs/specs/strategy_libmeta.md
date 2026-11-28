# Implementation Spec — Library Meta-Picker (Thompson Sampling / Hedge over library strategies)

**File:** `strategy_libmeta.py` (class `LibraryMeta`)
**Source:** Meta-learner (2026), "Thompson Sampling over library strategies"
(Zhu et al. 2019 for Thompson Sampling; Helmbold et al. 1998 for Hedge) —
https://arxiv.org/abs/1911.05309.
**Replication status:** verified replication (per the file docstring; the
concept is the builder's own ensemble design, validated on the library).
**Spec scope:** the two modes in `MODE_PARAMS`. This is the "pick from what
I have" meta-strategy Maulin asked for.

## 1. Modes

| Mode | Bandit algorithm | Description |
|---|---|---|
| `libmeta_thompson` | Thompson Sampling (Beta posteriors) | Samples allocation weights from per-strategy Beta posteriors; posteriors updated from trailing-6m Sharpe vs the median |
| `libmeta_hedge` | Hedge / exponential-gradient (`eta = 0.5`) | Multiplicative weights on clipped relative returns |

Both allocate monthly across the same 8 representative strategies (§2).

## 2. Universe (exact tickers and roles)

**Ticker-role convention deviation:** `MODE_REGISTRY = {k: LibraryMeta for
k in MODE_PARAMS}` — entries map mode → **class**, with NO `"tickers"` dict.
The class carries a fixed 27-ticker list (the union needed by the 8 member
strategies):

`SPY, IEF, BIL, GLD, TLT, QQQ, SH, VWO, VEA, VTI, BND, SHY, DBC, VNQ, TIP,
AOR, VFINX, NAESX, FDIVX, VEIEX, VGSIX, VUSTX, VWEHX, VBMFX, PCRIX, VFITX,
VFISX`

(Fixed Oct 2026: expanded from 9 to cover every member's universe — the
4 volretro/metalearner members previously silently failed and the
"8-member" ensemble ran only 4.)

**The 8 representative member strategies** (`REPRESENTATIVE_STRATEGIES`;
each a `(module, mode, label)` triple — chosen for style diversity and
proven performance; fixed Oct 2026 after 3 missing modules and 2 wrong mode
names were found):

| Module | Mode | Label |
|---|---|---|
| `strategy_volretro` | `faa_fixed` | FAA Fixed |
| `strategy_volretro` | `haa_simple_fixed` | HAA Simple |
| `strategy_volretro` | `daa_fixed` | DAA |
| `strategy_volmanaged` | `voltarget_25` | VolTarget 25% |
| `strategy_adaptive` | `adapt_lookback` | Adapt Lookback |
| `strategy_goldhaven` | `goldhaven_5_1` | Gold Haven |
| `strategy_dmbear` | `dm_bear_dynamic` | DM Bear |
| `strategy_metalearner` | `meta_hedge` | Meta Hedge |

Each member is imported, constructed via its `from_registry`, run on the
shared price panel via `run_daily_direct`, and converted to **monthly**
returns. A member that raises is skipped with a printed warning (so the
ensemble width can shrink — monitor the "Got N strategies" print).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 27 tickers, taken from the
  runner's panel (`prices_daily[[tickers present]].dropna(how="all")`).
  Members run on this shared panel (A3: avoids re-download).
- **Signal calendar:** monthly. Member returns are aggregated to monthly via
  `month_end(..., "prod") - 1`; the bandit allocates once per month.
- **Thompson RNG is seeded** (`np.random.RandomState(42)`, local — the
  global stream is untouched); runs are reproducible.

## 4. Signal computation (per month t)

Let `r_strat(t)` = the 8 members' monthly returns, `w(t)` = current
allocation (initialized 1/8 each).

1. Record `weights_hist[t] = w(t)`; portfolio monthly return
   `r_port(t) = w(t) · r_strat(t)`.
2. **Hedge:** `rel = clip(r_strat / (|r_port| + 1e-12), −2, 2)`
   (zeros if `|r_port| < 1e-12`); `w ← w·exp(eta·rel)`, renormalized.
   `eta = 0.5`.
3. **Thompson:** draw `theta_i ~ Beta(alpha_i, beta_i)`; `w ∝ exp(5·theta)`
   (softmax with temperature 1/5). After the first 6 months, update
   posteriors from the trailing-6-month Sharpe of each member: members at
   or above the median Sharpe get `alpha += 1`, the rest get `beta += 1`.

## 5. Position sizing

Fully invested every month: `Σ w_i = 1` across the member strategies. The
result frame uses a **synthetic single column named "META"** holding the
meta portfolio — this is meta-returns, NOT Meta Platforms (the stock);
flagged in the code (A4) so nobody mistakes it for the ticker. `B_meta` is
100% "META" every day.

**Daily attribution (fixed Oct 2026 — CRITICAL):** each month's meta return
is attributed to that month's own trading days via geometric day-split:
`r_daily = (1 + r_month)^(1/n_days) − 1`, so the month compounds exactly
once. The old code ffill'd the full monthly return onto every day —
compounding monthly returns daily (e.g. 0.5%/mo became ~11%/mo). **Daily
vol/Sharpe from the daily series are therefore ~4.6× inflated — quote the
monthly-based stats only.**

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Thompson posterior update | Members at/above median trailing-6m Sharpe → alpha+1; below → beta+1 (ties go up) |
| Hedge relative-return clip | Clipped to [−2, 2] |
| Failed member strategy | Skipped with warning; ensemble runs on the survivors |
| Empty panel | `run()` strips via `strip_until_all_tickers_valid` first |

## 7. Warmup, validity, and start of track record

- Members each apply their own warmup on the shared (stripped) panel; the
  meta series starts where the members' monthly returns jointly begin
  (`.dropna()` on the member-return frame). The 8-member revalidation window
  is 2011-02-28 → (bound by the slowest member).
- The Thompson posterior needs 6 months before its first update.
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel` — the runner's default contract applies. `run()`
  re-strips via `strip_until_all_tickers_valid`, and each member strategy
  runs `run_daily_direct` on that stripped panel with its own internal
  warmup. Member signals therefore cannot be corrupted by the pre-trim in
  the PAA sense (no member computes a rolling indicator on history it then
  discards), though the track-record start moves with the trim date.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — the bandit re-allocates across members
  once per month.
- **Signal → execution:** the meta return for month t is the dot product of
  the month-t allocation with the members' month-t returns; daily
  attribution (geometric split, §5) means the monthly return lands on the
  month's own trading days. No additional execution shift beyond the
  runner's standard handling.

## 9. Costs

No explicit cost model. Results are gross of transaction costs and fees.

## 10. Worked example

Month t: member monthly returns FAA +0.8%, HAA +0.5%, DAA +0.2%,
VolTarget +1.5%, Adapt +0.9%, GoldHaven −0.3%, DMBear +0.1%, MetaHedge +0.6%.
Thompson posteriors sample thetas; softmax(5·theta) yields e.g. weights
[0.10, 0.09, 0.07, 0.22, 0.16, 0.05, 0.06, 0.25] → meta month return ≈
+0.72%. That +0.72% is split geometrically across the month's trading days.
Trailing-6m Sharpes vs median update the Beta posteriors for next month.

## 11. Reference results (for validation, not for fitting)

8-member revalidation, **Oct 10, 2026** (SUPERSEDES the older 2-strategy-blend
figures 11.52%/1.13 and 11.74%/1.11, which predated the Oct 2026 REFS fix
that got all 8 members loading). Window 2011-02-28 → 2026-10-09 (15.7y),
monthly rebalance, stats from **monthly** meta returns:

- `libmeta_thompson`: **12.87% CAGR / 1.123 Sharpe / −18.33% MaxDD** /
  11.36% vol. Beats the old blend on CAGR (+1.4pp); diversifies across 8
  members (best single member Sharpe was Adapt Lookback at 1.124).
- `libmeta_hedge`: **21.49% CAGR / 0.949 Sharpe / −29.78% MaxDD** / 23.49%
  vol. Concentrates ~84% in VolTarget 25% (the return leader at
  24.96%/1.039) — the hedge algorithm chased the winner and added nothing
  vs holding it outright.

Member window stats (same window): VolTarget25% 24.96/1.039/−29.78,
MetaHedge 14.59/0.989/−23.93, AdaptLookback 12.19/1.124/−12.48, GoldHaven
12.91/0.987/−32.92, HAASimple 10.13/0.928/−19.45, DMBear 10.38/0.894/−20.87,
FAAFixed 5.11/0.801/−8.41, DAA 3.88/0.714/−14.10.

**Staleness note:** the Oct 10 figures predate the Oct 18 panel-contract
resolution; §7 argues the construction is unaffected (members carry their
own warmups), but they were produced by a standalone revalidation, not the
current runner path — re-run before quoting.

## 12. Known deviations from the source

1. **8 representatives, not 236** — computational (A1).
2. **Monthly rebalance** via the bandit (A2) — the cadence is the builder's.
3. **Shared price panel** for all members (A3).
4. **Synthetic "META" result column** (A4) — cosmetic; flagged to avoid
   confusion with Meta Platforms.
5. **Seeded Thompson RNG** (RandomState 42) — reproducibility choice.

## 13. Pseudocode

```
INPUT: daily adjusted closes P for the 27 tickers
S = strip leading rows until all 27 tickers non-NaN
for each (module, mode, label) in REPRESENTATIVE_STRATEGIES:
    algo = module.from_registry(mode); res = algo.run_daily_direct(S)
    member_monthly[label] = month_end(product of (res.B·(res.X-1)) ) - 1
R = member monthly returns, dropna
w = 1/8 each; alpha = beta = ones(8); rng = RandomState(42)
for t in months:
    record w(t); r_port(t) = w(t)·R(t)
    if hedge:  rel = clip(R(t)/(|r_port|+1e-12), -2, 2); w ∝ w·exp(0.5·rel)
    if thompson: theta ~ Beta(alpha, beta); w ∝ exp(5·theta)
                 if t ≥ 6: trailing-6m Sharpe vs median → alpha+1 or beta+1
meta_monthly(t) = r_port(t)
daily: r_d = (1 + r_month)^(1/n_days_in_month) - 1   # geometric day-split
B = 100% "META" column; X = 1 + r_d
```
