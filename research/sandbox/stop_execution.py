"""Small, dependency-light execution primitives shared by research strategies."""
from math import isfinite


def stop_market_fill(stop_price, open_price, is_sell):
    """Return a gap-aware stop-market fill from a daily bar's open.

    A sell stop fills at the stop unless the market opens below it, in which
    case it fills at the open. A buy-to-cover stop is symmetric. A missing or
    invalid open falls back to the stop, while an invalid stop is rejected.
    """
    if not isfinite(stop_price) or stop_price <= 0:
        raise ValueError("stop_price must be finite and positive")
    if not isfinite(open_price) or open_price <= 0:
        return float(stop_price)
    return float(min(stop_price, open_price) if is_sell else max(stop_price, open_price))
