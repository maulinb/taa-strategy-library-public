# Implementation Spec — Defense First + Zweig Thrust Kicker

**File:** `strategy_dfzweig.py` (class `DefenseFirstZweig`)
**Source:** ORIGINAL COMBINATION (Oct 2026) — Carlson "Defense First"
(Carlson 2025, SSRN) + Zweig Breadth Thrust (Zweig 1986, "Winning on Wall
Street"). The 63-trading-day override window is OUR combination spec
(labeled).
**Replication status:** original research (combination of two published
systems).
**Spec scope:** the `DefenseFirstZweig` class and its single registry mode
(`df_zweig`). The base strategy (`DefenseFirstExact`,
`strategy_defensefirst.py`) and the thrust primitive (`thrust_signal`,
`EMA_SPAN`, `strategy_zweig.py`) are documented here as consumed, not
re-specified — but a builder needs their exact behavior, so both are
included below.

## 1. Modes

| Mode | Base | Overlay |
|---|---|---|
| `df_zweig` | Defense First exactly (Carlson 2025) | Zweig thrust → 100% SPY for 63 trading days |

Single mode. The registry entry declares only the `equity: SPY` ticker role
(thrust signal asset + override target); the base strategy is constructed
internally as `DefenseFirstExact.from_registry("defensefirst_standard")`
with its own 6-ticker universe.

## 2. Universe (exact tickers and roles)

Base (Defense First) universe, all Yahoo daily closes:

| Role | Ticker | Use |
|---|---|---|
| defensive pool | `TLT` | Ranked defensive sleeve (intentional PDBC proxy is DBC, not TLT) |
| defensive pool | `GLD` | Ranked defensive sleeve |
| defensive pool | `DBC` | Ranked defensive sleeve (intentional PDBC proxy) |
| defensive pool | `UUP` | Ranked defensive sleeve |
| `hurdle` | `BIL` | Absolute-momentum hurdle for each defensive slot |
| `fallback` | `SPY` | Receives a slot's weight when the slot fails the BIL hurdle; also the thrust signal asset and override target |

`DATA_SOURCES` declares `BIL, DBC, GLD, SPY, TLT, UUP`. The overlay adds no
tickers.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`) for all
  six tickers, passed through to the base strategy's `run()`.
- **No macro, no FRED, no external files.** The thrust is computed from SPY
  daily closes alone (the SPY up-day proxy — see §7).
- **Defense First does NOT forward-fill** before computing month-end
  momentum: momentum uses actual observed prices.
- `run()` does **not** strip the panel itself; the base `run()` handles its
  own warmup (first executable signal).

## 4. Signal computation — base: Defense First (per month-end T)

At the close of the last trading day of each calendar month:

**Step 1 — momentum.** For TLT, GLD, DBC, UUP, and BIL (the hurdle), compute
the 1/3/6/12-month momentum score:

score_i(T) = (r1_i + r3_i + r6_i + r12_i) / 4

where rN_i is the N-month total return to month-end T (equal-weighted
average of the four horizons). Computed on actual month-end closes (no
forward-fill). SPY needs no momentum score (fallback only).

**Step 2 — rank.** Sort the four defensive assets by score, descending.
Ties: the code pre-sorts tickers alphabetically (`sorted(pool)`) and then
does a *stable* descending sort by score, so **exact ties break
alphabetically (DBC < GLD < TLT < UUP)**. NaN scores sort as −inf (rank
last).

**Step 3 — allocate 40/30/20/10.** Rank 1 → 40%, rank 2 → 30%, rank 3 →
20%, rank 4 → 10%.

**Step 4 — BIL hurdle.** For each ranked slot: if the asset's score is
**strictly less than** BIL's score (both non-NaN), the slot's weight goes to
**SPY** instead. Equality passes the hurdle (spec says "less than"). If
either score is NaN, the slot stays with the defensive asset.

**Step 5 — invariant.** Each month-end row must sum to exactly 1.0
(`np.isclose`, atol=1e-10) or the base raises `ValueError`.

The base emits Convention-A daily weights B_d[t] = weights decided at close
t (runner applies the one-day lag).

## 5. Portfolio construction — thrust override

On top of the base daily weights B (base_res.B), the Zweig overlay rewrites
whole days:

- Compute the thrust boolean series on SPY (see §7), reindexed to B's
  index (NaN → False).
- For each thrust date d at position i in B's index: set
  `override[i : min(i+63, len−1)+1] = True` — i.e., the thrust day plus the
  next 63 trading days (up to 64 trading days total), clipped at the end of
  the index. Overlapping thrusts merge (the union is taken).
- On override days: the entire row is set to **100% SPY**, 0% elsewhere —
  regardless of the base's ranks (catching the early rally that momentum
  needs months to recognize).
- On non-override days: the base's weights are unchanged.
- If the base is already 100% SPY on an override day, the override is a
  no-op (flagged assumption A3).

The gross-return panel X is the base's X (all six tickers). The result's
`mode` is set to `df_zweig`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Defensive rank ties | Alphabetical ticker order (stable sort: DBC, GLD, TLT, UUP) |
| NaN momentum score | Sorts as −inf (ranks last); a NaN-score slot keeps its defensive asset (hurdle needs both scores non-NaN) |
| BIL hurdle | Strict `<`: score < BIL-score → SPY; equality stays defensive |
| Thrust condition | `rolling10.min(EMA) < 0.40` strict; `EMA > 0.615` strict |
| Override window | Thrust day + 63 following trading days (64 days), clipped at index end; overlaps union |
| Override vs base | Override always wins (except no-op when base already 100% SPY) |

## 7. Zweig thrust overlay — the kicker (detail)

The thrust detector (imported from `strategy_zweig.py`: `EMA_SPAN = 10`,
`thrust_signal`):

1. `up(d)` = 1.0 if SPY's daily return on day d > 0, else 0.0
   (**SPY up-day proxy** — a labeled proxy for NYSE advances/declines;
   there is no free daily NYSE A/D feed).
2. `ratio` = 10-day rolling **mean** of `up` (min_periods=10).
3. `ema` = 10-day EMA (`ewm(span=10, adjust=False)`) of `ratio`.
4. Thrust fires on day t iff `min(ema[t−9..t]) < 0.40` **and**
   `ema[t] > 0.615` — the EMA moved from below 0.40 to above 0.615 within
   10 trading days.

**Implementation note (builder-critical):** this file applies a 10-day
rolling mean *and then* a 10-day EMA (double smoothing). `strategy_zweig.py`
itself removed the pre-smoothing in Oct 2026 and now applies a *single*
10-day EMA to the raw up-day indicator — so this overlay's thrust dates
differ (lag more) than the standalone `zweig_thrust` mode's. Replicate the
double smoothing exactly as coded here, not the single-EMA path.

**Our-spec choices (flagged):** the 63-trading-day override window (Zweig's
own hold is 11 months / 231 trading days; we use ~3 months as a "kicker" so
Defense First resumes); thrusts computed on daily closes, override applied
to the same signal-date grid the base uses (runner's shift(1) then executes
T+1 — consistent after the Oct-13 Convention-A fix).

## 8. Warmup, validity, and start of track record

- **Base warmup:** 12 months of actual month-end closes for
  TLT/GLD/DBC/UUP/BIL (the 12m momentum leg). The base raises if no month
  has valid momentum for all five; the first executable signal trims the
  daily weights (`first_active`).
- **Thrust warmup:** 10d rolling mean + 10d EMA + 10d lookback ≈ 25 trading
  days of SPY history — negligible next to the base's 12 months.
- Reference track record starts **2008-05-30** (UUP-inception strip +
  12m momentum warmup).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The runner's pre-trim binds on UUP's inception (2007-12-05), which
  is exactly the binding date of the base strategy's own 12-month warmup:
  the first valid momentum month-end is Dec 2008 whether the panel is
  trimmed or not. The thrust's ~25-day warmup is satisfied immediately
  post-trim. No warmup history is destroyed (bucket (a) in
  `pretrim_analysis.md`).

## 9. Rebalance schedule and execution timing

- **Base rebalance:** monthly, on the last trading day of each calendar
  month; the full 40/30/20/10 (or SPY-fallback) allocation is re-applied
  every month.
- **Overlay:** the thrust override is evaluated daily but changes weights
  only on thrust events (step-function 100% SPY windows).
- **Signal → execution:** Convention A throughout — B_d[t] = weights
  decided at close t; the runner's `B.shift(1)` applies the single one-day
  execution lag (T+1). The base and the overlay share the same signal-date
  grid (consistent since the Oct-13 fix).
- **Between signals:** base weights forward-filled daily; override windows
  hold 100% SPY constant (no drift — the row is rewritten, not compounded).
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

Suppose at month-end T the 1/3/6/12-average momentum scores are:
TLT +2.1%, GLD +5.4%, DBC −1.2%, UUP +0.8%, BIL +1.5%.
Rank: GLD (40%), TLT (30%), UUP (20%), DBC (10%).
Hurdle vs BIL (+1.5%): DBC (−1.2% < 1.5%) → its 10% slot goes to SPY;
UUP (0.8% < 1.5%) → its 20% slot goes to SPY; GLD, TLT pass.
Base allocation: GLD 40%, TLT 30%, SPY 30%.
If a Zweig thrust fired 20 trading days ago (within the 63-day window),
the whole row is instead **100% SPY**; otherwise the base row above stands.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — Oct 17, 2026 full-library run
(runner path, T+1 execution, window 2008-05-30 → 2026-10-16):

- `df_zweig`: **9.76% CAGR / 0.83 Sharpe / −39.29% MaxDD**

For reference, the standalone Defense First base measured 9.40% / 0.93 /
−24.05% (2008-06-02 → 2026-10-08, docstring). The kicker's −39.29% MaxDD
is *deeper* than the base's −24.05%: the 100%-SPY override concentrates
into equity precisely around volatile bottoms, so the combination's
drawdown exceeds either component's — a documented cost of the kicker
design. (Docstring status: "not yet validated" — the CSV figures above are
the current reference.)

## 12. Known deviations from the paper / write-up

1. **Thrust proxy:** NYSE A/D replaced by the SPY up-day proxy (labeled;
   `strategy_zweig.py` A1). No free daily NYSE breadth feed exists.
2. **Double smoothing:** this file's thrust path (10d SMA → 10d EMA) differs
   from the standalone Zweig mode's single-EMA path (Oct 2026 change) —
   replicate this file's path, not the other file's.
3. **Override window:** 63 trading days is our spec (Zweig's own is 11
   months).
4. **DBC as PDBC proxy:** inherited from the base (intentional, Allocate-
   Smartly convention).
5. **Execution timing:** T+1 (library convention).

## 13. Pseudocode

```
INPUT: daily adjusted closes P for TLT, GLD, DBC, UUP, BIL, SPY
BASE (monthly, last trading day T of each month):
    for i in {TLT,GLD,DBC,UUP,BIL}: score[i] = mean(r1[i],r3[i],r6[i],r12[i])   # actual month-end closes, no ffill
    ranked = defensives sorted by score desc (ties → alphabetical)
    slots: rank1→40%, rank2→30%, rank3→20%, rank4→10%
    for each (slot, asset): w[asset or SPY] += slot_weight
        (SPY iff score[asset] < score[BIL], both non-NaN)
    assert sum == 1.0 (1e-10)
    B_base = monthly rows forward-filled to daily (Convention A)
OVERLAY (daily):
    up(d) = 1 if SPY_ret(d) > 0 else 0
    ema = EMA10( SMA10(up) )                       # double smoothing — replicate exactly
    thrust(t) = (min(ema[t-9..t]) < 0.40) and (ema[t] > 0.615)
    override = union over thrust dates d of [d, d+63 trading days]
    B_out = B_base;  B_out[override] = 100% SPY
RESULT: AlgoResult(X = base gross returns, B = B_out), runner applies B.shift(1)
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
