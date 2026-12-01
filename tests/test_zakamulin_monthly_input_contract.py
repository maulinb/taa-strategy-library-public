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
