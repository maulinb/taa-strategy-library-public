"""Guard monthly Zakamulin implementations against daily-panel misuse."""

import numpy as np
import pandas as pd
import pytest

from strategy_zakamulin_indrot import ZakamulinIndustryRotation
from strategy_zakamulin_opt import ZakamulinOptimalRegime


@pytest.mark.parametrize(
    "factory",
    [
        lambda: ZakamulinIndustryRotation.from_registry("zakamulin_indrot_longonly"),
        lambda: ZakamulinOptimalRegime.from_registry("zakamulin_opt_2regime_longonly"),
    ],
)
def test_monthly_strategies_reject_daily_price_panels(factory):
    index = pd.bdate_range("2020-01-02", periods=40)
    daily = pd.DataFrame({"SPY": np.linspace(100.0, 110.0, len(index))}, index=index)
    strategy = factory()
    with pytest.raises(ValueError, match="monthly"):
        strategy.run_daily_direct(prices_daily=daily)
    with pytest.raises(ValueError, match="monthly"):
        strategy.run_monthly_direct(prices_daily=daily)


def test_zakamulin_transaction_costs_are_zero_by_default_and_overrideable():
    indrot = ZakamulinIndustryRotation.from_registry("zakamulin_indrot_longonly")
    opt = ZakamulinOptimalRegime.from_registry("zakamulin_opt_2regime_longonly")
    assert indrot.cost_bps == 0.0
    assert opt.cost_bps == 0.0

    indrot_costed = ZakamulinIndustryRotation.from_registry(
        "zakamulin_indrot_longonly", cost_bps=10.0
    )
    opt_costed = ZakamulinOptimalRegime.from_registry(
        "zakamulin_opt_2regime_longonly", cost_bps=10.0
    )
    assert indrot_costed.cost_bps == 10.0
    assert opt_costed.cost_bps == 10.0
    assert ZakamulinIndustryRotation(cost_bps=5.0).cost_bps == 5.0
    assert ZakamulinOptimalRegime(cost_bps=5.0).cost_bps == 5.0


def test_zakamulin_rejects_negative_transaction_costs():
    with pytest.raises(ValueError, match="cost_bps"):
        ZakamulinIndustryRotation.from_registry(
            "zakamulin_indrot_longonly", cost_bps=-1.0
        )
    with pytest.raises(ValueError, match="cost_bps"):
        ZakamulinOptimalRegime.from_registry(
            "zakamulin_opt_2regime_longonly", cost_bps=-1.0
        )
