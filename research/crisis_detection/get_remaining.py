"""Targeted: get HAA Gold, BAA, DAA signals with correct risk classification."""

import os, sys, time, warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.expanduser("~/workspace/taa-repo"))
os.chdir(os.path.expanduser("~/workspace/taa-repo"))
import pandas as pd
import numpy as np
from algo import Algo

# Comprehensive risk assets (ETFs + mutual funds)
RISK_ASSETS = {
    "SPY",
    "QQQ",
    "IWM",
    "EFA",
    "EEM",
    "VTI",
    "VEA",
    "VWO",
    "DIA",
    "^GSPC",
    "MDY",
    "IJR",
    "VNQ",
    "XLK",
    "XLF",
    "XLE",
    "XLV",
    "XLI",
    "XLP",
    "XLY",
    "VFINX",
    "NAESX",
    "VGTSX",
    "VEIEX",
    "VGSIX",
    "VTSMX",
    "VEURX",
    "VPACX",
    "VEXMX",
    "VISVX",
    "VMVIX",
}


def run_and_get_defensive(label, mod_name, reg_name, mode):
    import importlib

    m = importlib.import_module(mod_name)
    algo_cls = None
    for n in dir(m):
        obj = getattr(m, n)
        if isinstance(obj, type) and issubclass(obj, Algo) and obj is not Algo and obj.__module__ == m.__name__:
            algo_cls = obj
            break

    algo = algo_cls.from_registry(mode)
    reg = getattr(m, reg_name)
    cfg = reg[mode]
    tickers = set()
    for k in ["offensive_assets", "defensive_assets", "canary_assets", "universe"]:
        v = cfg.get(k, [])
        if isinstance(v, list):
            tickers.update(v)
    if "tickers" in cfg and isinstance(cfg["tickers"], dict):
        tickers.update(cfg["tickers"].values())

    loader = getattr(m, "load_prices_with_fallback", None)
    if not loader:
        # Fallback: try strategy_haa3's loader (for HAA Gold which inherits)
        try:
            import strategy_haa3 as h3

            loader = h3.load_prices_with_fallback
            print(f"  {label}: using strategy_haa3 loader")
        except:
            print(f"  {label}: no loader")
            return None

    prices = loader(sorted(tickers), strict_start=False)
    print(f"  {label}: running on {len(prices.columns)} tickers...")
    res = algo.run(prices, log_progress=False)

    B = res.B
    risk_cols = [c for c in B.columns if c in RISK_ASSETS]
    print(f"  {label}: risk cols = {risk_cols}")

    monthly = B.resample("ME").last()
    risk_w = monthly[risk_cols].sum(axis=1).clip(0, 1) if risk_cols else pd.Series(0, index=monthly.index)
    defensive = (1 - risk_w) * 100
    defensive.name = label
    return defensive


# Target: HAA Gold, BAA G12
targets = [
    ("HAA Gold", "strategy_haa_gold", "HAA_GOLD_MODE_REGISTRY", "haa_gold_standard"),
    ("BAA G12", "strategy_baa4", "BAA_MODE_REGISTRY", "baa_g12"),
]

outdir = os.path.expanduser("~/workspace/taa-repo/research/crisis_detection")
for label, mod, reg, mode in targets:
    print(f"\nProcessing {label}...")
    try:
        sig = run_and_get_defensive(label, mod, reg, mode)
        if sig is not None:
            sig.to_csv(f"{outdir}/signal_{label.replace(' ', '_')}_v2.csv")
            print(f"  Saved, {len(sig)} months")
    except Exception as e:
        print(f"  FAILED: {e}")
        import traceback

        traceback.print_exc()
