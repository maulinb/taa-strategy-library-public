# Crisis Detection Analysis: 17-Signal Crowd HAA Redundancy

## Question
The 17-signal crowd has 4 HAA variants out of 10 algo slots. Are they redundant?
Which should be dropped and what should replace them?

## Method
Ran each algo's backtest, extracted monthly defensive intensity (100 - risk asset %),
computed pairwise correlations and crisis hit rates.

Crises: GFC (2007-09), COVID (2020-03), 2022 bear, 2018-Q4 correction.

## Key Findings

### 1. HAA Redundancy CONFIRMED
| Pair | Correlation |
|------|-------------|
| HAA Balanced vs HAA Simple | **0.98** |
| HAA Balanced vs HAA Gold | 0.81 |
| HAA Simple vs HAA Gold | 0.81 |

All three HAA variants move together. Having 4 HAA slots (incl. Cap Rotation)
is redundant.

### 2. HAA Variants MISSED the Biggest Crises
| Algo | GFC | COVID | 2022 | 2018Q4 |
|------|-----|-------|------|--------|
| HAA Balanced | 6% | 0% | 80% | 75% |
| HAA Simple | 6% | 0% | 80% | 75% |
| HAA Gold | n/a | 100% | 90% | n/a |

HAA's 6-month momentum is too slow for fast crashes (GFC, COVID).
It only catches slow bears (2022).

### 3. VAA/BAA Catch Everything But Too Trigger-Happy
| Algo | Avg Hit | FP Rate |
|------|---------|---------|
| VAA G12 | 100% | 100% (always defensive) |
| BAA G12 | 100% | 71% |

These are diverse (0.10-0.39 corr with HAA) but their FP rates make them
unusable as standalone signals. They need the blend weighting to be useful.

## Recommendation

**Drop 2 HAA variants, keep 1:**
- DROP: HAA Balanced (0.98 corr with Simple, redundant)
- DROP: HAA Simple (keep Balanced OR Simple, not both)
- KEEP: HAA Gold (0.81 corr = somewhat diverse, gold diversifier, caught COVID)

**The 4th HAA slot (Cap Rotation) should also go** — it's another HAA variant.

**Replace with (pick 2-3):**
1. **GEM** (Antonacci) — different logic (dual momentum US/intl), well-validated
2. **GTAA** (Meb Faber) — 5-asset class rotation, different signal source
3. **VIX-stress or Credit-stress** — already in the 10 per dashboard section-03,
   these are indicator-based not algo-based, providing true diversity

**Rationale:** The goal is diversifying the *signal source*, not just the ticker.
HAA variants all use 6-month momentum on similar universes. GEM uses 12-month
dual momentum. GTAA uses 10-month SMA across 5 asset classes. These are
genuinely different decision rules.

## Caveats
- Only 5 of 10 algos successfully backtested (data loader issues for DAA, FAA, PAA, HAA Cap)
- HAA Gold only has data from 2018 (89 months)
- FP rates use narrow crisis definitions; "false positives" may include legitimate
  early warnings (see fp_cleanup research)
- VAA/BAA FP rates are inflated by the narrow crisis window

## Files
- `signal_*.csv`: monthly defensive intensity per algo
- `all_10_signals.csv`: combined (5 algos)
- `crisis_stats_summary.csv`: hit rates and FP rates
- `haa_correlations.csv`, `all_correlations.csv`: pairwise correlations
- `analyze_10_algos.py`, `get_remaining.py`: analysis scripts
