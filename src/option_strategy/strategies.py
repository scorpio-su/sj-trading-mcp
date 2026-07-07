from ._pure_option import PURE_OPTION_STRATEGIES
from ._stock_legged import STOCK_LEGGED_STRATEGIES
from ._future_legged import FUTURE_LEGGED_STRATEGIES
from ._types import Strategy

__all__ = ["STRATEGIES", "get_strategy"]

STRATEGIES: dict[str, Strategy] = {
    **PURE_OPTION_STRATEGIES,
    **STOCK_LEGGED_STRATEGIES,
    **FUTURE_LEGGED_STRATEGIES,
}


def get_strategy(strategy_id: str) -> Strategy:
    try:
        return STRATEGIES[strategy_id]
    except KeyError:
        raise KeyError(f"Unknown strategy: {strategy_id!r}") from None
