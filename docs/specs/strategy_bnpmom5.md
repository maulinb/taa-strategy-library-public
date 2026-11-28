# Implementation Spec — BNP Paribas Momentum Multi-Asset 5 (labeled reconstruction)

**File:** `strategy_bnpmom5.py` (class `BNPMomentumMultiAsset5`)
**Source:** BNP Paribas, "Introducing the BNP Paribas Momentum Multi-Asset
5 Index" brochure (BNP Paribas Momentum 5 Index, ticker BNPIMOMA Index).
Launched January 27, 2017; index start December 31, 2002 (pre-launch
history simulated).
https://momentum5index.bnpparibas.com/pdfDocuments/bnpparibas-momentum-5-index-brochure-1.pdf
**Replication status:** LABELED RECONSTRUCTION (brochure-level detail).
The daily rebalancing is driven by proprietary formulas BNP does not
disclose; every reconstruction choice is documented in §12.
**Spec scope:** the single registry mode.

## 1. Modes

| Mode | Parameters |
|---|---|
| `bnpmom5` | N_SELECT=8 of 14 components; PERF_D=126 (6m); VOL_LT_D=252; VOL_ST_D=63; SCORE_AVG_D=5; VOL_TARGET=0.05; VOL_REAL_D=60 (min 20d); MAX_LEVERAGE=1.5 (OUR assumption); MAX_DW=0.05 (5pp/day per-component change limit); ANNUAL_FEE=0.005 (0.50%/yr, charged daily); tickers={"cash": "CASH"} |

## 2. Universe (exact tickers and roles)

14 components — brochure component → our proxy:

| Proxy | Brochure component | Leg type | Max-weight cap |
|---|---|---|---|
| SPY | SPDR S&P 500 ETF Trust | ETF (excess over 3m rate) | 25% |
| EFA | iShares MSCI EAFE ETF | ETF | 25% |
| EEM | iShares MSCI Emerging Markets | ETF | 25% |
| IWM | iShares Russell 2000 ETF | ETF | 25% |
| EWJ | BNPP Japan Equity Futures (BNPIFJP) | futures proxy | 25% |
| IEF | BNPP USD 10Y Futures (BNPIFU10) | futures proxy | 50% |
| BWX | BNPP EUR 10Y Futures (BNPIFE10) | futures proxy | 50% |
| IGOV | BNPP JPY 10Y Futures (BNPIFJ10) | futures proxy | 50% |
| TLT | BNPP USD Long Term Treasury Futures (BNPIFU30) | futures proxy | 50% |
| HYG | iShares iBoxx HY Corporate | ETF | 25% |
| EMB | iShares JPM USD EM Bond | ETF | 15% |
| USO | S&P GSCI Crude Oil ER (SPGSCLP) | futures proxy | 25% |
| GLD | S&P GSCI Gold Index ER (SPGSGCP) | futures proxy | 25% |
| IYR | iShares US Real Estate | ETF | 25% |

`ETF_LEGS = {SPY, EFA, EEM, IWM, HYG, EMB, IYR}` enter as **excess return**
over the 3-month USD LIBOR proxied by the 3m T-bill rate; futures-proxy
legs enter unadjusted (no money-market interest, per brochure).
**CASH** = hypothetical non-remunerated cash position (earns 0).
`MAX_W` caps mapped 1:1 onto proxies. Raises loudly if any component is
missing (never silently degrades to a smaller universe).

## 3. Data inputs & point-in-time timing

- Daily adjusted closes of the 14 proxies (`data/taa_prices.csv`,
  weekday-filtered: drop weekend rows, then ffill across exchange holidays
  so no NaN poisons the rolling windows).
- 3m T-bill rate: monthly `TB3MS` from `data/fred_cache.csv`,
  forward-filled to daily, /252.
- All rolling windows (126d performance, 252d/63d vols, 60d realized vol)
  are trailing. Daily rebalance.

## 4. Signal computation (per day t)

**Step 1 — momentum scores** (`_momentum_scores`):
- `perf` = 6-month cumulative excess return via NaN-robust log-sum:
  `expm1(sum(log1p(rx), 126d, min_periods=100))` (a single missing print
  must not poison the 126-day window).
- `lt_vol` = 252d daily std × √252 (min_periods=126);
  `st_vol` = 63d daily std × √252 (min_periods=21).
- `score = (perf / lt_vol) × min(1, lt_vol/st_vol)` — a short-term vol
  spike vs long-term vol reduces the score.
- Averaged over the trailing 5 trading days (`rolling(5, min_periods=1)`;
  brochure footnote 2: "averaged momentum score … avoiding large
  discrepancies … from one day to the next").

**Step 2 — selection + risk parity** (`_daily_targets`):
- Select up to 8 components with the **highest positive** averaged score
  (strict `s > 0`; ties broken by `argsort` order).
- Weight selected by `(1/lt_vol)` normalized (equal volatility budget —
  brochure: "the weight of each component is determined by the ratio of
  its volatility budget and its long term volatility such that each
  component contributes the same level of risk").
- Apply brochure max-weight caps via iterative water-fill (20 iterations;
  redistribute excess to headroom proportionally; renormalize).

**Step 3 — 5pp/day change limit** (`_apply_change_limit`, brochure
footnote 1): start from zero holdings; each day clip the step toward the
risk-parity target to ±0.05 per component. **Components are never
renormalized** — the glide residual is absorbed by the hypothetical cash
position, so neither the 5pp limit nor the caps are broken by rescaling.
Transiently more than 8 components can be held during glides, as the
brochure's footnote anticipates.

**Step 4 — 5% vol-target overlay:**
- `r_unlevered` = daily return of the glide-limited component book.
- `realized` = trailing-60d (min 20d) annualized vol of `r_unlevered`.
- `scale = min(1.5, 0.05/realized)` (NaN → 1.0; clipped ≥ 0). The 150%
  leverage cap is OUR assumption (the brochure allows leverage at zero
  borrowing cost but states no cap).
- `B[components] = w_comp × scale`; `B[CASH] = 1 − Σ components`.
  The overlay scales all components proportionally AFTER the caps, so
  post-overlay effective weights can exceed the nominal caps when the
  overlay levers above 100% — matching the brochure's ordering (caps in
  the component-weighting footnote; the vol mechanism described
  separately). Cash can go negative under leverage.

**Step 5 — fee:** `X[components] = 1 + excess relatives`;
`X[CASH] = 1.0`; then `X = X − 0.005/252` — the 0.50%/yr fee charged daily
as a flat drag on the index level (weights sum to 1 by construction).

Warmup: weights need 252d of vol history + 20d realized vol; the series is
started at `px.index[252 + 60]` after restricting to dates where every
component has valid data (IGOV binds: 2009).

## 5. Portfolio construction

- Daily-rebalanced index: up to 8 selected components (risk-parity
  weighted, capped, glide-limited), vol-target overlay to 5% annualized
  (cap 150%), remainder (possibly negative) in zero-yield hypothetical
  cash, 0.50%/yr fee. Excess-return construction (net of cash rates).

## 6. Tie-breaking/edge cases

| Decision | Rule |
|---|---|
| Score ties at the 8th selection rank | `argsort` order (no deterministic tie-break coded) |
| Score exactly 0 | Strict `s > 0` → not selected |
| All scores ≤ 0 or non-finite | No components selected → 100% cash (still pays the fee) |
| lt_vol = 0 | Excluded from selection (needs finite vol > 0) |
| realized vol NaN (warmup) | scale → 1.0 |
| Missing price column | `ValueError` — fail loudly |

## 7. Gates/filters

The positive-momentum screen IS the filter (nothing selected → cash).
No additional gate.

## 8. Warmup/validity/start of track record + PANEL CONTRACT declaration

- `min_history_days=252`. Data-driven start: first date with all 14
  components valid (IGOV binds, 2009), then +312 trading days
  (252 vol + 60 realized-vol) of warmup.
- Reference track record starts **2010-04-13**.
- **Panel contract:** SELF-LOADING — `run(S)` ignores S;
  `run_daily_direct` loads `data/taa_prices.csv` + `data/fred_cache.csv`
  itself. The runner's pre-trim has no effect.

## 9. Rebalance schedule & execution timing

- **Daily** rebalance. `B[t]` = weights decided at close t (Convention A —
  the builder computes targets from data through t with no shift inside;
  the score/vol windows all end at t). The shared runner's `B.shift(1)`
  applies the one-day execution lag (the file's `main()` mirrors this
  explicitly).
- The 5pp/day change limit makes the effective rebalance gradual even
  though targets are recomputed daily.

## 10. Worked example

Day t. Averaged scores (top): TLT 1.8, IEF 1.5, GLD 1.2, SPY 0.9, EFA 0.7,
EEM 0.5, IWM 0.3, HYG 0.2, EMB −0.1, … Select top 8 positive: TLT, IEF,
GLD, SPY, EFA, EEM, IWM, HYG. lt_vols: 12%, 8%, 18%, 16%, 17%, 20%, 19%,
9% → raw = 1/vol normalized → e.g. IEF ≈ 0.19, HYG ≈ 0.17, … (sums to 1).
Caps: none bind (all < 25%/50%). Suppose yesterday's holdings were all
zero → today's glide-limited weights = clip(target − 0, ±0.05): each
≤ 5%. Residual → CASH. If the book's trailing-60d vol is 4% →
scale = min(1.5, 0.05/0.04) = 1.25 → components × 1.25, cash = 1 − 1.25×
Σw_comp (negative if Σw_comp > 0.8). Fee: X − 0.005/252 daily.

## 11. Reference results

Oct 17, 2026 full-library run (`data/final_summary_report.csv`), daily,
2010-04-13 → 2026-10-16:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `bnpmom5` | 2.74% | 0.50 | −14.78% |

Consistent with the file's smoke validation: 2.91% / 0.53 / −14.78%
(2010-04-28 → 2026-10-13, Convention-A shift); realized vol 5.48% (vs the
5% target); avg component exposure 72.1%, avg cash 27.9%. Published
reference (BNP brochure as of Apr 30, 2026): since Dec 31, 2002 —
4.33% ann. return, 4.96% ann. vol, return/vol 0.87; 1Y 8.68%; 5Y −0.94%.
Windows, proxies, and fee treatment differ — a shape/direction check
(vol lands near the 5% target), not a point replication.

## 12. Known deviations

1. BNPP's 7 futures components are not investable via Yahoo → ETF proxies
   (EWJ, IEF, BWX, IGOV, TLT, USO, GLD); substitution table in §2.
2. The exact momentum-score formula, vol-regime penalty, averaging window,
   and realized-vol window are our reconstruction of the brochure text
   (BNPP's exact formula is proprietary).
3. Leverage cap 150% is OUR assumption (brochure states no cap).
4. Excess-return leg: 3m USD LIBOR proxied by the 3m T-bill rate.

## 13. Pseudocode

```
INPUT: daily closes for 14 proxies (weekday calendar, ffill holidays),
       TB3MS monthly -> daily rf_d = ffill/252
rx = pct_change(closes); rx[ETF_LEGS] -= rf_d        # excess-return legs
for each day t:
    perf = expm1(sum(log1p(rx), 126d))               # NaN-robust 6m return
    lt_vol = std(rx, 252d)*sqrt(252); st_vol = std(rx, 63d)*sqrt(252)
    score = (perf/lt_vol) * min(1, lt_vol/st_vol), averaged over 5d
    sel = up to 8 components with highest score > 0 (finite lt_vol > 0)
    target = (1/lt_vol[sel]) / sum(1/lt_vol[sel]); water-fill MAX_W caps
    w_comp[t] = clip(target - w_comp[t-1], -0.05, +0.05) + w_comp[t-1]  # glide
    realized = std((w_comp*rx).sum(axis=1), 60d, min 20d) * sqrt(252)
    scale = min(1.5, 0.05/realized)  (NaN -> 1.0)
    B[t, comps] = w_comp[t]*scale; B[t, CASH] = 1 - sum
start = first_all_valid + 312 trading days
X[comps] = 1 + rx; X[CASH] = 1.0; X -= 0.005/252     # daily fee drag
RETURN AlgoResult(X.loc[start:], B.loc[start:])     # runner B.shift(1)
```
