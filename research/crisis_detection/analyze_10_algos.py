"""
Analyze the 10 defensive algo signals from the 17-signal crowd.
Computes crisis detection stats, HAA correlations, and identifies replacement candidates.
"""

import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")

sys.path.insert(0, os.path.expanduser("~/workspace/taa-repo"))
os.chdir(os.path.expanduser("~/workspace/taa-repo"))

import numpy as np
import pandas as pd

# Crisis definitions (peak to trough)
CRISES = {
    "tech_bust": ("2000-03-24", "2002-10-09"),
    "gfc": ("2007-10-09", "2009-03-09"),
    "covid": ("2020-02-19", "2020-03-23"),
    "bear_2022": ("2022-01-03", "2022-10-12"),
    "corr_2018q4": ("2018-09-20", "2018-12-24"),
    "corr_201516": ("2015-05-21", "2016-02-11"),
}

# The 10 current signals: (label, module, registry_name, mode, class_name)
# class_name pins the Algo subclass when a module defines more than one
# (strategy_paa2 defines both PAABreadth and the legacy
# ProtectiveAssetAllocation); None keeps the first-found subclass.
SPECS = [
    ("HAA Balanced", "strategy_haa3", "HAA_MODE_REGISTRY", "haa_balanced_g8t4", None),
    ("HAA Simple", "strategy_haa3", "HAA_MODE_REGISTRY", "haa_simple_spy", None),
    ("HAA Gold", "strategy_haa_gold", "HAA_GOLD_MODE_REGISTRY", "haa_gold_standard", None),
    ("BAA G12", "strategy_baa4", "BAA_MODE_REGISTRY", "baa_g12", None),
    ("VAA G12", "strategy_vaa8", "VAA_MODE_REGISTRY", "vaa_g12", None),
    # PAA Legacy is the legacy ProtectiveAssetAllocation class (top-3 of 8
    # on 12m momentum; risk set VTI/EFA/VNQ/VEIEX) — NOT the PAABreadth
    # paper-spec breadth mode "paa" it previously pointed at. No registry:
    # the legacy class takes no mode.
    ("PAA Legacy", "strategy_paa2", None, None, "ProtectiveAssetAllocation"),
    ("PAA Breadth", "strategy_paa2", "PAA_MODE_REGISTRY", "paa_cpr", None),
    ("DAA", "strategy_daa3", None, None, None),
    ("FAA", "strategy_faa2", None, None, None),
    ("HAA Cap Rotation", "strategy_richman2026", "MODE_REGISTRY", "richman_base", None),
]

# Risk assets (equity-like) vs defensive for defensive-intensity calc
RISK_ASSETS = {
    "SPY",
    "QQQ",
    "IWM",
    "EFA",
    "EEM",
    "VTI",
    "VEA",
    "VWO",
    "VEIEX",  # legacy PAA emerging-markets leg (was missing: VEIEX holdings
    # were scored as defensive, understating PAA Legacy's risk weight)
    "DIA",
    "^GSPC",
    "MDY",
    "IJR",
    "VNQ",
    "XLK",
    "XLF",
    "XLE",
}


def get_monthly_defensive(label, mod_name, reg_name, mode, class_name=None):
    """Run strategy, return monthly defensive intensity series (0-100)."""
    import importlib

    m = importlib.import_module(mod_name)

    # Find the Algo subclass DEFINED in this module (not imported).
    # class_name pins the subclass when a module defines more than one:
    # strategy_paa2 defines PAABreadth AND ProtectiveAssetAllocation, and
    # dir() order puts PAABreadth first, so the first-found default would
    # run the breadth class for the "PAA Legacy" row.
    from algo import Algo

    algo_cls = None
    if class_name:
        obj = getattr(m, class_name, None)
        if isinstance(obj, type) and issubclass(obj, Algo) and obj is not Algo and obj.__module__ == m.__name__:
            algo_cls = obj
        if algo_cls is None:
            print(f"  {label}: no Algo subclass {class_name} in {mod_name}")
            return None
    else:
        for n in dir(m):
            obj = getattr(m, n)
            if isinstance(obj, type) and issubclass(obj, Algo) and obj is not Algo and obj.__module__ == m.__name__:
                algo_cls = obj
                break
    if algo_cls is None:
        print(f"  {label}: no Algo subclass defined in {mod_name}")
        return None

    if reg_name:
        algo = algo_cls.from_registry(mode) if hasattr(algo_cls, "from_registry") else algo_cls(mode=mode)
        # Get tickers for price loading
        reg = getattr(m, reg_name)
        cfg = reg[mode]
        tickers = set()
        for k in ["offensive_assets", "defensive_assets", "canary_assets"]:
            tickers.update(cfg.get(k, []))
        if "tickers" in cfg:
            tickers.update(cfg["tickers"].values())
    else:
        algo = algo_cls()
        # DAA/FAA - get universe from class
        tickers = set(getattr(algo, "UNIVERSE", [])) or set(getattr(algo_cls, "TICKERS", []))
        # Legacy PAA has neither class attr: the instance carries
        # full_universe (PAA_UNIVERSE + safe asset). Without this the
        # loader is skipped and the row silently drops out.
        if not tickers:
            tickers = set(getattr(algo, "full_universe", []) or getattr(algo, "universe", []))

    # Load prices using the module's loader if available
    loader = getattr(m, "load_prices_with_fallback", None)
    if loader and tickers:
        prices = loader(sorted(tickers), strict_start=False)
    else:
        print(f"  {label}: no loader, skipping")
        return None

    print(f"  {label}: running backtest on {len(prices.columns)} tickers...")
    t0 = time.time()
    res = algo.run(prices, log_progress=False)
    print(f"  {label}: done in {time.time() - t0:.1f}s")

    # Monthly defensive intensity = 100 * (1 - risk asset weight)
    B = res.B
    risk_cols = [c for c in B.columns if c in RISK_ASSETS]
    if not risk_cols:
        # Fallback: assume first N are risk, or use all non-cash
        risk_cols = [c for c in B.columns if c not in {"BIL", "SHY", "IEF", "TLT", "VFISX", "CASH"}]

    monthly = B.resample("ME").last()
    risk_w = monthly[risk_cols].sum(axis=1).clip(0, 1)
    defensive = (1 - risk_w) * 100
    defensive.name = label
    return defensive


def crisis_stats(defensive, label):
    """Compute hit rate, FP rate, lead/lag per crisis."""
    # Binary: defensive if intensity >= 50
    sig = (defensive >= 50).astype(int)
    sig_monthly = sig  # already monthly

    results = {}
    for cname, (start, end) in CRISES.items():
        # Was it defensive during the crisis? (hit if defensive for >50% of crisis months)
        crisis_months = sig_monthly[start:end]
        if len(crisis_months) == 0:
            results[cname] = {"hit": np.nan, "lead_months": np.nan}
            continue
        hit = crisis_months.mean()  # fraction of crisis months defensive
        # Lead: first defensive month before crisis start (within 6 months prior)
        # pandas 3 removed Series.last(offset); the mask below is the exact
        # equivalent (entries strictly after last_index - 6ME), verified
        # identical to .last("6ME") under pandas 2.2.3 and 3.0.6.
        pre_all = sig_monthly[:start]
        if len(pre_all):
            cutoff = pre_all.index[-1] - pd.tseries.frequencies.to_offset("6ME")
            pre = pre_all.loc[pre_all.index > cutoff]
        else:
            pre = pre_all
        defensive_before = pre[pre == 1]
        if len(defensive_before) > 0:
            first_def = defensive_before.index[-1]
            lead = (pd.Timestamp(start) - first_def).days / 30.44
        else:
            lead = 0  # not defensive before crisis
        results[cname] = {"hit": hit, "lead_months": lead}

    # False positive: defensive months outside any crisis window
    all_crisis_months = set()
    for _cname, (start, end) in CRISES.items():
        all_crisis_months.update(pd.date_range(start, end, freq="ME").strftime("%Y-%m"))

    total_months = len(sig_monthly)
    defensive_months = (sig_monthly == 1).sum()
    # FP = defensive months not in any crisis
    fp_months = sum(1 for d in sig_monthly[sig_monthly == 1].index if d.strftime("%Y-%m") not in all_crisis_months)
    non_crisis_months = total_months - len(all_crisis_months)
    fp_rate = fp_months / non_crisis_months if non_crisis_months > 0 else 0

    # Overall hit rate (avg across crises)
    hits = [v["hit"] for v in results.values() if not np.isnan(v["hit"])]
    avg_hit = np.mean(hits) if hits else np.nan

    return {
        "label": label,
        "avg_hit_rate": avg_hit,
        "fp_rate": fp_rate,
        "per_crisis": results,
        "n_defensive_months": int(defensive_months),
        "total_months": int(total_months),
    }


def main():
    outdir = os.path.expanduser("~/workspace/taa-repo/research/crisis_detection")
    os.makedirs(outdir, exist_ok=True)

    signals = {}
    for label, mod_name, reg_name, mode, class_name in SPECS:
        print(f"\nProcessing {label}...")
        try:
            sig = get_monthly_defensive(label, mod_name, reg_name, mode, class_name)
            if sig is not None:
                signals[label] = sig
                sig.to_csv(f"{outdir}/signal_{label.replace(' ', '_')}.csv")
        except Exception as e:
            print(f"  {label}: FAILED - {e}")
            import traceback

            traceback.print_exc()

    # Save combined
    combined = pd.DataFrame(signals)
    combined.to_csv(f"{outdir}/all_10_signals.csv")
    print(f"\nSaved {len(signals)} signals to {outdir}/")

    # Crisis stats
    print("\n" + "=" * 70)
    print("CRISIS DETECTION STATS")
    print("=" * 70)
    stats = []
    for label, sig in signals.items():
        s = crisis_stats(sig, label)
        stats.append(s)
        print(f"\n{label}:")
        print(f"  Avg hit rate: {s['avg_hit_rate']:.1%}, FP rate: {s['fp_rate']:.1%}")
        for cname, v in s["per_crisis"].items():
            print(f"    {cname}: hit={v['hit']:.0%}, lead={v['lead_months']:.1f}mo")

    pd.DataFrame([{k: v for k, v in s.items() if k != "per_crisis"} for s in stats]).to_csv(
        f"{outdir}/crisis_stats_summary.csv", index=False
    )

    # HAA correlations
    print("\n" + "=" * 70)
    print("HAA VARIANT CORRELATIONS")
    print("=" * 70)
    haa_labels = [l for l in signals.keys() if "HAA" in l]
    if len(haa_labels) >= 2:
        haa_df = pd.DataFrame({l: signals[l] for l in haa_labels}).dropna()
        corr = haa_df.corr()
        print(corr.round(2).to_string())
        corr.to_csv(f"{outdir}/haa_correlations.csv")

        # All pairwise correlations
        print("\nAll 10 pairwise correlations (defensive intensity):")
        all_corr = pd.DataFrame(signals).dropna().corr()
        print(all_corr.round(2).to_string())
        all_corr.to_csv(f"{outdir}/all_correlations.csv")


if __name__ == "__main__":
    main()
