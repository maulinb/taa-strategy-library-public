#!/usr/bin/env python3
"""Build total-return OHLCV panels: data/sp500_ohlcv_tr.parquet and data/sp600_ohlcv_tr.parquet.

Why: the raw OHLCV panels (data/sp500_ohlcv.parquet, data/sp600_ohlcv.parquet,
built by data/pull_ohlcv.py from FMP) keep split-adjusted closes only --
FMP's adjClose is discarded, so dividends are EXCLUDED from every return
computed off them. The O'Shaughnessy strategies (strategy_oshaughnessy_mlv.py,
strategy_oshaughnessy.py) compute all returns from these panels, understating
total return by ~3.3-4.1pp/yr on the MLV picks (value + shareholder yield
picks are high-yield by construction).

Method (no FMP calls, no new downloads at build time):
  factor[t, d] = TR_close[t, d] / raw_close[t, d]
  adjusted OHLC[t, d] = raw OHLC[t, d] * factor[t, d]; Volume unchanged.
  TR_close comes from Yahoo auto_adjust closes (total return):
    - S&P 500: data/sp500_prices.parquet (current members) overlaid with
      data/sp500_removed_prices.parquet (removed members).
    - S&P 600: data/sp600_prices.parquet (ever-members).
  The factor is a step function in theory (constant between ex-dates/
  splits, ending at 1.0) but jitters daily by 0.1-0.7% in practice
  (FMP 2-decimal rounding, single-day source disagreements, bad
  prints), so it is cleaned first (_step_factor: 0.5% deadband +
  monotonicity) before being applied -- the raw ratio would inject
  the jitter as fake daily returns. Tickers with no TR close at all
  stay RAW and are listed in the build log and in
  data/<index>_ohlcv_tr_unadjusted.csv -- never silently dropped.

Validation (fails loudly instead of writing a bad panel):
  - Per-ticker RETURN gate: a ticker is adjusted only if its adjusted
    daily returns reproduce the TR daily returns (max abs deviation
    <= 3pp). Divergent tickers (down steps in TR/raw from ticker
    changes / spinoffs / relistings, dead-ticker Yahoo tails, bad
    prints) stay raw and are listed in the unadjusted CSV -- never
    silently dropped, never force-adjusted.
  - NaN pattern preserved (adjusted NaN iff raw NaN, per field);
  - the cleaned factor changes on few days per ticker (step function,
    not noise).

Usage:
    python3 data/build_ohlcv_tr.py            # no-op if both panels exist
    python3 data/build_ohlcv_tr.py --force    # rebuild even if they exist

Idempotent: existing non-empty panels are left untouched unless --force.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # repo root

import pandas as pd
from atomic_io import atomic_write_parquet

FIELDS = ["Open", "High", "Low", "Close", "Volume"]
ADJUSTED_FIELDS = ["Open", "High", "Low", "Close"]
DEADBAND = 0.005  # 0.5%: ignore factor moves smaller than this (see _step_factor)


def _step_factor(f):
    """Clean an adjustment-factor series into a step function.

    The raw ratio TR_close / raw_close SHOULD be a step function
    (constant between ex-dates/splits, ending at 1.0), but in practice
    it jitters daily by 0.1-0.7% for many tickers: FMP closes are
    2-decimal (rounding noise on low-priced names, e.g. SMCI), the two
    sources occasionally disagree by a few tenths of a percent on a
    single day (e.g. NVDA 2016-05-17), and some panels carry bad prints
    (e.g. SW). Applying the raw ratio would inject that jitter as fake
    daily returns into the adjusted OHLCV.

    Cleaning: forward-fill, then hold the level constant and step UP
    only when the ratio exceeds the current level by more than DEADBAND
    (a genuine corporate action). Down moves and sub-deadband moves are
    ignored. The true factor is monotonic non-decreasing in time (it
    rises toward 1.0), so this recovers the underlying step function.
    Cost: a quarterly dividend smaller than the deadband is captured
    one action late -- the factor lags the true ratio by < DEADBAND at
    any date, a bounded <0.5% level error, far smaller than the daily
    jitter it removes.
    Limitation: a genuine DOWN step in the ratio (ticker change, a
    spinoff the two sources treat differently, a relisting) is NOT
    a dividend and the monotone factor pins at the old level -- the
    per-ticker return gate in _build_one catches those tickers and
    leaves them raw instead of force-adjusting them.

    Speed: a step day is always a record-high day (it must exceed the
    level by > DEADBAND, and the level is >= every prior value that
    did not step), so the Python loop runs only over record highs
    (~tens per ticker), not every day.
    """
    f = f.ffill()
    if f.isna().all():
        return f
    runmax = f.expanding().max()
    is_record = (f == runmax) & f.notna()
    rec_val = f[is_record]
    levels = []
    cur = float("nan")
    for v in rec_val.values:
        if cur != cur:  # first valid value anchors the level
            cur = float(v)
        elif v > cur * (1.0 + DEADBAND):
            cur = float(v)
        levels.append(cur)
    step = pd.Series(levels, index=rec_val.index)
    out = step.reindex(f.index).ffill()
    out[f.isna()] = float("nan")  # leading NaN region stays NaN
    return out


def _load_tr_closes(index):
    """Total-return close panel for `index` (sp500 | sp600)."""
    if index == "sp500":
        cur = pd.read_parquet(os.path.join(HERE, "sp500_prices.parquet")).sort_index()
        rem_path = os.path.join(HERE, "sp500_removed_prices.parquet")
        if not os.path.exists(rem_path):
            raise RuntimeError(
                "[build_ohlcv_tr] missing input data/sp500_removed_prices.parquet. "
                "Manual step: python3 data/pull_sp500_removed_prices.py"
            )
        rem = pd.read_parquet(rem_path).sort_index()
        extra = rem[[c for c in rem.columns if c not in cur.columns]]
        tr = pd.concat([cur, extra], axis=1)
        return tr
    if index == "sp600":
        path = os.path.join(HERE, "sp600_prices.parquet")
        if not os.path.exists(path):
            raise RuntimeError(
                "[build_ohlcv_tr] missing input data/sp600_prices.parquet. "
                "Manual step: python3 data/pull_sp600_prices.py"
            )
        return pd.read_parquet(path).sort_index()
    raise ValueError(f"unknown index {index!r}")


def _build_one(index):
    raw_path = os.path.join(HERE, f"{index}_ohlcv.parquet")
    out_path = os.path.join(HERE, f"{index}_ohlcv_tr.parquet")
    unadj_path = os.path.join(HERE, f"{index}_ohlcv_tr_unadjusted.csv")
    raw = pd.read_parquet(raw_path).sort_index()
    tr = _load_tr_closes(index)
    raw_close = raw["Close"].astype(float)
    # Align TR closes to the raw panel's dates (TR panels start earlier).
    tr_al = tr.reindex(raw.index)
    common = [t for t in raw_close.columns if t in tr_al.columns]
    missing = [t for t in raw_close.columns if t not in tr_al.columns]
    print(
        f"[build_ohlcv_tr] {index}: {len(raw_close.columns)} raw tickers, "
        f"{len(common)} with TR closes, {len(missing)} without (stay raw)",
        flush=True,
    )

    factor = pd.DataFrame(index=raw.index, columns=raw_close.columns, dtype=float)
    for t in common:
        f = (tr_al[t] / raw_close[t]).replace([float("inf"), float("-inf")], float("nan"))
        factor[t] = _step_factor(f)
    # Where the factor is still NaN (no TR data on/before that date) keep
    # the raw price (factor 1.0) and log it -- never invent an adjustment.
    no_factor_days = {}
    for t in common:
        raw_valid = raw_close[t].notna()
        bad = raw_valid & factor[t].isna()
        if bad.any():
            no_factor_days[t] = int(bad.sum())
    factor = factor.fillna(1.0)

    out = raw.copy()
    for field in ADJUSTED_FIELDS:
        out[field] = raw[field].astype(float).mul(factor, axis=0)

    # --- per-ticker return gate ---
    # What the strategies consume is RETURNS, so gate on returns, not
    # levels: a ticker passes if its adjusted daily returns reproduce
    # the TR daily returns (max abs deviation <= 3pp). A constant level
    # offset in the factor is harmless for returns and does not gate.
    # What trips the gate is a real divergence between the sources:
    #   - a DOWN step in TR/raw (the cleaned factor is monotone, so it
    #     pins at the old level and misses the step -- e.g. UA's 2016
    #     Class-C ticker change, VTR's 2015 CCP spinoff, DELL's
    #     go-private/relist);
    #   - a dead ticker's Yahoo tail collapsing to ~$0 (MCIC, CPWR);
    #   - bad prints in either panel (SW).
    # Gated tickers stay RAW (factor 1.0) -- exactly today's behavior,
    # no worse -- and are listed in the unadjusted CSV with the reason.
    # A genuine quarterly dividend (<= ~2%) passes: the factor steps on
    # the ex-date, so adjusted and TR returns agree; a sub-deadband
    # dividend captured a quarter late deviates by <0.5% on two days.
    adj_close = out["Close"]
    gated = {}
    for t in common:
        adj_ret = adj_close[t].pct_change(fill_method=None)
        tr_ret = tr_al[t].pct_change(fill_method=None)
        both = adj_ret.notna() & tr_ret.notna()
        if both.any():
            dev = float((adj_ret[both] - tr_ret[both]).abs().max())
            if dev > 0.03:
                gated[t] = dev
                for field in ADJUSTED_FIELDS:
                    out.loc[:, (field, t)] = raw[field][t].to_numpy()
    if gated:
        worst_gated = sorted(gated.items(), key=lambda kv: -kv[1])[:8]
        print(
            f"[build_ohlcv_tr] {index}: {len(gated)} tickers left raw "
            f"(adj vs TR daily-return deviation > 3pp): " + ", ".join(f"{t} ({d:.0%})" for t, d in worst_gated),
            flush=True,
        )

    # --- validation ---
    # 1. Adjusted closes must reproduce TR daily returns (adjusted
    # tickers only -- the gate above enforces this; the assert is a
    # safety net). Also report the max LEVEL deviation (informational:
    # a constant factor offset is harmless for returns).
    worst_ret = 0.0
    worst_level = 0.0
    for t in common:
        if t in gated:
            continue
        adj_ret = adj_close[t].pct_change(fill_method=None)
        tr_ret = tr_al[t].pct_change(fill_method=None)
        both = adj_ret.notna() & tr_ret.notna()
        if both.any():
            worst_ret = max(worst_ret, float((adj_ret[both] - tr_ret[both]).abs().max()))
        both_lvl = adj_close[t].notna() & tr_al[t].notna()
        if both_lvl.any():
            rel = (adj_close[t][both_lvl] - tr_al[t][both_lvl]).abs() / tr_al[t][both_lvl].abs()
            worst_level = max(worst_level, float(rel.max()))
    print(
        f"[build_ohlcv_tr] {index}: max adj-vs-TR daily-return deviation "
        f"{worst_ret:.2%} (adjusted tickers); max level deviation {worst_level:.2%}",
        flush=True,
    )
    if worst_ret > 0.03:
        raise RuntimeError(
            f"[build_ohlcv_tr] {index}: adjusted returns deviate from TR returns "
            f"(max {worst_ret:.2%} > 3%); refusing to write."
        )
    # 2. NaN pattern preserved per field.
    for field in FIELDS:
        if (out[field].isna() != raw[field].isna()).any().any():
            raise RuntimeError(f"[build_ohlcv_tr] {index}: NaN pattern changed in {field}; refusing to write.")
    # 3. Factor is a step function: count days the factor changes >0.1%.
    steps = {}
    for t in common:
        chg = factor[t].pct_change().abs()
        steps[t] = int((chg > 0.001).sum())
    n_steps = pd.Series(steps)
    print(
        f"[build_ohlcv_tr] {index}: factor steps/ticker median {int(n_steps.median())}, "
        f"max {int(n_steps.max())} (quarterly dividends + splits expected)",
        flush=True,
    )
    if int(n_steps.max()) > 200:
        raise RuntimeError(
            f"[build_ohlcv_tr] {index}: factor for some ticker changes on "
            f"{int(n_steps.max())} days -- not a step function; refusing to write."
        )

    atomic_write_parquet(out, out_path)
    unadj = pd.DataFrame(
        {
            "ticker": missing,
            "reason": ["no Yahoo total-return close"] * len(missing),
        }
    )
    if gated:
        extra = pd.DataFrame(
            {
                "ticker": list(gated.keys()),
                "reason": [
                    f"adj vs TR daily-return deviation {d:.1%} > 3% (source scale break / ticker change / bad tail; kept raw)"
                    for d in gated.values()
                ],
            }
        )
        unadj = pd.concat([unadj, extra], ignore_index=True)
    if no_factor_days:
        extra = pd.DataFrame(
            {
                "ticker": list(no_factor_days.keys()),
                "reason": [f"factor undefined on {n} raw-valid days (kept raw there)" for n in no_factor_days.values()],
            }
        )
        unadj = pd.concat([unadj, extra], ignore_index=True)
    unadj.to_csv(unadj_path, index=False)
    print(
        f"[build_ohlcv_tr] wrote {out_path}: shape {out.shape}, "
        f"{out.index[0].date()} -> {out.index[-1].date()}; "
        f"{len(unadj)} tickers left raw (see {unadj_path})",
        flush=True,
    )
    return len(common), len(missing), len(gated)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the panels exist")
    args = ap.parse_args()
    for index in ("sp500", "sp600"):
        out_path = os.path.join(HERE, f"{index}_ohlcv_tr.parquet")
        if os.path.exists(out_path) and os.path.getsize(out_path) > 0 and not args.force:
            print(f"[build_ohlcv_tr] {out_path} exists; nothing to do. Use --force to rebuild.", flush=True)
            continue
        _build_one(index)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
