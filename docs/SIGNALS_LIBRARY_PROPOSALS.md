# Shared Signals Library Proposal (`taa_common/signals.py`)

**Date:** 2026-10-16 PT  
**Status:** Proposal only — **the refactor worker owns `taa_common`**. Do not implement from this doc without coordinating.  
**Current state (as of `9f46bce`):** `taa_common/signals.py` already holds one stage-1 helper, `_above_sma` (month-end price ≥ N-month SMA), imported by strategies that previously inlined the same AST. This proposal is the **next stage**: momentum / dual-momentum / vol / canary / top-N / drawdown APIs with parameterized variants.

---

## Why

Hundreds of strategies hand-roll the same building blocks with slight lookback, sampling, and skip-month differences. A shared API cuts copy-paste bugs (skip-month off-by-one, including vs excluding the signal month in SMA) and unlocks mode-batching / signal caches (see `docs/SPEEDUP_PROPOSALS.md`).

---

## Inventory (517 `strategy_*.py`, heuristic + strong scans)

| Family | Files (heuristic) | Stronger count / notes | Common variants |
|--------|------------------:|------------------------|-----------------|
| **13612W** (Keller 12·r1+4·r3+2·r6+1·r12) | ~35 mention pattern | **6** with explicit weight zip/`[12,4,2,1]` (`baa4`, `daa3`, `kda`, `raa4`, `vaa8`, `volretro`); many more via helpers/docstrings (`haa3` docs say **13612U**) | monthly vs daily; include current month; canary-only vs all assets |
| **13612U** (equal-weight avg of 1/3/6/12) | ~22 | **16** files mention `[1,3,6,12]`; haa3/defensefirst/multicanary family use uniform style | same sampling knobs |
| **N-month total return** | ~127 | `pct_change(n)`, `p/p.shift(n)-1`, month-end chain | skip-month (Jegadeesh): **~50** files mention skip |
| **SMA / price≥SMA** | ~107 heuristic / **33** with `.rolling(n).mean()` | Windows seen: **200** (18 sites), 12, 20, 50, 63, 21…; `_above_sma` already shared for month-end form | daily SMA vs month-end SMA; inclusive window |
| **Relative momentum** | ~75 | ranks / cross-sectional | top-N after rank |
| **Absolute momentum** | ~158 | sign of return or vs SMA | cash/BIL gate |
| **Dual momentum** | ~136 heuristic / **42** named | GEM / Antonacci-style | absolute then relative vs relative among positives |
| **Volatility** | ~192 | `.rolling(n).std`; windows **63** (11), **252** (6), 21, 20… | annualize √252 vs √12 monthly |
| **Inverse-vol weights** | ~107 heuristic / **14** clear `1/vol` constructions | risk parity light | cap weights; cash sleeve |
| **Canary / breadth** | ~55 heuristic / **16** with canary_* logic | TIP/VIPSX canary (HAA/BAA/DAA/RAA/KDA…); breadth % above MA | AND with Sahm (`haa3` sahm modes) |
| **Top-N selection** | ~110–147 | `top_n=3` ×25; also 5, 4, 2, 1… | equal weight vs inv-vol among winners |
| **Drawdown** | ~520 mention / **132** via `cummax`/peak | often duplicated vs `utils_plotting.compute_stats` | equity vs return space |

Lookback literals also include `[3,6,9,12]`, `[1,2,3,6,9,12,24]`, etc. — API must accept arbitrary lookback tuples, not only 13612.

---

## Proposed API (parameters express variants)

All functions are **pure** (no I/O). Prices are wide `DataFrame` (columns = tickers). Default conventions match the majority Keller/HAA codepaths; each keyword is required to be explicit at call sites during migration if it differs from the file’s current behavior.

```python
# taa_common/signals.py  (additive; keep _above_sma)

from typing import Literal, Sequence
import numpy as np
import pandas as pd

Sampling = Literal["month_end", "daily"]
# month_end: use trading_calendar.month_end(prices, "last") first
# daily: lookbacks in trading days (21≈1m, 63≈3m, 126≈6m, 252≈12m)


def total_return(
    prices: pd.DataFrame,
    lookback: int,
    *,
    sampling: Sampling = "month_end",
    skip: int = 0,
    # skip=1 → Jegadeesh skip-month (drop most recent month/period)
    log: bool = False,
) -> pd.DataFrame:
    """R[t] = P[t-skip]/P[t-skip-lookback] - 1 (or log)."""


def momentum_weighted(
    prices: pd.DataFrame,
    lookbacks: Sequence[int] = (1, 3, 6, 12),
    weights: Sequence[float] | None = None,
    *,
    sampling: Sampling = "month_end",
    skip: int = 0,
    include_signal_month: bool = True,
) -> pd.DataFrame:
    """Weighted sum of total_return over lookbacks.
    weights=None → uniform (13612U).
    weights=(12,4,2,1) with lookbacks=(1,3,6,12) → 13612W.
    """


def momentum_13612W(prices, **kw) -> pd.DataFrame:
    return momentum_weighted(prices, (1, 3, 6, 12), (12, 4, 2, 1), **kw)


def momentum_13612U(prices, **kw) -> pd.DataFrame:
    return momentum_weighted(prices, (1, 3, 6, 12), None, **kw)


def sma(
    prices: pd.DataFrame,
    window: int,
    *,
    sampling: Sampling = "daily",
    min_periods: int | None = None,
) -> pd.DataFrame: ...


def above_sma(
    prices: pd.DataFrame,
    window: int,
    *,
    sampling: Sampling = "month_end",
    inclusive: bool = True,
    on_nan: bool = False,
) -> pd.DataFrame:
    """Boolean; month-end path must match existing _above_sma."""


def absolute_momentum(
    prices: pd.DataFrame,
    lookback: int = 12,
    *,
    sampling: Sampling = "month_end",
    skip: int = 0,
    mode: Literal["return_sign", "above_sma"] = "return_sign",
    sma_window: int | None = None,
) -> pd.DataFrame: ...


def relative_momentum(
    scores: pd.DataFrame,
    *,
    method: Literal["rank", "zscore"] = "rank",
    ascending: bool = False,
) -> pd.DataFrame: ...


def dual_momentum(
    prices: pd.DataFrame,
    assets: Sequence[str],
    safe: str = "BIL",
    *,
    lookbacks=(1, 3, 6, 12),
    weights=None,
    sampling: Sampling = "month_end",
) -> pd.DataFrame:
    """Classic: among assets with abs mom > 0 (vs safe), pick best relative; else safe."""


def realized_vol(
    prices: pd.DataFrame,
    window: int = 63,
    *,
    sampling: Sampling = "daily",
    annualize: bool = True,
    trading_days: int = 252,
) -> pd.DataFrame: ...


def inverse_vol_weights(
    vol: pd.DataFrame,
    *,
    cap: float | None = None,
    universe_mask: pd.DataFrame | None = None,
) -> pd.DataFrame: ...


def canary_ok(
    prices: pd.DataFrame,
    canaries: Sequence[str],
    *,
    score_fn=...,  # default momentum_13612U
    require_all: bool = True,
    threshold: float = 0.0,
) -> pd.Series:
    """True when canary scores pass threshold (HAA-style)."""


def breadth(
    prices: pd.DataFrame,
    window: int = 200,
    *,
    sampling: Sampling = "daily",
) -> pd.Series:
    """Fraction of columns with price >= SMA(window)."""


def top_n(
    scores: pd.DataFrame,
    n: int,
    *,
    mask: pd.DataFrame | None = None,
    ascending: bool = False,
) -> pd.DataFrame:
    """Boolean selection mask of top-n per row."""


def equal_weight(mask: pd.DataFrame) -> pd.DataFrame: ...


def drawdown(equity: pd.Series) -> pd.Series:
    """equity/equity.cummax() - 1 — single definition for strategies + metrics."""
```

Optional thin aliases keep old local names during migration (`def _mom13612(...): return momentum_13612U(...)`).

---

## Benefit

- One place to fix skip-month / inclusive-SMA bugs.  
- Mode batching: compute score matrix once, many registries.  
- Documented variants for Spark review (`ADOPTION_GUIDE` rows).  
- Shrinks per-strategy signal code by tens of lines × dozens of files.

---

## Result risk

**High if migrated carelessly** — lookback sampling and “include signal month” differences move CAGR by more than 1pp (see month-end conversion lessons).  

**Mitigation = same as taa_common stage 1:**
1. Implement helper.  
2. For each target file: replace body with call **under the original local name** if needed.  
3. Snapshot / fixture before·after must be **byte-identical** (equity and weights).  
4. Any file that moves → **revert that file**, ticket with variant parameters that differed.  
5. Never change defaults to “normalize” variants in stage 1 of signals — only parameterize.

---

## Migration plan (refactor-owned)

| Phase | Scope | Exit criteria |
|-------|--------|---------------|
| **S0** | Land API + unit tests on synthetic panels covering every keyword combo used in the wild | pytest green; no strategy imports yet |
| **S1** | Migrate the **6** strong 13612W files + **haa3/baa4/daa3/raa4/kda/vaa** canary family | before/after identical on snapshot |
| **S2** | GEM dual-momentum cluster (~10–15 files) | same |
| **S3** | `above_sma` daily variant + breadth; fold call sites that match `_above_sma` | same |
| **S4** | inv-vol + top-N + drawdown (drawdown may live in `metrics` instead) | same |
| **S5** | Broader lookback tuples; delete dead local copies | suite sample ≥90% match |

Coordinate with: shared month-end helper (sampling=`month_end`), shared stats (drawdown), speedup signal cache (phase after S2).

---

## Non-goals

- Replacing paper-specific exotic signals (HMM, OLPS pattern distances, ML features).  
- Forcing every strategy onto 13612.  
- Changing suite results to a “better” convention without President/Spark approval.

---

## Open questions for Spark / President

1. Should suite-default canary scoring be 13612U (HAA) or 13612W (VAA/BAA/DAA)? (API supports both; docs must label each strategy.)  
2. Daily proxies for months: 21/63/126/252 vs calendar `DateOffset(months=…)` — today both exist; migrating requires per-file choice.  
3. Does drawdown live in `signals` or `metrics`? (Recommendation: `metrics.drawdown`, re-export from signals only if needed for ergonomics.)
