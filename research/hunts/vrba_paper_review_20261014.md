# Vrba Paper Review: Feb 2013 "Improving on Buy and Hold: Updated Model Description"

**Date:** October 14, 2026
**Paper:** Georg Vrba, P.E., "Improving on Buy and Hold: Updated Model Description," February 2013
**File:** `docs/literature/Improving-on-Buy-and-Hold-Model-Desription-2-27-13.pdf`
**Implementation:** `strategy_vrba.py` (LABELED RECONSTRUCTION)

---

## Executive Summary

The February 2013 paper is an **UPDATE** to the August 2010 paper that our
implementation was built from. The 2013 version contains significant changes
to the signal logic, particularly:

1. **Type A sell mechanism completely changed**: 2010 used a fixed 13-week
   delay after basic sell; 2013 uses a 30-day Commodity Channel Index (CCI)
   trigger (must exceed 100 for 3 days, within 65 days of basic sell).
   **Our implementation still uses the 2010 fixed-delay method. This is the
   largest deviation.**

2. **Appendix C signal dates are different**: The 2013 paper has updated
   signal dates (several dates changed, new signals through 2013 added).
   Our `APPENDIX_C` list is from the 2010 paper.

3. **One confirmed bug**: Type C buy condition is inverted
   (`> 0.005` instead of `< 0.005`).

4. **One wrong lookback**: Type A buy Fed Funds uses 20-month high, but
   paper specifies 5-year high.

5. **Missing alternative condition**: Basic sell has a real-rate alternative
   (avg yields minus inflation < -1.00%) that we don't implement.

6. **RFE (RecessionAlert)**: New in 2013, but it's a paid subscription
   service — cannot be freely replicated. Paper shows it adds only
   0.19-0.28%/yr, so low priority.

---

## 1. Exact Signal Criteria from Appendix A (2013 Paper)

### Data Transforms
- `WLI_used = (WLI - 50) / 10`
- `WLIg_used = (WLIg / 200 + 1)` — values >1 = positive growth, <1 = negative

### EMAs (daily, alpha values)
| Variable | Alpha | Approx N |
|----------|-------|----------|
| EMA(FRR2-10) | 0.015 | 133 |
| EMA(SPX) | 0.050 | 39 |
| Long EMA(WLI) | 0.010 | 199 |
| Short EMA(WLI) | 0.100 | 19 |
| Long EMA(WLIg) | 0.050 | 39 |
| Short EMA(WLIg) | 0.400 | 4 |

EMA formula: `EMA_t = EMA_{t-1} + α × (value_t - EMA_{t-1})`

### Slopes (change over N trading days)
1. 35-day slope of [EMA of S&P500] (dollar change)
2. 20-day slope of [long EMA of WLI] (as ratio)
3. 20-day slope of [long EMA of WLI + 1] (as ratio; >1 = positive)
4. 5-day slope of [long EMA of WLIg + 1] (as ratio)
5. 20-day slope of [long EMA of WLIg + 1] (as ratio)
6. 120-day slope of [long EMA of WLIg + 1] (as ratio)

### SELL SIGNALS

#### Basic Sell Signal
Generated when ALL of the following simultaneously apply:

1. The [short EMA of WLIg+1] moves below the [long EMA of WLIg+1] **while**
   the [long EMA of WLIg+1] still shows positive growth but is **steadily
   declining**, AND
2. The EMA of FRR2-10 is at or below 1.00 (yield curve inversion),
   **OR** the average of (3-month T-Bill, 2-year, 10-year yields) minus
   the annual inflation rate is less than -1.00%, AND
3. X > max(X over preceding 130 days) - 0.5%, where
   X = max(FFR over preceding 130 days) - min(FFR over preceding 650 days)

#### Type A Sell Signal
Generated **after** a basic sell signal:
- When, for the first time after the basic sell, the day after the
  oscillator level derived from a **30-day CCI calculation** for the S&P 500,
  **scaled with an inverse factor of 0.015**, exceeded **100 for 3 days
  in succession**, but **not later than 65 days** after the basic sell.

- A sell signal will NOT be generated if a new buy signal appears after
  the basic sell but before the Type A sell occurs.

#### Type B Sell Signal
Generated when:
- A basic sell signal was previously generated, AND
- The 5-day slope of [long EMA of WLIg+1] falls below the 20-day slope
  of [long EMA of WLIg+1].

#### Type C Sell Signal
Generated when:
- The 120-day slope of [long EMA of WLIg+1] slopes downward and initially
  passes through 1.015, AND
- Within a 1-year period this slope subsequently passes through 0.980, AND
- Just before the signal date, the market is in a modestly rising trend:
  35-day slope of [EMA of S&P500] > 0.005 × [EMA of S&P500].

**OR** when the RecessionAlert RFE level rises above 2.

### BUY SIGNALS

#### Type A Buy Signal
Generated when:
- The [short EMA of WLIg], after having formed a bottom, moves from
  negative growth to positive growth AND moves above the [long EMA of WLIg]
- The [short EMA of WLIg] must be < 1.000
- The 20-day slope of [long EMA of WLIg+1] must be > 1.000
- The 20-day slope of [long EMA of WLI] must be negative or flat
- The [short EMA of WLI], after having bottomed out, moves upwards again
- The Fed Funds Rate must have fallen at least 2.50% from a previous high,
  where the previous high is considered over the **preceding 5-year period**
- Later Type A buys within 100 days of an initial Type A buy are eliminated

#### Type B Buy Signal
Generated when:
- Conditions for Type A buy are met, **except** the Fed Funds Rate
  condition is omitted, AND
- The EMA of FRR2-10 is > 1.050, AND
- The 20-day slope of [long EMA of WLI+1] must be > 1.000

#### Type C Buy Signal
Generated when:
- The 120-day slope of [long EMA of WLIg+1] is **greater than**
  the [long EMA of WLIg], AND
- This slope is between 1.010 and 0.975 (i.e., 0.975 < slope < 1.010), AND
- The [short EMA of WLIg] minus the [long EMA of WLIg] is > -0.005

---

## 2. Comparison: Paper vs Implementation

### ✅ CORRECT

| Item | Paper | Implementation | Status |
|------|-------|----------------|--------|
| EMA alphas (all 6) | 0.015, 0.050, 0.010, 0.100, 0.050, 0.400 | Match exactly | ✅ |
| EMA formula | `EMA_t = EMA_{t-1} + α(x_t - EMA_{t-1})` | `ewm(alpha=..., adjust=False)` | ✅ |
| WLIg transform | `(WLIg/200 + 1)` | Applied to proxy | ✅ |
| FRR formula | `{[(1+i10)^10/(1+i2)^2]^(1/8)-1}/i10` | `_frr_2_10()` matches | ✅ |
| Type B sell trigger | 5d slope crosses below 20d slope | Crossing logic implemented | ✅ |
| Type C sell (WLIg part) | 120d slope down through 1.015, then 0.980 within 1yr | Implemented with 252-day window | ✅ |
| Type C sell (trend filter) | 35d slope of EMA(SPX) > 0.005 × EMA(SPX) | Implemented | ✅ |
| Type A buy (WLIg cross) | Short crosses above long, < 1.000 | Implemented | ✅ |
| Type A buy (slopes) | 20d WLIg slope > 1.0, 20d WLI slope ≤ 1.0 | Implemented | ✅ |
| Type A buy (100d elim) | Eliminate within 100 days | `ELIM_DAYS = 100` | ✅ |
| Type B buy (FRR) | EMA(FRR) > 1.050 | `FRR_BUYB = 1.050` | ✅ |
| Type B buy (WLI slope) | 20d slope of [WLI+1] > 1.000 | Implemented | ✅ |

### ❌ WRONG / DEVIATIONS

#### [BUG-1] Type C Buy: Inverted Gap Condition
**Paper:** "[short EMA of WLIg] minus the [long EMA of WLIg] must be
greater than -0.005"
→ `short - long > -0.005`
→ `long - short < 0.005`

**Implementation** (line ~615):
```python
and (ema_wlig_l.iloc[i] - ema_wlig_s.iloc[i]) > 0.005
```
→ `long - short > 0.005`

**This is inverted.** The paper requires the EMAs to be CLOSE together
(gap < 0.005); the code requires them to be FAR apart (gap > 0.005).
**Fix:** Change `> 0.005` to `< 0.005`.

#### [BUG-2] Type A Buy: Fed Funds Lookback Wrong
**Paper:** "the previous high being considered over the **preceding 5 year
period**"

**Implementation** (line 469):
```python
ff_max_20m = fed_d.rolling(420, min_periods=200).max()  # ~20 months
```

420 trading days ≈ 20 months, not 5 years (which is ~1260 trading days).
**Fix:** Change to `rolling(1260, min_periods=600)`.

#### [GAP-1] Type A Sell: CCI Trigger Not Implemented (2013 Update)
**2010 Paper:** Type A sell fires 13 weeks after basic sell (fixed delay).

**2013 Paper (THIS PAPER):** Type A sell fires when "the day after the
oscillator level derived from a **30-day CCI calculation** for the S&P500,
scaled with an inverse factor of 0.015, exceeded 100 for 3 days in
succession, but not later than 65 days" after the basic sell.

**Implementation:** Still uses `SELLA_LAG_WEEKS = 13` (fixed 65-trading-day
delay from the 2010 version).

**This is the largest deviation from the 2013 paper.** The CCI-based
trigger is more responsive than a fixed delay. However, implementing it
requires:
1. 30-day CCI calculation for S&P 500 (formula in Appendix D, but the
   "oscillator level... scaled with an inverse factor of 0.015" needs
   careful interpretation)
2. The 3-day succession rule
3. The 65-day cutoff

The paper's Appendix D gives the CCI formula but the "scaled with an
inverse factor of 0.015" phrasing is ambiguous. This needs careful
reading before implementation.

#### [GAP-2] Basic Sell: Missing Real-Rate Alternative
**Paper:** "the EMA of the Forward Rate Ratio FRR2-10 is at or below 1.00
(indicating an inversion of the yield curve), **or if the average of the
3-month T-Bill, 2-year and 10-year T-Note yields minus the annual inflation
rate is less than -1.00%**"

**Implementation:** Only checks `ema_frr <= 1.00 or ema_frr > 1.175`.
The real-rate alternative (`avg(yields) - inflation < -1.00%`) is NOT
implemented.

**Fix:** Add CPI inflation from FRED (CPIAUCSL, YoY change) and check:
```python
real_rate = (tb3m + i2 + i10) / 3 - infl_yoy
# basic sell if: ema_frr <= 1.00 or real_rate < -0.01
```
Note: The `> 1.175` (abnormally steep) condition in our code is from the
2010 paper, not the 2013 paper. The 2013 paper replaced it with the
real-rate alternative. Should we keep 1.175 or replace with real-rate?
The 2013 paper is the update, so the real-rate condition supersedes.

#### [GAP-3] Basic Sell: Fed Funds Range Condition Simplified
**Paper:** "when X is greater than the maximum of X over the preceding
130 days – 0.5%, where X = the maximum Federal Funds Rate (FFR) over the
preceding 130 days minus the minimum FFR over the preceding 650 days."

This is a condition on the **RANGE** of Fed Funds (max130 - min650),
requiring the range to be near its own 130-day high (within 0.5%).
The intuition: the Fed has been actively moving rates (wide range).

**Implementation:**
```python
and fed_d.iloc[i] > ff_max_6m.iloc[i] - FF_DROP_SELL
```
This checks if the **current rate** is within 0.5% of its 6-month high.
This is NOT the same as the paper's range-based condition.

**Fix:** Implement the paper's X:
```python
ff_max_130 = fed_d.rolling(130, min_periods=65).max()
ff_min_650 = fed_d.rolling(650, min_periods=325).min()
X = ff_max_130 - ff_min_650
X_max_130 = X.rolling(130, min_periods=65).max()
cond = X > X_max_130 - 0.005
```

#### [GAP-4] Appendix C Dates Outdated (2010 vs 2013)
Our `APPENDIX_C` list matches the **2010 paper**, not the 2013 update.
Key differences:

| Date | 2010 Paper | 2013 Paper | Type |
|------|-----------|-----------|------|
| Feb 1969 sell | 04/17/69 | **02/14/69** | A |
| 1973 sell | 10/16/73 | **07/25/73** | A |
| 1978/79 sell | 02/09/79 | **12/08/78** | A |
| 1981 sell | 03/31/81 | **03/17/81** | A |
| 1984/85 buy | 01/23/85 | **09/21/84** | A |
| 1988 buy | 05/25/88 | **03/01/88** | A |
| 1989 sell | 08/10/89 (B) | **06/05/89** (A) | A (not B!) |
| 2007 sell | 05/22/07 (A) | **11/02/07** (C) | C (not A!) |
| 2010 sell | 03/30/10 (C) | **03/08/10** (A) | A (not C!) |

**New signals in 2013 paper** (not in our list):
- 10/15/10 buy A
- 07/07/11 sell A
- 12/08/11 buy A
- 07/05/12 sell A
- 08/01/12 buy A
- 02/22/13 invested (still in market)

**Action:** Update `APPENDIX_C` to the 2013 dates.

#### [GAP-5] RFE Not Implemented (Expected - Proprietary)
The 2013 paper adds RecessionAlert's RFE level as a Type C sell trigger
(RFE > 2). RFE is a paid subscription service; cannot be freely replicated.

**Paper's own data** (Appendix B) shows RFE adds only 0.19-0.28%/yr to
returns. Low priority; document as a known limitation.

### ⚠️ QUESTIONABLE / NEEDS REVIEW

#### [Q-1] "Steadily Declining" Interpretation
**Paper:** "[long EMA of WLIg+1] still shows positive growth but which is
**steadily declining**"

**Implementation:** Checks `ema_wlig_l[i] < ema_wlig_l[i-1]` (single-day
decline).

A single-day dip may not capture "steadily declining." Consider requiring
N consecutive declines (e.g., 5 days) or a negative slope over a window.
However, the paper doesn't define "steadily," so any threshold is OUR SPEC.
The current 1-day check is the most permissive interpretation.

#### [Q-2] Type C Buy: Slope vs Level Comparison
**Paper:** "the 120-day slope of the [long EMA of WLIg+1] is greater than
the [long EMA of WLIg]"

This compares a **slope** (a ratio around 1.0, e.g., 1.005) to a **level**
(WLIg around 1.0, e.g., 1.02). Dimensionally odd, but that's what the
paper says. Our implementation does `s120 > ema_wlig_l` literally.

This might be a paper typo (perhaps meant "greater than 1.0"?), but we
follow the paper literally. Flagged for awareness.

#### [Q-3] FRR Formula at Low Yields
**Paper** (Appendix D): "or a simpler formula which works better at low
yields is FRR2-10 = (5 * i10 – i2) / (4 * i10)"

We use the exact formula. At very low yields (2020-2021), the exact
formula involves dividing by near-zero `i10`, which can be unstable.
The paper suggests the simpler formula "works better at low yields."

**Consider:** Switch to the simpler formula, or use it when i10 < 1%.
This is a judgment call; the paper presents both as valid.

---

## 3. Can FRED Proxies Be Replaced with Real Indicators?

| Paper Input | Our Proxy | Can Replace? | Notes |
|-------------|-----------|--------------|-------|
| ECRI WLI | FRED composite (claims + SPX + spread + permits) | **NO** | ECRI proprietary, never disclosed components |
| ECRI WLIg | Reverse-engineered formula on proxy | **NO** | Depends on WLI |
| FRR2-10 | FRED DGS2/DGS10 (DGS1 pre-1976) | **YES** (already real) | No change needed |
| Fed Funds Rate | FRED DFF | **YES** (already real) | No change needed |
| 3m T-Bill | FRED TB3MS/DGS3MO | **YES** (available) | Needed for [GAP-2] real-rate condition |
| CPI Inflation | Not currently loaded | **YES** (FRED CPIAUCSL) | Needed for [GAP-2] real-rate condition |
| S&P 500 | SPY | **YES** (already real) | Paper used price index; we use SPY (with divs) |
| RecessionAlert RFE | Not implemented | **NO** | Paid subscription service |

**Bottom line:** The WLI/WLIg proxy ([R1/R2]) cannot be replaced — it's the
fundamental limitation of this reconstruction. The FRED proxies for yields,
Fed Funds, and CPI are all real data. The only "proxy" that matters is WLI.

---

## 4. Appendix C Signal Validation

### Paper's Claimed Performance (2013)
- From 10/20/1966: 13.48%/yr (vs 6.61% buy-hold) — 18.06x the return
- From 7/3/1980: 15.06%/yr (vs 8.14% buy-hold)
- From 12/20/1990: 13.78%/yr (vs 7.11% buy-hold)
- From 3/12/2003: 14.00%/yr (vs 6.57% buy-hold)
- Invested 71% of the time (Oct 1966 - Feb 2013)
- Cash earned Fed Funds rate when out of market
- Dividends NOT included

### Our Implementation's Performance
- 8.90%/0.93/-16.68% (2014-2026, SPY/BIL)
- Appendix C signal match: 0/19 (per docstring)

### Why 0/19 Match?
The paper's signals are driven by ECRI's WLI/WLIg. Our FRED composite
proxy has different dynamics:
1. ECRI WLI is a smoothed, proprietary composite; our z-scored proxy is
   noisier and has different turning points
2. The 2013 paper's updated signals (especially the CCI-based Type A
   sells) are not in our implementation
3. Even with perfect logic, the proxy inputs differ from ECRI's inputs

**This is expected and honest.** The docstring correctly labels this as
a LABELED RECONSTRUCTION with 0/19 signal match.

### Would Fixing the Bugs Improve Signal Match?
- [BUG-1] (Type C buy inverted): Would change buy signals, possibly
  improving match on the 3 Type C buys (1983, 1987, 2000)
- [BUG-2] (Fed Funds 5yr vs 20mo): Would change Type A buy timing,
  possibly improving match on the 10 Type A buys
- [GAP-1] (CCI Type A sell): Would change ALL Type A sell dates to match
  the 2013 paper's updated dates
- [GAP-2] (Real-rate alternative): Would add sell signals during periods
  of deeply negative real rates (e.g., 1970s, 2021-2022)

However, the fundamental WLI proxy mismatch means we will never match
ECRI-driven signals exactly. The bugs should be fixed for correctness,
but the signal match will remain low until/unless we get real WLI data.

---

## 5. Prioritized Fix List

### P0 (Bugs - Fix Immediately)
1. **[BUG-1]** Type C buy gap condition inverted (`> 0.005` → `< 0.005`)
2. **[BUG-2]** Type A buy Fed Funds lookback (420d → 1260d for 5 years)

### P1 (2013 Paper Updates - Should Fix)
3. **[GAP-4]** Update `APPENDIX_C` to 2013 dates (affects validation only)
4. **[GAP-2]** Add real-rate alternative to basic sell (needs CPI from FRED)
5. **[GAP-3]** Fix Fed Funds range condition to paper's X formula

### P2 (Major Enhancement - Requires Careful Implementation)
6. **[GAP-1]** Implement CCI-based Type A sell (replaces 13-week fixed delay)
   - Requires interpreting "oscillator level... scaled with inverse factor
     of 0.015"
   - This is the 2013 paper's main innovation for sell timing
   - High impact but needs careful validation

### P3 (Nice to Have)
7. **[Q-3]** Consider simpler FRR formula at low yields
8. **[Q-1]** Strengthen "steadily declining" check (e.g., 5-day confirmation)

### Won't Fix (Documented Limitations)
- **[GAP-5]** RFE: Proprietary subscription service; paper shows minimal
  impact (+0.19-0.28%/yr)
- **[R1/R2]** WLI/WLIg proxy: ECRI proprietary; fundamental limitation

---

## 6. What the Paper Does NOT Provide

1. **CCI scaling details**: "oscillator level derived from a 30-day CCI
   calculation for the S&P500, scaled with an inverse factor of 0.015" —
   the exact transformation from CCI to "oscillator level" is ambiguous.
   Is it `CCI * 0.015`? `CCI / 0.015`? Something else?

2. **"Steadily declining"** definition: No quantitative threshold given.

3. **"After having formed a bottom"** definition: No lookback period
   specified for identifying bottoms in WLIg/WLI EMAs. Our 60-day window
   is OUR SPEC.

4. **WLI/WLIg components**: ECRI has never disclosed these.

5. **RFE calculation**: Proprietary to RecessionAlert.com.

---

## 7. Recommendation

The implementation is a **honest labeled reconstruction** with correct
EMA/slope mechanics, but it implements the **2010 paper's logic**, not the
2013 update. The 2013 paper changed:

1. Type A sell: fixed delay → CCI trigger (major change)
2. Basic sell: added real-rate alternative (moderate change)
3. Signal dates: several updated (validation impact)
4. Added RFE (minor impact, proprietary)

**Recommended path:**
1. Fix P0 bugs immediately ([BUG-1], [BUG-2]) — these are clear errors
2. Update `APPENDIX_C` to 2013 dates ([GAP-4]) — validation accuracy
3. Implement P1 gaps ([GAP-2], [GAP-3]) — closer to paper spec
4. For [GAP-1] (CCI Type A sell): implement as a **separate mode**
   (e.g., `vrba_cci`) rather than replacing the current logic, so we can
   compare both. The CCI interpretation needs validation against the
   paper's 2013 signal dates before making it the default.
5. Keep the WLI proxy ([R1/R2]) — it's the best we can do without ECRI data

**Do not** claim this replicates the paper's 13.48%/yr. The 0/19 signal
match is honest and should remain disclosed until the proxy issue is
resolved (which requires ECRI data we don't have).

---

## Appendix: 2013 vs 2010 Key Differences

| Aspect | 2010 Paper | 2013 Paper (This Review) |
|--------|-----------|-------------------------|
| Type A sell trigger | 13 weeks after basic sell (fixed) | 30-day CCI > 100 for 3 days, within 65 days |
| Basic sell condition | FRR ≤ 1.00 OR FRR > 1.175 | FRR ≤ 1.00 OR real rates < -1.00% |
| Fed Funds (buy) | 20-month high | **5-year high** |
| RFE | Not present | Type C sell when RFE > 2 |
| Signal dates | Through 2010 | Updated + through Feb 2013 |
| Claimed return | 13.31%/yr (1966-2010) | 13.48%/yr (1966-2013) |

---

*Report generated October 14, 2026. Paper: Vrba (2013), "Improving on Buy
and Hold: Updated Model Description." Implementation: `strategy_vrba.py`.*
