# CarverTrend — implementation spec

Sandbox file: `research/sandbox/sandbox_strategy_carvertrend.py`
(SELF_LOADING-style `CarverTrend(Algo)` overriding `run()`; Rob
Carver's published systems, ETF-panel adaptation; PARTIAL — HOLD;
not promoted.)
Build report: `goals/full-strategy-library-run-and-ranked-results/
hidden_files/carver_build_2026-11-24.md` (rules as pinned, forecast
diagnostics, grades vs controls).
Literature: `docs/literature/web/carver/` (source.md indexes the
blog captures and the verbatim ch. 15 config).

## 1. Data

`data/taa_prices.csv` adjusted closes, truncated to 2026-11-19
(last settled close), all-NaN rows dropped, forward-filled, then
restricted to the common valid period of the universe (no
zero-filling through warmup). Universe = the ch. 15 futures mapped
to panel ETFs (deviation D1): SHY (SOFR), IEF (US10), IEV
(EUROSTX), VIXY (V2X), CORN (CORN). MXP dropped — no panel series.
Common start 2011-01-04 (VIXY); first positions after a 300-session
warmup, 2012-03-14.

Instrument weights (published ch. 15 weights renormalised over the
kept 0.765): SHY 0.153, IEF 0.153, IEV 0.261, VIXY 0.128, CORN 0.305.

## 2. Shared machinery

- Daily returns r_i; robust vol σ_d,i = 0.7·EWMA₃₅(√r²) +
  0.3·EWMA₂₅₆₀(√r²), min 10 obs (D3). Annualised σ = 16·σ_d
  (256 business days, Carver's convention).
- EWMAC scaled forecast per rule (lf, ls, scalar):
  ((EWMA_lf(P) − EWMA_ls(P)) / P) / σ_d × scalar, capped ±20.
  Scalars (book table 49): 2/8: 10.6, 4/16: 7.5, 8/32: 5.3,
  16/64: 3.75, 32/128: 2.65, 64/256: 1.87.
- Combined forecast: Σ w_rule · capped_rule × FDM, re-capped ±20.
- Continuous sizing: B_i = (F_i/10) × IDM 1.89 × instr weight ×
  vol target 0.20 / σ_ann,i. Weights are exposures (can exceed 1,
  can be negative); B(t) earns the t→t+1 return (next-close
  convention, gross, 0 bps — D6).

## 3. Modes

### carver_simple (Starter System, Leveraged Trading ch. 6)
Per instrument, a daily state machine:
- Signal: sign(SMA16 − SMA64) (binary).
- Entry (when flat): if signal ≠ 0 and signal ≠ direction of the
  previous closed trade → enter at size frozen from entry-day
  values: IDM × w_i × 0.20 / σ_ann(entry) (D5). Stop gap frozen:
  8 × σ_d(entry) × P(entry) price points (= 0.5 annual vol).
- While in a trade: track high/low-water mark; exit to flat on the
  day the price crosses HWM − gap (long) / LWM + gap (short).
  Stop-only exit — a flipped crossover does NOT close a trade
  (published code; June 2022 post's Oct-2021 example).
- No dynamic vol control, no dynamic stop (the book's simple
  version).

### carver_ewmac_multi
All six EWMAC rules, equal forecast weights (Carver's EWMACX
convention), FDM 1.22 — computed once by his formula
1/√(w′Rw) from the pooled forecast-correlation matrix over this
universe (w′Rw = 0.677) and frozen (D4). Continuous sizing.

### carver_ch15_trend
The ch. 15 system's trend sleeve: EWMAC 16/64, 32/128, 64/256 with
published weights 0.21/0.08/0.21 renormalised to 0.42/0.16/0.42
(carry's 0.50 excluded — D2), published FDM 1.31 retained,
continuous sizing.

## 4. Deviations from the source systems

D1 universe mapping + MXP dropped + VIXY for V2X; D2 carry
excluded (no roll yield in an ETF panel); D3 vol on returns rather
than price units (algebraically identical normalisation); D4 equal
weights + formula-estimated FDM for the six-rule blend; D5 starter
size = continuous-system size at |F| = 10, frozen at entry; D6 no
buffering/costs/rounding (gross; turnover reported); D7 the
Dec-2021 "reduce momentum when vol is historically high" overlay
not implemented. Full text in the strategy docstring.

## 5. Grading convention (build report)

Window 2012-03-14 → 2026-11-19 for every mode and control.
Controls: SPY buy-and-hold; plain 10-month trend (equal weight
over the same five ETFs, long/flat by own 10-month SMA, monthly
decisions). Internal-consistency checks: mean |combined F|
(target ≈ 10), share of instrument-days at the ±20 cap, one-way
annualised turnover (Σ|ΔB|/2), realised portfolio vol vs the 20%
target, per-instrument P&L contribution. Gross of costs
throughout.
