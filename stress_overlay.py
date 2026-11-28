#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stress-throttle overlay: scales any strategy's equity exposure by the
ensemble stress score.

Usage:
    from stress_overlay import apply_stress_throttle
    B_throttled = apply_stress_throttle(B, prices, throttle=0.5)

Scales non-safe holdings by (1 - throttle * stress/100), sweeps the
remainder to the safe column (BIL if present, else first safe-like col).
Follows the derivative pattern: base strategy untouched, overlay is additive.
"""

import pandas as pd

SAFE_TICKERS = {
    'BIL',
    # Synthetic DTB3-accrued T-bill series (low-drawdown _ext cash leg,
    # Nov 25 2026): the direct analogue of BIL — must never be throttled
    # as equity, and must receive freed weight in stress.
    'TBILL',
    'SHY',
    'IEF',
    'TLT',
    'TIP',
    'BND',
    'AGG',
    'LQD',
    'SHV',
    'SGOV',
    'CASH',
    # Treasury equivalents (MamaBear fix: VGLT/SHV were throttled as "risky")
    'VGLT',
    'VGSH',
    'SCHO',
    'VGIT',
    'SPTL',
    'EDV',
    'ZROZ',
    'GOVT',
    'SPTS',
    'BILS',
    # TIPS
    'STIP',
    'VTIP',
    # Gold (safe haven — do not throttle)
    'GLD',
    'GLDM',
    'IAU',
    'SGOL',
    # Money market / ultrashort
    'USFR',
    'MINT',
    'NEAR',
}


def apply_stress_throttle(
    B: pd.DataFrame, prices: pd.DataFrame, throttle: float = 0.5, safe_col: str = None
) -> pd.DataFrame:
    """Scale equity exposure by ensemble stress score.

    B: weight frame (fractions, rows=dates, cols=tickers)
    prices: price frame (for stress_score index alignment)
    throttle: 0 = no-op, 1 = full stress cut
    """
    from strategy_stress_ensemble import StressEnsemble

    B = B.fillna(0)
    se = StressEnsemble()
    score = se.stress_score(prices).reindex(B.index).ffill().fillna(0)

    eq_cols = [c for c in B.columns if c not in SAFE_TICKERS]
    if not eq_cols:
        return B  # nothing to throttle

    if safe_col is None:
        safe_col = 'BIL' if 'BIL' in B.columns else None
        if safe_col is None:
            # _ext modes (Nov 25 2026): the synthetic DTB3 T-bill series
            # ("TBILL") is the cash leg — the direct analogue of BIL.
            # Prefer it over other safe legs (e.g. IEF) so freed weight
            # lands in cash, exactly as it does for the BIL originals.
            # Without this, freed weight went to IEF (SPF) or a synthetic
            # BIL column was created (Piard/SellInMay), and TBILL itself
            # was scaled down as if it were equity.
            safe_col = 'TBILL' if 'TBILL' in B.columns else None
        if safe_col is None:
            # use first safe-like column, else create BIL
            for c in B.columns:
                if c in SAFE_TICKERS:
                    safe_col = c
                    break

    B_t = B.copy()
    scale = (1 - throttle * score / 100).values
    for c in eq_cols:
        B_t[c] = B[c].values * scale

    freed = B[eq_cols].sum(axis=1) - B_t[eq_cols].sum(axis=1)
    if safe_col and safe_col in B_t.columns:
        B_t[safe_col] = B_t[safe_col] + freed
    else:
        # no safe column: add one
        B_t['BIL'] = freed

    return B_t
