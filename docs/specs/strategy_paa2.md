# Implementation Spec — Protective Asset Allocation (PAA), paper-spec breadth rule

**File:** `strategy_paa2.py` (class `PAABreadth`)
**Source:** Wouter J. Keller & Jan Willem Keuning (2016), "Protective Asset Allocation:
A Simple Momentum-Based Alternative for Term Deposits" (SSRN abstract=2759734);
AllocateSmartly write-up "Protective Asset Allocation"
(local: `docs/literature/priority/allocatesmartly-protective-asset-allocation-paa.pdf`).
**Replication status:** verified.
**Spec scope:** the paper-spec `PAABreadth` implementation and its 8 registry modes
(4 ETF + 4 mutual-fund proxy). The same file also contains a legacy coarser
`ProtectiveAssetAllocation` class (8-asset universe, top-3 by 12-month momentum,
100%-to-VFISX gate on negative average momentum) which is preserved unchanged
and is explicitly OUT of scope for this spec.

NOTE (Nov 24, 2026): the legacy `ProtectiveAssetAllocation` class had a
double-warmup defect (run() stripped a 13-month warmup, then 12m momentum
was recomputed on the trimmed panel, losing 12 months). Fixed by computing
momentum before trimming (same panel contract as §8: prepare_panel returns
the panel untrimmed, run() passes trim_warmup=False). Post-Feb-2008
signals bit-identical; window 2008-02-29 → 2007-02-28 — the honest limit
for this universe (DBC Feb 2006 binds) — 7.56%/0.65/−16.98% (was
6.43%/−16.98%, attempt-37). The legacy class remains out of scope for the
breadth-rule sections below.

## 1. Modes

| Mode | Universe | Crash-protection (CP) sleeve destination | Sahm gate |
|---|---|---|---|
| `paa` | ETFs | 100% of CP sleeve → IEF | No |
| `paa_cpr` | ETFs | CP sleeve → higher-momentum of IEF vs BIL | No |
| `paa_sahm` | ETFs | 100% of CP sleeve → IEF | Yes |
| `paa_cpr_sahm` | ETFs | CP sleeve → higher-momentum of IEF vs BIL | Yes |
| `paa_mf` | Mutual-fund proxies | 100% of CP sleeve → VFITX | No |
| `paa_cpr_mf` | Mutual-fund proxies | CP sleeve → higher-momentum of VFITX vs VFISX | No |
| `paa_mf_sahm` | Mutual-fund proxies | 100% of CP sleeve → VFITX | Yes |
| `paa_cpr_mf_sahm` | Mutual-fund proxies | CP sleeve → higher-momentum of VFITX vs VFISX | Yes |

All eight modes share identical signal and weighting logic; they differ only in
the ticker universe (ETF vs verified mutual-fund proxies), where the CP sleeve
goes, and whether the Sahm recession gate is applied. The `_sahm` twins are
generated mechanically from their base modes (same universe, `sahm_gate=True`).

## 2. Universe (exact tickers and roles)

**ETF risk universe (12 assets)** — the momentum-ranked sleeve for `paa`,
`paa_cpr`, `paa_sahm`, `paa_cpr_sahm`:
`SPY, QQQ, IWM, VGK, EWJ, EEM, VNQ, DBC, GLD, HYG, LQD, TLT`
(in this fixed order; order matters only for deterministic tie-breaking, §6).

**ETF crash-protection asset:** `IEF` (iShares 7–10 Year Treasury Bond ETF).
**ETF cash leg:** `BIL` (SPDR Bloomberg 1–3 Month T-Bill ETF) — used only by the
`paa_cpr` / `paa_cpr_sahm` modes as the rotation alternative to IEF.

**Mutual-fund proxy universe (12 assets)** — for `paa_mf`, `paa_cpr_mf`,
`paa_mf_sahm`, `paa_cpr_mf_sahm`, in the same fixed order:
`VFINX, VIGRX, NAESX, VEURX, PRJPX, VEIEX, VGSIX, PCRIX, GC=F, VWEHX, VWESX, VUSTX`
(each the verified proxy of the ETF in the same position; see §14).

**Proxy crash-protection asset:** `VFITX` (Vanguard Intermediate-Term Treasury).
**Proxy cash leg:** `VFISX` (Vanguard Short-Term Treasury) — used only by the
`paa_cpr_mf` / `paa_cpr_mf_sahm` modes as the rotation alternative to VFITX.

Full traded universe = 14 tickers per mode set. If any required ticker is
missing from the input price panel, the implementation raises `ValueError`
(fail loudly — never silently drops a ticker). Per-algorithm ticker roles: each
mode's config carries its own `tickers` dict (and `risk_universe` for proxy
modes); logic never reads ticker literals.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted; e.g. Yahoo
  Finance `auto_adjust=True` closes). All signals and returns are computed from
  these adjusted closes. Mutual-fund proxies use their daily NAV closes.
- **Signal calendar:** signals are computed on the **actual last trading day of
  each calendar month**. This is the last observed trading-day row within each
  calendar month — NOT `resample("ME")`, which can land on a non-trading day.
  (Implementation: group daily rows by calendar month, take the last row of
  each group.)
- **Sahm gate input (sahm modes only):** monthly U.S. unemployment rate
  (`UNRATE`, FRED), via the shared `data/sahm_gate.py` module. See §7.
- **Signal computation uses the full, untrimmed panel:** monthly signals —
  including the 13-month SMA — are computed on the complete daily panel.
  SMA windows for early signals reach into history that predates the first
  all-14-valid date.
- **Track-record trim (applied AFTER signal computation):** the reported
  daily track record is trimmed to start at the first date on which **all 14
  tickers have valid (non-NaN) data**; earlier rows are discarded from the
  track record only, not from signal computation. The computed monthly
  weights are forward-filled onto the trimmed daily index. (No positivity
  check is applied in this class — only non-NaN.)
- **Proxy gold repair (labeled):** Yahoo `GC=F` (the gold proxy) is missing
  3 month-end prints (2002-11, 2003-11, 2004-12; verified by download).
  Proxy modes forward-fill those month-ends (`limit=2`) in
  `_compute_monthly_weights` so the 13-month SMA warmup isn't broken.
  Without this repair, proxy first-live slips to ~2006-01-31. ETF modes
  never take this branch.

## 4. Signal computation (per signal date T)

Let C_i(T) be the month-end close of asset i on signal date T (last trading day
of the month).

**Step 1 — 13-month simple moving average (includes the signal month):**

SMA13_i(T) = (1/13) × Σ_{k=0}^{12} C_i(T−k)

i.e. the mean of the 13 most recent month-end closes ending with and including
T. Requires 13 valid month-end observations; with fewer, MOM is undefined
(see §8 warmup).

**Step 2 — momentum score:**

MOM_i(T) = C_i(T) / SMA13_i(T) − 1

computed for all 14 tickers (12 risk assets + CP asset + cash), though only the
12 risk-asset scores drive the breadth count and ranking.

**Step 3 — breadth count:**

n(T) = #{ i ∈ risk universe : MOM_i(T) > 0 }

Strictly greater than zero. Assets with MOM exactly 0.0 do NOT count.

**Step 4 — crash-protection share:**

- If n(T) ≤ 6: CP%(T) = 1.0 (entire portfolio goes defensive).
- If n(T) ≥ 7: CP%(T) = (12 − n(T)) / 6.

Resulting schedule: n=7 → 83.33%, n=8 → 66.67%, n=9 → 50%, n=10 → 33.33%,
n=11 → 16.67%, n=12 → 0%.

**Step 5 — risk-sleeve ranking:**

Rank the 12 risk assets by MOM_i(T), descending. **Ties are broken
deterministically by universe order** (the fixed order listed in §2; the first
ticker in that order wins the tie). Select the top 6.

**Step 6 — risk-sleeve weights:**

Each of the top-6 assets receives w_i(T) = (1 − CP%(T)) / 6.
The other 6 risk assets receive 0.

## 5. Portfolio construction (per signal date T)

- **Risk sleeve:** as computed in §4 Steps 5–6; total risk-sleeve weight =
  1 − CP%(T).
- **CP sleeve destination:**
  - `paa`, `paa_sahm`, `paa_mf`, `paa_mf_sahm`: the entire CP sleeve goes to
    the mode's CP asset (**IEF** for ETF modes, **VFITX** for proxy modes).
  - `paa_cpr`, `paa_cpr_sahm`: the entire CP sleeve goes to whichever of IEF
    vs BIL has the **higher MOM that month**. Comparison is strict:
    IEF wins iff MOM_IEF(T) > MOM_BIL(T); **ties (including NaN on either
    side) go to BIL (cash)**.
  - `paa_cpr_mf`, `paa_cpr_mf_sahm`: same rule with **VFITX vs VFISX**;
    ties/NaN go to VFISX.
- **Weight invariant:** on every signal date with sufficient history, weights
  across all 14 tickers sum to exactly 1.0 (verified to 1e-10; violation is a
  hard error, not a silent renormalize).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-6 ranking ties | Deterministic: earlier in the §2 universe order ranks higher |
| Breadth count | Strict `MOM > 0`; exactly 0.0 does not count |
| CPR IEF-vs-BIL (VFITX-vs-VFISX) | Strict `>`; tie or missing MOM → cash leg |
| Defensive trigger | `n ≤ 6` (6 counts as defensive) |

## 7. Sahm recession gate (`*_sahm` modes only)

The crash-protection share is multiplied by a binary recession indicator:

CP%_gated(T) = CP%(T) × S(T),  S(T) ∈ {0, 1}

where S(T) is the Sahm Rule state:

- Sahm(T) = (3-month average of UNRATE) − (minimum of that 3-month average
  over the trailing 12 months), computed on monthly UNRATE.
- S(T) = 1 iff Sahm ≥ 0.5 (percentage points), else 0.
- **One-month release lag (no lookahead):** for a signal at month-end T in
  calendar month M, S(T) uses the Sahm value computed through month M−1
  (the latest UNRATE vintage actually published as of T). Missing values
  default to 0 (gate open = no protection).

Effect: the strategy goes defensive only when its own breadth signal fires
**AND** the Sahm Rule signals recession; otherwise the full 100% stays in the
top-6 risk sleeve. When the gate is closed (S=0), CP% becomes 0 even if
n(T) ≤ 6.

## 8. Warmup, validity, and start of track record

- **Warmup is panel-relative, not trim-relative:** the 13-observation SMA is
  computed on the full panel, so the first 12 month-ends *of the input panel*
  have no weights (MOM undefined). The 13-month count is NOT restarted at the
  trim date — SMA windows for the first live signals include pre-trim
  month-end closes.
- A month-end signal is live (non-zero weights) iff **all 12 risk assets have
  valid (non-NaN) MOM** on that date (13 valid trailing month-ends each).
  CP/cash MOM validity does not gate the signal — the CPR comparison sends
  NaN/tie to cash (§5).
- The reported track record starts at the **first date with non-zero weights
  on the trimmed index** (the runner trims leading all-zero rows).
- **ETF modes:** first live month-end **2008-04-30**, first returns
  **2008-05-01** (T+1). Binding constraints: HYG and BIL (both 2007).
- **Proxy modes:** first live month-end **2003-07-31**, first returns
  **2003-08-01** (T+1). Binding constraint: PCRIX (2002-07-01). Verified by
  running the strategy's own `_compute_monthly_weights` on the proxy panel.
- **Panel contract (Oct 18, 2026):** PAA declares its panel contract via
  `Algo.prepare_panel` — the runner hands PAA the FULL untrimmed panel
  (both ETF and proxy modes inherit this). The 13-observation SMA is computed
  on full history; the track record is trimmed to the first all-tickers-valid
  date inside `run_daily_direct` (compute first, trim after). The runner must
  NOT pre-trim: trimming before the SMA is computed destroys the warmup
  history the signal needs.
- Class-level warmup parameter: `min_history_months = 14`.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The portfolio is **fully rebalanced every
  month** on the signal schedule, whether or not positions changed.
- **Signal → execution:** the signal computed from month-end T's close is
  **decision-aligned** (recorded at T) and becomes effective on the **next
  trading day** (T+1). It does NOT earn the return from T's close to T+1's
  close — no lookahead.
- **Between signals:** target weights are held constant (forward-filled) on
  each daily trading day until the next signal date. There is no intra-month
  trading.
- **Daily returns accounting:** portfolio gross return on day d =
  Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)), with w from the previous trading day's
  effective weights (equivalently: weights shifted by one trading day against
  gross returns). The first daily gross-return factor is defined as 1.0.

## 10. Worked example

Suppose at month-end T the 12 risk-asset MOMs (%) are:

| Asset | MOM | Asset | MOM |
|---|---|---|---|
| SPY | +8.2 | VNQ | −4.1 |
| QQQ | +11.5 | DBC | +6.0 |
| IWM | +2.3 | GLD | +9.8 |
| VGK | −1.2 | HYG | +0.4 |
| EWJ | −3.0 | LQD | +1.1 |
| EEM | +5.1 | TLT | −6.7 |

n = #{MOM > 0} = 8 (SPY, QQQ, IWM, EEM, DBC, GLD, HYG, LQD).
n = 8 > 6 → CP% = (12−8)/6 = 66.67%.
Top-6 by MOM: QQQ (11.5), GLD (9.8), SPY (8.2), DBC (6.0), EEM (5.1), IWM (2.3).
Each gets (1 − 0.6667)/6 = 5.556%.
- Modes `paa`, `paa_mf`: CP asset gets 66.67% (IEF / VFITX respectively).
- Modes `paa_cpr`, `paa_cpr_mf`: CP asset or cash per the §5 comparison.
- Sahm modes: if Sahm signals recession → as above; otherwise CP% = 0 and
  each of the top-6 gets 1/6 ≈ 16.67%.
These weights take effect on the next trading day and are held all month.
(For proxy modes, read the left column as the proxy in the same position:
VFINX, VIGRX, NAESX, VEURX, PRJPX, VEIEX, VGSIX, PCRIX, GC=F, VWEHX, VWESX,
VUSTX.)

## 11. Reference results (for validation, not for fitting)

Measured 2026-10-18 via the runner's `--strategy strategy_paa2` path
(strategy-declared panel contract; T+1 execution). End date 2026-10-16
for all modes.

**ETF modes** (2008-04-30 → 2026-10-16):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `paa` | 7.41% | 0.80 | −21.76% |
| `paa_cpr` | 7.16% | 0.93 | −11.55% |
| `paa_sahm` | 10.07% | 0.86 | −20.62% |
| `paa_cpr_sahm` | 10.18% | 0.87 | −20.62% |

**Proxy modes** (2003-07-31 → 2026-10-16):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `paa_mf` | 6.88% | 0.96 | −13.98% |
| `paa_cpr_mf` | 6.47% | 0.92 | −14.09% |
| `paa_mf_sahm` | 8.45% | 0.91 | −17.48% |
| `paa_cpr_mf_sahm` | 8.21% | 0.89 | −17.48% |

**Note on the ETF `paa` figure:** the PAA pilot spec (§11, reviewed v3)
lists 5.69% / 0.72 / −16.12% for `paa`, reproduced by the implementer and
the independent reviewer from standalone harnesses. The runner-measured
7.41% / 0.80 / −21.76% above differs. Investigation (2026-10-18): the
strategy code path is identical with and without the proxy-mode changes
(verified by stash test); both pandas 2.2.3 and 2.3.3 produce the runner's
figure; the panel index is unchanged by the proxy tickers. The discrepancy
appears to be in the standalone harnesses used for the pilot, not in the
strategy or the runner. The runner is the authoritative path for library
results — the figures above are what the library reports. The pilot spec's
§11 should be re-examined against the runner path.

**History:** figures predating Oct 2026 (7.04% / 0.75 / −21.38% from
`data/paper_algorithm_map.csv`) predate the Oct 13 T+1 execution-timing fix
— do not use.

## 12. Known deviations from the paper / write-up

1. **Cash proxy:** the paper's CPR variant used SHY; AllocateSmartly replaced
   it with "cash" ≈ 3-month T-bill rate. This implementation uses **BIL**
   (1–3 month T-Bill ETF) as the cash leg (VFISX for proxy modes).
2. **Execution timing:** the write-up describes trading "at the close" of the
   signal day; this implementation applies the signal from the **next trading
   day** (library-wide no-lookahead convention).
3. **Tie-breaking:** the paper does not specify tie handling; this
   implementation breaks top-6 ties by fixed universe order and sends CPR
   ties to cash.
4. **Sahm-gated modes** (`*_sahm`) are a library extension (Oct 2026
   research), not part of Keller & Keuning (2016).
5. **Mutual-fund proxy modes** (`*_mf`) are a library extension (Oct 2026
   research), not part of Keller & Keuning (2016). See §14 for the
   fidelity caveats.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 14 tickers, calendar trading days
M = actual last trading day of each calendar month in P   # full panel — NOT pre-trimmed (§3)
for each signal date T in M (in chronological order):
    if fewer than 13 month-ends ≤ T:  emit zero weights; continue
    for each ticker i: SMA13[i] = mean(C[i] over last 13 month-ends incl. T)  # windows may reach into pre-trim history
    for each ticker i: MOM[i] = C[i](T)/SMA13[i] − 1
    if any of the 12 risk MOMs is NaN:  emit zero weights; continue
    n = count of risk MOMs strictly > 0
    CP = 1.0 if n ≤ 6 else (12 − n)/6
    if mode is sahm-gated: CP = CP × SahmState(T)                # §7
    top6 = 6 risk assets with largest MOM (ties → earlier in §2 order)
    w[i] = (1 − CP)/6 for i in top6; 0 otherwise
    if CP > 0:
        dest = CP asset                                          # paa, paa_sahm, paa_mf, paa_mf_sahm
        dest = CP asset if MOM[CP] > MOM[cash] else cash          # cpr modes (§5)
        w[dest] = CP
    assert sum(w) == 1.0  (tolerance 1e-10)
    emit w as target weights for signal date T
# Trim AFTER signal computation (§8):
S = first date on which all 14 tickers are non-NaN
keep the full monthly-weights series (incl. pre-trim month-ends) for forward-fill;
restrict the daily track record to dates ≥ S, forward-filling each day from the
latest month-end ≤ that day (leading all-zero rows are trimmed by the runner)
each month's weights take effect from the next trading day and are held constant
until the next signal
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

## 14. Mutual-fund proxy universe (research extension)

The `_mf` modes substitute verified mutual-fund (or futures, for gold)
proxies for the ETFs, in the same 12-position order. Full verified table
with earliest downloadable dates: `docs/MUTUAL_FUND_PROXIES.md`.

| Pos | ETF | Proxy | Earliest verified | Fidelity note |
|---|---|---|---|---|
| 1 | SPY | VFINX | 1980-01-02 | S&P 500 — near-identical |
| 2 | QQQ | VIGRX | 1992-10-30 | Large-cap growth (QQQ is Nasdaq-100) |
| 3 | IWM | NAESX | 1980-01-02 | Small-cap blend |
| 4 | VGK | VEURX | 1990-06-18 | Europe |
| 5 | EWJ | PRJPX | 1991-12-27 | **Active** fund, not an index tracker |
| 6 | EEM | VEIEX | 1994-05-04 | Emerging markets |
| 7 | VNQ | VGSIX | 1996-05-13 | US REITs |
| 8 | DBC | PCRIX | 2002-07-01 | **Binding constraint**; TIPS-collateralized total return, not spot |
| 9 | GLD | GC=F | 2000-08-30 | No mutual fund exists; 3 month-ends forward-filled (labeled, §3) |
| 10 | HYG | VWEHX | 1980-01-02 | High-yield corporate |
| 11 | LQD | VWESX | 1980-01-02 | **Duration mismatch:** ~13y vs ~8y |
| 12 | TLT | VUSTX | 1986-05-19 | Long Treasury |
| CP | IEF | VFITX | 1991-10-28 | Intermediate Treasury |
| Cash | BIL | VFISX | 1991-10-28 | **Duration mismatch:** 1–5y vs 1–3mo |

**Result:** proxy first-live 2003-07-31 vs ETF 2008-04-30 — ~4 years
9 months of extra history. The proxy modes are a research extension for
longer-history analysis, not a replacement for the published PAA modes.
