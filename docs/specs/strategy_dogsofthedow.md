# Implementation Spec — Dogs of the Dow (O'Higgins 1991)

**File:** `strategy_dogsofthedow.py` (class `DogsOfTheDow`)
**Source:** Michael B. O'Higgins with John Downes (1991), *Beating the Dow*.
**Replication status:** verified replication of the disclosed rule on the
available window (direction validated; absolute magnitude not comparable
across eras — see §11).
**Spec scope:** the `DogsOfTheDow` implementation and its 2 registry modes
(`dogs10`, `smalldogs5`).

## 1. Modes

| Mode | Picks per December formation | Weighting |
|---|---|---|
| `dogs10` | The 10 highest TTM-dividend-yield Dow constituents ("the Dogs") | Equal-weight, 1/10 each |
| `smalldogs5` | The 5 lowest nominal price of the 10 Dogs (O'Higgins' "Small Dogs" variant) | Equal-weight, 1/5 each |

Both modes share identical universe, yield ranking, formation calendar, and
hold schedule; they differ only in the pick list (10 yield leaders vs the
5 cheapest of those 10).

## 2. Universe (exact tickers and roles)

**Universe:** the Dow Jones Industrial 30 — **point-in-time membership**
from `data/membership/dow30.csv` (`date_added` / `date_removed` per ticker).
Membership is evaluated at each December formation date; only tickers that
are members on that date AND have both a yield and a price observation are
eligible. The ticker set changes over time as Dow membership changes.

**Cash leg:** none — the strategy is fully invested in equities at all
times (no defensive leg in the book).

**`required_tickers()` returns `["SPY"]`** — a non-empty placeholder so the
runner hands the strategy a panel; the strategy ignores the runner's panel
entirely (§8).

## 3. Data inputs and point-in-time timing

- **Prices:** month-end closes from `data/sp500_prices.parquet` (self-loaded
  by the strategy; the runner's panel is ignored). Month-ends are the
  actual last trading day of each calendar month via `trading_calendar.
  month_end(px, "last")` — NOT `resample("ME")`.
- **Yields:** TTM dividend yields from `data/divyield_ttm.csv` (monthly).
  The yield series starts in 2015, which bounds the formation history.
- **Membership:** `data/membership/dow30.csv` with PIT `date_added` /
  `date_removed`.
- **Signal calendar:** annual, in December. Formation month-ends are the
  December month-ends of the intersection of the yield index and the price
  month-end index, **excluding the final December** (the picks need a
  following year to hold).
- **Common month-ends:** `common = dy.index ∩ me.index` — a December
  formation is valid only if both the yield row and the price month-end
  exist for that date.

## 4. Signal computation (per formation December D)

Let M(D) be the Dow members on D per the PIT rule:
`date_added ≤ D AND (date_removed is NaN OR date_removed > D)`.

**Step 1 — eligibility:** candidates = M(D) ∩ {tickers in the yield frame}
∩ {tickers in the price month-end frame}. If fewer than 10, skip the
formation (no picks for the following year).

**Step 2 — yield rank:** take the TTM yield row `dy.loc[D, candidates]`,
drop NaN and non-positive yields (`y > 0`). If fewer than 10 positive
yields remain, skip the formation.

**Step 3 — the Dogs:** the 10 tickers with the largest yields
(`nlargest(10)`; pandas order for exact ties — see §6).

**Step 4 — mode pick list:**
- `dogs10`: picks = the 10 Dogs.
- `smalldogs5`: of the 10 Dogs, the 5 with the **lowest nominal price**
  (`me.loc[D, dogs].nsmallest(5)`); price, not yield, is the secondary
  sort (cheaper nominal price = more shares = more torque).

**Step 5 — weights:** each pick gets `w = 1.0 / len(picks)` (10 → 10%,
5 → 20%).

**Step 6 — hold schedule (next-month execution):** the picks decided at the
December close D are held for the 12 months January–December of the
following year: `Bm[m] = w` for `m` in `loc(D)+1 … loc(D)+12` (clipped at
the end of `common`).

## 5. Portfolio construction (per signal date D)

- **Risk sleeve:** the pick list at weight `1/len(picks)` each; all other
  tickers 0. Weights sum to 1.0.
- **Cash sleeve:** none (fully invested).
- **Signal-date frame for the runner (Convention A):** `B_sig = Bm.shift(-1)`.
  `B_sig[D]` = the picks **decided at D's close** (i.e. the weights that
  will be held starting January). The runner's own `B.shift(1)` then
  applies them with the one-month execution lag. (Pre-2026-10-13 the file
  returned hold-during-month weights only, and the runner's shift delayed
  the whole strategy by one month: dogs for year Y+1 were held Feb Y+1 …
  Jan Y+2. The file's own `_equity` — computed from the hold-during-month
  frame `Bm` — was always correct and is unchanged.)

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Yield rank ties (10th place) | pandas `nlargest(10)` order (order of appearance in the yield row) — ties at the cutoff are NOT specified further |
| `y > 0` filter | Strict: zero or negative yields are excluded before ranking |
| Small Dogs price ties | pandas `nsmallest(5)` order |
| Fewer than 10 eligible | No formation that year (gap year: prior picks' 12-month schedule has already ended, so the portfolio holds nothing — Bm stays 0 for those months) |

## 7. PIT membership and yield-data gates

- Membership is strictly point-in-time: a ticker added to the Dow in 2019
  is never held before 2019, and a removed ticker is never held after its
  `date_removed`. Using current Dow members backfilled would inject
  survivorship bias into a strategy whose edge is buying distressed names.
- The yield cache starts in 2015, so the first formation is December 2015
  and the first holds begin January 2016.
- The book's headline window (1973–1991) is not replicable on the
  available data; validation is direction-only (§11).

## 8. Warmup, validity, and start of track record

- **Warmup:** no trailing indicator window — the only inputs are the
  December yield row and the December price. The first formation needs
  only the December 2015 data to exist.
- **Track record:** `Bm` is trimmed to start at the first month with
  non-zero weights (January 2016, the first hold month); `B_sig` is
  trimmed to start at the first formation December (2015-12-31).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The strategy **ignores the runner's panel entirely** (self-loads
  `sp500_prices.parquet`, `divyield_ttm.csv`, and the membership file) and
  computes its formations on its own full data, so the runner's pre-trim
  of the (placeholder SPY) panel cannot touch its signals. No
  `prepare_panel` override exists or is needed; the strategy is not a
  pre-trim candidate (pretrim_analysis.md bucket (a): self-loading).
- Note: the class does not declare `SELF_LOADING = True`, though it
  behaves as self-loading (`run()` never reads its panel argument).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** annual. The portfolio is set once per December
  and held unchanged for the next 12 months; there is no intra-year
  trading.
- **Signal → execution:** the picks decided at the December close are
  **effective the next month** (next-month execution): they earn returns
  from January onward. Within the runner, Convention-A signal weights
  `B_sig[D]` plus the runner's one-period shift produce this lag. No
  lookahead.
- **Between signals:** target weights are held constant all year.
- **Costs:** none modeled (no transaction costs, no taxes).

## 10. Worked example

Suppose at the December 2020 close the 30 PIT Dow members' TTM yields
(ranked) are: CVX 6.1%, IBM 5.4%, DOW 5.2%, VZ 4.7%, WBA 4.4%, MMM 3.9%,
XOM 3.8%, AMGN 3.1%, HON 2.4%, JNJ 2.3%, … (20 more lower).

- Mode `dogs10`: picks = the top 10 above, each at 10%, held Jan–Dec 2021.
- Mode `smalldogs5`: of those 10, the 5 with the lowest December nominal
  price — say WBA ($40), DOW ($56), CVX ($84), VZ ($59), IBM ($126) →
  those 5 at 20% each, held Jan–Dec 2021.
The picks are decided at the 2020-12-31 close (`B_sig[2020-12-31]`) and
earn from January 2021.

## 11. Reference results (for validation, not for fitting)

From the Oct 17, 2026 full-library run (`data/final_summary_report.csv`;
runner path, Convention-A signal weights, monthly equity):

- `dogs10`: **6.26% CAGR / 0.42 Sharpe / −18.76% MaxDD**
  (2015-12-31 → 2026-09-30).
- `smalldogs5`: **6.21% CAGR / 0.46 Sharpe / −21.91% MaxDD**
  (2015-12-31 → 2026-09-30).

**Known discrepancy (flagged for review):** the file's docstring reports
much stronger figures on the same window — dogs10 14.04%/0.98/−22.61%,
smalldogs5 13.86%/1.00/−19.62% (2016–2026, PIT membership), described as
re-run on the fixed (post-Oct-13-audit) timing. A standalone smoke run of
`python3 strategy_dogsofthedow.py` on 2026-10-18 does NOT reproduce them:
it prints dogs10 6.10%/0.63/−18.76%, smalldogs5 6.34%/0.70/−21.91%
(2016-02-29 → 2026-09-30) — matching the CSV's MaxDD figures exactly
(−18.76% / −21.91%) and its CAGR closely. The docstring's 14.04%/13.86%
CAGRs are therefore stale/wrong; the docstring's SOURCE section needs a
correction. The CSV figures above are the library's published reference.

## 12. Known deviations from the book

1. **Window:** the book's 1973–1991 (and 1990s) window is unavailable;
   the implementation runs on 2015→2026 yield data. Absolute CAGR is not
   comparable across eras (different rate regime, different Dow
   composition); the validation claim is directional (high-yield Dow
   value beats the cap-weighted Dow on this window).
2. **Membership source:** PIT membership from FMP records rather than the
   book's published Dow list — same concept.
3. **Execution timing:** the book assumes year-end formation; this
   implementation applies picks from the next month (library-wide
   no-lookahead convention).

## 13. Pseudocode

```
INPUT: monthly TTM yield frame DY (data/divyield_ttm.csv),
       PIT membership table MEM (data/membership/dow30.csv),
       month-end close frame ME (data/sp500_prices.parquet)
common = DY.index ∩ ME.index          # December month-ends in both
decs = [d in common : d.month == 12][:-1]     # need a following year
Bm = zeros(common × ME.columns)
for each formation date D in decs (chronological):
    members = PIT members on D ∩ DY.columns ∩ ME.columns
    if len(members) < 10: continue
    y = DY.loc[D, members].dropna(); y = y[y > 0]
    if len(y) < 10: continue
    dogs = y.nlargest(10).index
    picks = dogs                                             # dogs10
    picks = ME.loc[D, dogs].nsmallest(5).index               # smalldogs5
    w = 1.0 / len(picks)
    Bm[loc(D)+1 .. loc(D)+12, picks] = w     # held Jan..Dec next year
trim Bm to first non-zero month
B_sig = Bm.shift(-1).fillna(0)               # Convention A for the runner
each December's picks take effect the following January and are held 12 months
portfolio monthly return: r(m) = Σ_i Bm_i(m) × (ME_i(m)/ME_i(m-1) − 1)
```
