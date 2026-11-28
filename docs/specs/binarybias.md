# Algorithm Strat Spec — binarybias (Binary Bias Measure, Fattinger et al.)

Builder-grade implementation spec. Source of truth for the code:
`research/sandbox/sandbox_strategy_binarybias.py` (sandbox only —
NOT promoted; no root file, no paper-map row).

Literature:
`docs/literature/fattinger_binary_bias_2026/fattinger_hanspal_koval_steshkova_binary_bias_ssrn7460480.pdf`
(verified: 68 pages, 5,018,340 bytes, md5
`1cc84c6ee67693721d375dcbb87310e8`) + `source.md` in the same
folder. **Promotion note:** on promotion, this PDF must be checked
into this exact folder on main and verified committed there — not
left only in the sandbox working tree or the upload folder.

## 1. Source

- **Paper:** Fattinger, Hanspal, Koval & Steshkova, "Binary Bias
  and Stock Returns", SSRN 7460480, 68 pp. (working paper).
- **Replication status:** RULE REPLICATION of the headline
  portfolio sort (Tables 1, 3, A7). Lab experiment and brokerage
  evidence not replicated.
- **Validation verdict:** PARTIAL (see §9). Direction, recency
  ordering, and 2015–2019 strength replicate qualitatively; the
  full-period spread on repo data is statistically zero and
  decile monotonicity is absent.

## 2. Modes

| Mode | Legs | Delta | Meaning |
|---|---|---|---|
| `binarybias_ls` | long lowest-BBM decile / short highest-BBM decile | 0.13 | Headline (paper: value-weighted; ours: equal-weighted — D1). |
| `binarybias_longonly` | long lowest-BBM decile only, 100% | 0.13 | Investable leg; comparison mode. |
| `binarybias_ls_norecency` | long-short deciles | 0.0 | Diagnostic: paper says performance weakens without recency weighting. |

Registry: `BINARYBIAS_MODE_REGISTRY` in
`sandbox_strategy_binarybias.py`, aliased as `MODE_REGISTRY`.
Modes are never collapsed: each mode is its own row everywhere.
Per-mode `tickers` dict: `{"panel": "sp500_ohlcv.parquet",
"universe": "repo S&P 500 daily OHLCV panel"}` — logic never
hardcodes the panel filename; it reads it from the mode config.

## 3. Universe and data

- LABELED adaptation of the paper's CRSP universe (all U.S.
  common stocks, NYSE/AMEX/Nasdaq, 1963–2023). The repo has no
  CRSP panel, so the build uses `data/sp500_ohlcv.parquet` via
  `ensure_cache` (registered builder `data/pull_ohlcv.py`; if the
  cache is missing and the builder fails, the run fails loudly —
  never silently degrades).
- Panel: daily Close (Open/High/Low/Volume unused), 786 tickers,
  2015-01-02 → 2026-10-09, weekday grid.
- No shares outstanding in the panel → no market caps → no true
  value-weighting (deviation D1, the largest structural gap).

## 4. Signal construction (per stock i, formation month t)

1. Daily simple returns `r = Close / Close_prev − 1` over the full
   series; the formation month's returns are those dated within
   month t (so the first trading day's return uses the prior
   month-end close).
2. Sign indicator: `I(r) = −1 if r < 0, 0 if r = 0, +1 if r > 0`.
3. Recency weights: `w_k = exp(delta * k)`, `k = 0` (oldest day in
   month) … `k = M−1` (most recent day), `delta = 0.13` (paper
   eq. 2, Da, Huang & Jin 2021 estimate). Normalized per stock
   over its valid days (deviation D3 — paper is silent on missing
   days beyond the ≥15-obs screen).
4. `BBM(i,t) = Σ_k w̃_k · I(r_k)`, in [−1, +1].
5. Eligibility: ≥ 15 valid daily returns in month t AND
   month-end close ≥ $1 (paper §3.1). No winsorization, no
   delisting adjustment (deviations D6 — panel has no delisting
   field; names that stop printing contribute 0% on missing
   holding days, weights not redistributed).
6. Sorting: eligible BBM sorted ascending; `k = n // 10` names
   per tail. Long leg = `k` lowest-BBM names (= paper P10);
   short leg = `k` highest-BBM names (= paper P1). Full-panel
   rank breakpoints, not NYSE breakpoints (deviation D2 — panel
   has no exchange flag).

## 5. Portfolio formation

- Signal at month-end close of month t; weights effective from
  the next trading day's return (single T+1 lag — deviation D5;
  the paper states no explicit T+0/T+1, reporting month-end to
  month-end monthly returns).
- Weights held constant through the calendar month after t
  (holding month = `Period(s, 'M') + 1` trading days strictly
  after the signal date).
- Long leg: `+1/k` each; short leg: `−1/k` each (LS modes);
  long-only mode: `+1/k` each, no short leg. Gross LS exposure
  200% (spread return = long-leg return − short-leg return).
- Daily equity: `port_d = Σ_i w_i · r_{i,d}` with missing daily
  returns filled 0; `equity = cumprod(1 + port)`. No zero-filling
  through warmup: leading all-zero weight rows are trimmed.
- Costs: NONE in headline modes (gross, matching the paper's
  headline gross figures — deviation D7). Turnover is reported
  so a reader can apply their own haircut (paper S&P 500:
  ~92% per leg per month, bid-ask ~0.28–0.30%).

## 6. Parameters

| Parameter | Value | Paper |
|---|---|---|
| delta (recency decay) | 0.13 (0.0 in norecency mode) | eq. 2, Da-Huang-Jin 2021 |
| min_obs | 15 daily returns / formation month | §3.1 |
| min_price | $1 month-end close | §3.1 |
| n_groups | 10 (deciles) | Tables 1/3 |
| rebalance / holding | monthly / 1 month | §2.3, §3 |
| weighting within leg | equal | paper: value-weighted (D1) |
| breakpoints | full-panel ranks | paper: NYSE breakpoints (D2) |

## 7. Execution / timing asserts (verified in build)

- Weights stamped at signal close earn the return from that
  close to the next trading day: implemented by assigning the
  signal's weights to holding-month trading days only (days
  strictly after the signal date), with NO additional shift.
- Bug found and fixed during the build (2026-10-24): the first
  monthly-stats version used `s + MonthEnd(1)` for the holding
  month, which rolls to the SAME month-end when `s` is not a
  calendar month-end (last trading day ≠ calendar month-end),
  silently dropping 42 of 141 signals from monthly stats (daily
  equity was unaffected — it used a separate month filter).
  Fixed to period arithmetic (`Period(s, 'M') + 1`); monthly n
  is now 141, matching the signal count. Lesson: never use
  `MonthEnd` offsets on trading-day month-ends.

## 8. Runner / import notes

- Algo subclass `BinaryBias(Algo)` with `from_registry(mode)`;
  `run(price_df=None)` loads the panel itself (the runner's
  price_df argument is accepted but not used — the panel is a
  786-ticker cross-section, not a fixed ticker list).
- Import-gate only: `python3 -c "from research.sandbox.
  sandbox_strategy_binarybias import BinaryBias, MODE_REGISTRY"`
  from the repo root (the file inserts the repo root into
  `sys.path` itself, so standalone runs also work). No full
  library run was performed (sandbox; parent batches commits).

## 9. Validation — ours vs published

Paper (full CRSP universe, value-weighted, 1963–2023):
12.31% p.a. / 1.03%/mo / t = 7.63 / Sharpe 0.98 (Tables 1, 3).
Paper S&P 500 subsample (Table A7, closest benchmark): gross
1.10%/mo, t = 8.54; net of bid-ask costs 5.52%/yr (t = 3.28).

Ours (standalone run 2026-10-24; repo S&P 500 OHLCV panel,
2015-02-02 → 2026-10-09, gross, T+1, equal-weighted, ~71 names
per leg, 141 monthly signals):

| Mode | CAGR | Vol | Sharpe | MaxDD | Monthly spread |
|---|---|---|---|---|---|
| binarybias_ls | 1.09% | 14.56% | 0.14 | −40.61% (2021-04-01 → 2026-05-15) | +0.13%, t = 0.45 |
| binarybias_longonly | 13.96% | 22.60% | 0.69 | −43.61% (2020-02-05 → 2020-03-23) | long leg +1.18%/mo (mostly beta) |
| binarybias_ls_norecency | 0.53% | 16.03% | 0.11 | −51.96% (2021-06-18 → 2026-06-02) | +0.04%, t = 0.11 |

Subperiod LS spreads: 2015–2019 +0.69%/mo (t = 1.70, n = 60);
2020–2021 +0.03%/mo (t = 0.04); 2022–2023 −0.36%/mo (t = −0.53);
2024–2026 −0.45%/mo (t = −0.70). Decile monthly means show NO
monotonicity (lowest-BBM 1.31%/mo, second decile 1.62%/mo,
highest-BBM 1.13%/mo). Mean one-way turnover: LS 178%,
long-only 89% (paper: ~92% per leg).

Verdict: PARTIAL. Direction (+), recency ordering (0.13 beats
0.0), and 2015–2019 strength point the paper's way, and the
post-2021 fade matches the paper's own post-COVID taper note —
but the full-period spread is statistically zero (t = 0.45 vs
paper S&P 500 t = 8.54) with no decile monotonicity. Likely gap
mechanisms, in order: (a) window — 2015–2026 only, entirely
inside the paper's weaker late regime and tapering tail;
(b) equal- vs value-weighting (D1); (c) S&P-only large caps vs
the full CRSP cross-section where the retail-driven effect is
strongest. This does NOT falsify the paper — a 2015–2026
S&P-only equal-weighted cut cannot reject a 1963–2023
value-weighted CRSP result — but as implementable from repo
data it earns no reliable spread. Do not promote on this
evidence alone.
