# Implementation Spec — Quantitative Momentum with Frog-in-the-Pan Filter (Gray & Vogel 2016)

**File:** `strategy_quantmom_fip.py` (class `QuantMomFip`)
**Source:** Gray, W.R. & Vogel, J.R. (2016), "Quantitative Momentum: A
Practitioner's Guide to Building a Momentum-Based Stock Selection System"
(Wiley). Underlying paper: Gray & Vogel on information discreteness
("frog in the pan"): continuous-information winners persist; discrete
jumpers mean-revert as attention fades.
**Replication status:** labeled reconstruction (book prose + published
formulas; the S&P 500 universe, 50-name cap and quarterly months are OUR
SPEC matching the book's 50-stock, quarter-end-rebalanced design).
**Spec scope:** both modes in `MODE_PARAMS`/`MODE_REGISTRY`.
`PIT_MANAGED_UNIVERSE = True` — loads its own panel; the runner supplies a
minimal frame. **Survivorship-bias warning (Oct 11, 2026):** membership is
point-in-time, but the price panel (`data/sp500_ohlcv.parquet`) covers only
672 of 1177 ever-members — **treat CAGRs below as UPPER BOUNDS**.

## 1. Modes

| Mode | `fip` | Rule |
|---|---|---|
| `qmom_fip` | True | 12-1 momentum top decile → keep the smoothest half by ID → top 50 equal-weight (flagship) |
| `qmom_plain` | False | 12-1 momentum top decile → top 50 equal-weight (control; skips the FIP filter) |

`MODE_PARAMS` tickers: `{}` (empty — the universe is dynamic PIT S&P 500,
not registry tickers). `TOP_N = 50`; `REBAL_MONTHS = (2, 5, 8, 11)`.

## 2. Universe (exact tickers and roles)

**Dynamic:** point-in-time S&P 500 members from
`data.investable_universe.members_on("sp500", date)` at each rebalance
month-end, intersected with tickers present in the price panel. No
per-algorithm ticker roles (registry tickers dict is empty); DATA_SOURCES
lists yahoo: ["SPY"] (benchmark/panel placeholder only).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes AND opens self-loaded via `stock_pit.load_ohlcv()`
  from `data/sp500_ohlcv.parquet` (opens are needed for next-open
  execution). `stock_pit.monthly_index()` = month-ends from 2015-01-31
  (price panel starts 2015-01-02).
- **Momentum (12-1):** on monthly closes —
  `mom = closes_m.shift(1) / closes_m.shift(12) − 1` (skips the most recent
  month, Jegadeesh-Titman convention).
- **Information Discreteness (ID):**
  `ID = sign(past-12m return) × (% negative days − % positive days)`,
  computed over the trailing 252 trading days of daily returns
  (`rolling(252, min_periods=200)`), sampled at month-end. Zero-return
  (flat) days count as neither (per the book). **Lower ID = smoother path
  = higher-quality momentum.** Documented deviation: the ID sign uses the
  12-month return **including** the most recent month (`ret12 =
  closes_m/closes_m.shift(12) − 1`), while the momentum rank skips it
  (12-1) — the book is not explicit on the skip convention for the sign
  term.
- All inputs PIT; no lookahead.

## 4. Signal computation (per quarter-end T ∈ Feb/May/Aug/Nov)

Loop over `months[12:]` (≥ 12 monthly closes of history); skip months not
in `REBAL_MONTHS`:

1. `members` = PIT S&P 500 members on T present in the monthly panel.
2. `m` = 12-1 momentum for members, dropna; fewer than 20 valid → skip.
3. `decile_n = max(1, int(0.10 × len(m)))`; `winners` = top decile by
   momentum.
4. **FIP filter** (`qmom_fip` only): for winners, require non-null
   trailing-252d positive/negative-day fractions, non-null `ret12`, and
   `ret12 ≠ 0`; `ID = sign(ret12) × (frac_neg − frac_pos)`; keep the
   **lower-ID half** (`keep_n = max(1, len/2)`); re-rank the survivors by
   momentum and take the top 50.
5. **Plain** (`qmom_plain`): take the top 50 of the decile by momentum.
6. `B[T, picks] = 1/len(picks)` (fewer than 50 picked → concentrated
   `1/k`; no cash padding).
7. After the loop, **B is restricted to rebalance-month rows only** — no
   trading on drift between quarters (documented).

`_coverage[T]` records (n_members, n_momentum_eligible, n_decile_or_filtered)
per rebalance (written to the validation CSV).

## 5. Portfolio construction and execution

- `run(S=None)` ignores S: `closes, opens = sp.load_ohlcv()`;
  `B_m = _monthly_weights(...)`; **`eq, to = sp.execute_next_open(closes,
  opens, B_m, gamma)`** — **next-open execution** with
  `GAMMA = 0.0002` (2bps half-turnover cost, `stock_pit.GAMMA`).
- Equal-weight over picks (1/k); buy-and-hold between quarterly
  rebalances (B_m has no rows in non-rebalance months).
- `res.equity_net = eq` (net of costs); `res.daily_turnover = to`;
  `res.execution = "open"`. `X_d`/`B_d` are built for the AlgoResult frame
  (B_d = B_m forward-filled daily). **Fill-aware X (fixed 2026-11-14,
  #177):** `X_d` encodes the EXACT honest daily return uniformly
  (`X_d[d] = 1 + R[d]/sum(B)`; B rows sum to 1.0, long-only), so the
  runner's `B.shift(1) * (X−1)` reproduces the `execute_next_open` net
  series to machine precision instead of a close-to-close approximation.
- Turnover: quarterly rotation; reported per mode (2.4x/yr fip, 2.1x/yr
  plain in validation).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Momentum ranking ties | `sort_values(ascending=False)` default quicksort — **not stable**; ties resolve by input order (panel column order). Flagged (no explicit deterministic tie-break). |
| ID ranking ties | `id_.sort_values().head(keep_n)` — same unstable default |
| `ret12 == 0` | Excluded from the FIP filter (`sign(0) = 0` would zero the ID) |
| Fewer than 20 momentum-valid members | Month skipped |

## 7. Warmup, validity, and start of track record

- `min_history_months = 14` (Algo init).
- Effective warmup: 12 monthly closes for the momentum loop +
  252 trading days (min_periods 200) for the ID day-count fractions.
  Coverage starts **Feb 2017** (12m momentum + 252 trading days from the
  2015-01-02 panel start); first rebalance is the first Feb/May/Aug/Nov
  month-end with valid signals.
- **Panel contract:** `PIT_MANAGED_UNIVERSE = True` — exempt from the
  runner's trim; **self-loads its own panel** via `stock_pit.load_ohlcv()`,
  so the contract is effectively moot. Does not override
  `prepare_panel`.

## 8. Rebalance schedule and execution timing

- **Quarterly ONLY, at Feb/May/Aug/Nov month-ends** (the book's seasonality
  prescription — the paper finds quarter-end rebalancing adds ~0.5pp/yr vs
  seasonality-agnostic rebalancing).
- **Next-open execution** with 2bps half-turnover cost (§5).
- Buy-and-hold between rebalances; no trading on drift.

## 9. Reference results (for validation, not for fitting)

From the docstring — measured **2026-10-11**, PIT S&P 500,
**Feb 2017 → Oct 2026**, quarterly Feb/May/Aug/Nov, next-open, 2bps
(`data/quantmom_fip_validation_20261011.csv`):

| Mode | CAGR | Sharpe | MaxDD | TO/yr |
|---|---|---|---|---|
| `qmom_fip` | 12.11% | 0.60 | −36.38% | 2.4x |
| `qmom_plain` | 13.92% | 0.69 | −36.56% | 2.1x |

**CONTRARY RESULT:** the FIP smoothness filter did NOT help in this window
— plain 12-1 momentum beat it by 1.8pp/yr. The book's 4pp/yr smooth-vs-jumpy
edge (1927–2014, CRSP) did not carry into 2017–2026 large-cap momentum,
where jumpy winners (post-earnings gap-ups in mega-cap tech) kept working.
Both modes beat the market on a risk-adjusted basis. **CAGRs are UPPER
BOUNDS** (survivorship caveat, §1 header).

## 10. Known deviations from the book (labeled)

1. **PIT S&P 500 (large-cap) universe** vs the book's CRSP large-cap
   universe (~1000 largest stocks).
2. **Top-decile → smoothest-half → top-50 cap**: the book's investable
   implementation holds ~50 names; the cap keeps it implementable here.
3. **ID sign uses the 12-month return including the most recent month**;
   momentum rank skips it (12-1). The book is not explicit on the skip
   convention for the sign term.

## 11. Pseudocode

```
INPUT: self-loaded daily closes+opens (sp500_ohlcv.parquet); PIT S&P 500 membership
closes_m = month-end closes
mom   = closes_m.shift(1)/closes_m.shift(12) - 1          # 12-1
ret12 = closes_m/closes_m.shift(12) - 1                   # ID sign (includes latest month)
pos/neg = rolling-252d fractions of up/down days, sampled at month-ends
for each month-end T in months[12:], T.month in {2,5,8,11}:
    members = PIT sp500 members on T, in panel
    m = mom[T] over members, dropna; if len(m) < 20: continue
    winners = top max(1, 10% of len(m)) by mom
    if fip:
        valid = winners with non-null pos/neg/ret12 and ret12 != 0
        ID = sign(ret12) * (frac_neg - frac_pos); keep lower half
        picks = top 50 of survivors by mom
    else:
        picks = top 50 of winners by mom
    B[T, picks] = 1/len(picks)
B = B on rebalance months only                            # no trading on drift
EXECUTE: next-open, 2bps half-turnover cost (sp.execute_next_open); buy-and-hold between quarters
```

**Ambiguity flags:**
- **Survivorship bias:** price panel covers 672/1177 ever-members —
  quoted CAGRs are upper bounds (stated in the file header).
- Ranking ties use unstable quicksort (no deterministic tie-break
  documented), unlike the library's usual convention.
- `MODE_REGISTRY` is first built as `{k: None}` and filled after the class
  definition — `from_registry` is the supported constructor.
