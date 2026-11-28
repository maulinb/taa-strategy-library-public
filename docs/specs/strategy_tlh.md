# Implementation Spec — Tax-Loss Harvesting with Drawdown Triggers (TLH)

**File:** `strategy_tlh.py` (class `TaxLossHarvester`)
**Registry constant:** `MODE_PARAMS` → `MODE_REGISTRY = {k: TaxLossHarvester for k in MODE_PARAMS}` (7 modes).
**Source:** Chaudhuri, Burnham & Lo (2020, FAJ) + Israelov & Lu (2022, SSRN 4152425);
Wealthfront whitepapers (economic-filter modes); Frec (2023) 30-day swap-and-rebuy.
**Replication status:** labeled reconstruction (+ original synthesis for `tlh_carryaware`).
**Spec scope:** all 7 modes. This is a **custom daily lot-tracking engine** —
`run(S)` delegates to `run_daily_direct`; the base `Algo.run → weights → step`
framework is NOT used.

## 1. Modes

| Mode | Threshold | Extra mechanism | Params |
|---|---|---|---|
| `tlh_5pct` | 5% | — | — |
| `tlh_10pct` | 10% | — (Israelov threshold) | — |
| `tlh_15pct` | 15% | — (conservative) | — |
| `tlh_carryaware` | 10% | IRS carryforward accounting; harvesting pauses when carryforward ≥ cap | `annual_gain_budget=50000`, `ordinary_limit=3000`, `max_carry_mult=5` (overridable via constructor kwargs) |
| `tlh_wf_econ` | 0% (none) | Wealthfront economic filter as the only gate; substitute held ≥ 21 trading days | `spread_bp=2.0`, `opp_mult=0.5`, `min_hold_days=21` |
| `tlh_wf_econ_10pct` | 10% | 10% threshold AND economic filter | same as above |
| `tlh_etf_frec_compare` | 10% | Sell sleeve, hold cash 25 trading days (~35 calendar days), rebuy the SAME ETF | `rebuy_30d=True` |

## 2. Tickers and roles

Five ETF sleeves (pair map, both directions). Roles are **per-sleeve
(primary ↔ alternate)**, not global:

| Sleeve | Primary | Alternate |
|---|---|---|
| US large cap | SPY | VV |
| Large growth | QQQ | SCHG |
| Small cap | IWM | SCHA |
| Developed ex-US | VEA | SCHF |
| Bonds | AGG | SCHZ |

`self.tickers` = the 10 flattened tickers; `investable = all_assets = tickers`.
Each sleeve holds ONE ETF at a time (starts with the primary); equal wealth per
sleeve at inception (1/5 each). `DATA_SOURCES["yahoo"]` =
`["AGG","IWM","QQQ","SCHA","SCHF","SCHG","SCHZ","SPY","TLH","VEA","VV"]`
(see §9 ambiguity: `"TLH"` is never used by the code).

## 3. Data inputs and timing

- **Prices:** daily adjusted closes (Yahoo). Panel = `prices_daily[self.tickers].dropna(how="all")`.
- **Harvest scan:** month-ends (`groupby(period("M")).tail(1)` on rows with any
  data), monthly per Israelov & Lu ("daily adds nothing over monthly").
- **Lot model (simplified):** one lot per sleeve (a harvest replaces the entire
  sleeve). Cost basis = purchase price; shares set at purchase.
- **Tax rates:** ST 35% / LT 15% (Chaudhuri). ST/LT character from `holding_days =
  i − start_i` (bar index since **strategy start**, NOT the lot's purchase date —
  documented simplification; see §9).
- **Tax savings reinvested** into the proceeds immediately (except carryaware).

## 4. Harvest logic (per sleeve, at each month-end `i`)

1. If `carryaware` and `carryforward ≥ max_carry_mult × (annual_gain_budget +
   ordinary_limit)`: skip (marginal value of more losses ≈ 0).
2. `drawdown = (price − cost)/cost`; harvest iff `drawdown ≤ −threshold`
   (i.e. loss ≥ threshold).
3. **Economic filter** (`tlh_wf_econ*` only): additionally require
   `tax_value > spread_cost + opp_cost`, where
   `tax_value = lot_loss × rate` (rate from `i − sleeve_buy_idx < 252` → ST else LT),
   `spread_cost = (spread_bp/1e4) × MV`, and
   `opp_cost = opp_mult × σ_d(63d) × √21 × MV × rate`
   (our vol-proportional proxy for Wealthfront's option-value-of-waiting).
   Also requires `i − sleeve_last_harvest ≥ min_hold_days` (21 trading days;
   their rule is 30 calendar days). Skip if any NaN/zero-loss.
4. On harvest: `loss = (cost − price) × shares`; `cum_losses += loss`;
   `rate` = 35% if `i − start_i < 252` else 15%.
   - Default modes: `tax_saving = loss × rate` added to `cum_tax_savings`;
     `proceeds = shares × price + tax_saving`; buy the alternate ETF at its close.
   - `carryaware`: loss banked to `carryforward`; `nominal_saved += loss × rate`
     (tracked, not reinvested); `proceeds = shares × price` only.
   - `rebuy_30d` (Frec): `proceeds` (incl. reinvested tax saving) parked in cash
     at 0%; shares zeroed; a rebuy of the SAME ETF is queued for `i + 25`
     trading days and executed **daily** (not rounded to month-end). The sleeve's
     pair alternate is never touched.
5. **Carryaware year-end (December month-ends):** `use_g = min(carryforward,
   annual_gain_budget)`; `use_o = min(carryforward − use_g, ordinary_limit)`;
   `yr_saved = (use_g + use_o) × 35%` (A6: external gains assumed ST; ordinary
   offset at 35% — simplifications); `carryforward −= (use_g + use_o)`;
   `usable_saved += yr_saved`; reinvested equally across sleeves (weighted-average
   cost update). Note usable savings can EXCEED nominal loss×rate (labeled choice).
6. Portfolio value = Σ sleeve market values + parked cash (0%); weights on each
   day = sleeve MV / total portfolio value (cash included, so Frec cash periods
   are not overstated).

## 5. Warmup, validity, panel contract

- No `min_history_*` declared; the engine starts at the **first date all 10
  tickers have data** (`dropna().index[0]`); `B_d` rows before it are zeroed.
- No zero-filling: no weights are emitted before the first valid date.
- **Panel contract:** no `prepare_panel` override → runner default panel. The
  class reads only its 10 tickers (`dropna(how="all")`); it does not require all
  10 valid at once after the start date (per-ticker NaN guards).

## 6. Rebalance / scan schedule

Harvest scan is **monthly** (month-end close). Rebuys in `rebuy_30d` mode execute
**daily**. Everything else (between-scan weights) is buy-and-hold drift of the
sleeves; `B_d` is written daily.

## 7. Output extras

`res.tax_savings` (usable for carryaware, cumulative nominal otherwise),
`res.realized_losses`, and for carryaware `res.tax_savings_nominal` and
`res.carryforward_end`.

## 8. Reference results (for validation, not for fitting)

Docstring validation (strategy-specific runs, $1M start, no contributions):
- **2011-07-14 → 2026-10-09:** `tlh_5pct` 12.75%/0.79/−30.78% ($43,127 tax);
  `tlh_10pct` 13.63%/0.82/−29.33% ($37,036); `tlh_15pct` 13.64%/0.83/−29.44%
  ($27,618); `tlh_carryaware` 13.70%/0.83/−29.05% ($36,721 usable — equals nominal
  here because the carryforward was fully absorbed by the $50k/yr + $3k budget;
  the cap never bound on this window).
- **2015-01-02 → 2026-10-09** (`data/tlh_new_modes_validation.csv`): `tlh_10pct`
  13.07%/0.80/−28.23% ($3,650 tax, 0.10%/yr yield — diversified ETF sleeves rarely
  drop 10% below cost in this bull window); `tlh_wf_econ` 12.81%/0.79/−28.41%
  ($14,596, 0.25%/yr); `tlh_wf_econ_10pct` identical to `tlh_10pct` (the filter
  never blocked a 10%-triggered harvest); `tlh_etf_frec_compare` 13.59%/0.83/−29.20%
  ($29,918 — −19% vs pair-swap at the same threshold: the ~5-week cash hold misses
  continued declines; substitute-ETF tracking error costs less than 30 days out).
- Docstring SOURCE block: "Stock-level 5% threshold: $71,162 saved (2015-2026,
  $1M + $10k/mo; survivorship bias labeled)" — a different setup; do not mix with
  the figures above.
- Full library run: `data/final_summary_report.csv`; paper map:
  `data/paper_algorithm_map.csv`.

## 9. Known deviations / ambiguity flags

1. **`"TLH"` in DATA_SOURCES:** the yahoo list includes the real ETF ticker `TLH`
   (iShares 10–20 Year Treasury Bond ETF), which the code never references
   (pairs don't include it; `px = prices_daily[self.tickers]` excludes it). Looks
   auto-generated from the filename — the runner downloads TLH unnecessarily.
2. **ST/LT holding period:** measured from strategy start (`i − start_i`), not the
   lot's purchase date. Late in the sample every harvest is priced at 15% LT even
   for recently-purchased lots — understates tax value vs reality in long windows.
3. **Carryaware cap never bound** on the documented window — the mode's distinctive
   gate is untested in the reported numbers.
4. **`main()` trims equity** from the first active-weight date — figures are quoted
   from first live date, not from panel start.

## 10. Pseudocode

```
INPUT: daily adjusted-close panel P
px = P[10 pair tickers].dropna(how="all")
start_i = first index where all 10 valid; buy 1/5 wealth of primary per sleeve
for each trading day i >= start_i:
    if rebuy_30d: execute due rebuys (queue i+25), daily
    if month-end:
        for each sleeve s:
            if carryaware and carryforward >= 5*(50000+3000): skip
            if (price-cost)/cost <= -threshold:
                if econ_filter and not (tax_value > spread+opp_cost): skip
                harvest per §4 (pair-swap | bank-to-carryforward | park-30d)
    if carryaware and December month-end: apply gains budget + $3k limit; reinvest
    port_val = sum(sleeve MV) + parked cash; B[i] = sleeve MV / port_val
B[:start_i] = 0
X = pct_change gross returns
```

**Maintenance:** logic/threshold/universe/rebalance/data changes → update the
docstring sections per the file's maintenance note.
