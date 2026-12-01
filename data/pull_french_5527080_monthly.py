#!/usr/bin/env python3
"""Download the 13 additional U.S. French panels used by SSRN 5527080."""

from __future__ import annotations

try:
    from .pull_french_softmax_monthly import BASE, HERE, atomic_parquet, fetch, parse_archive
except ImportError:
    from pull_french_softmax_monthly import BASE, HERE, atomic_parquet, fetch, parse_archive

DATASETS = {
    "size_accruals_25": ("french_5527080_size_accruals_25_vw_monthly.parquet", "25_Portfolios_ME_AC_5x5_CSV.zip", 25, "196307"),
    "size_market_beta_25": ("french_5527080_size_market_beta_25_vw_monthly.parquet", "25_Portfolios_ME_BETA_5x5_CSV.zip", 25, "196307"),
    "size_investment_25": ("french_5527080_size_investment_25_vw_monthly.parquet", "25_Portfolios_ME_INV_5x5_CSV.zip", 25, "196307"),
    "size_net_share_issues_25": ("french_5527080_size_net_share_issues_25_vw_monthly.parquet", "25_Portfolios_ME_NI_5x5_CSV.zip", 25, "196307"),
    "size_operating_profitability_25": ("french_5527080_size_operating_profitability_25_vw_monthly.parquet", "25_Portfolios_ME_OP_5x5_CSV.zip", 25, "196307"),
    "size_momentum_25": ("french_5527080_size_momentum_25_vw_monthly.parquet", "25_Portfolios_ME_Prior_12_2_CSV.zip", 25, "192701"),
    "size_residual_variance_25": ("french_5527080_size_residual_variance_25_vw_monthly.parquet", "25_Portfolios_ME_RESVAR_5x5_CSV.zip", 25, "196307"),
    "size_variance_25": ("french_5527080_size_variance_25_vw_monthly.parquet", "25_Portfolios_ME_VAR_5x5_CSV.zip", 25, "196307"),
    "operating_profitability_investment_25": ("french_5527080_operating_profitability_investment_25_vw_monthly.parquet", "25_Portfolios_OP_INV_5x5_CSV.zip", 25, "196307"),
    "industry_30": ("french_5527080_industry_30_vw_monthly.parquet", "30_Industry_Portfolios_CSV.zip", 30, "192607"),
    "size_beme_investment_32": ("french_5527080_size_beme_investment_32_vw_monthly.parquet", "32_Portfolios_ME_BEME_INV_2x4x4_CSV.zip", 32, "196307"),
    "size_beme_operating_profitability_32": ("french_5527080_size_beme_operating_profitability_32_vw_monthly.parquet", "32_Portfolios_ME_BEME_OP_2x4x4_CSV.zip", 32, "196307"),
    "size_operating_profitability_investment_32": ("french_5527080_size_operating_profitability_investment_32_vw_monthly.parquet", "32_Portfolios_ME_OP_INV_2x4x4_CSV.zip", 32, "196307"),
}


def build_all(force: bool = False):
    import pandas as pd

    results = {}
    for key, (filename, archive, count, first_month) in DATASETS.items():
        path = HERE / filename
        if path.exists() and path.stat().st_size and not force:
            try:
                cached = pd.read_parquet(path)
                if cached.shape[1] == count and len(cached):
                    results[key] = cached
                    print(f"REUSE {key}: {cached.shape} {cached.index.min()}..{cached.index.max()}")
                    continue
            except Exception:
                pass
        url = BASE + archive
        print(f"FETCH {key}: {url}", flush=True)
        panel = parse_archive(fetch(url), count, first_month, key, rename_duplicate_columns=(count == 32))
        atomic_parquet(panel, path)
        results[key] = panel
        print(f"WRITE {key}: {panel.shape} {panel.index.min()}..{panel.index.max()}", flush=True)
    return results


def main() -> int:
    build_all()
    print(f"READY: {len(DATASETS)} additional French panels")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
