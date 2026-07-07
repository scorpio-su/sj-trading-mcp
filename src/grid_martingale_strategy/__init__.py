"""
grid_martingale_strategy
------------------------
網格與馬丁格爾策略模組（已拆分為兩個獨立策略）。

對外暴露：
    GridStrategy / build_grid_strategy       — 純網格
    MartingaleStrategy / build_martingale_strategy — 純馬丁
    GridConfig / MartingaleConfig / enums
"""
from src.grid_martingale_strategy.config.grid_config import GridConfig
from src.grid_martingale_strategy.config.martingale_config import MartingaleConfig
from src.grid_martingale_strategy.grid import GridStrategy, build_grid_strategy
from src.grid_martingale_strategy.martingale import (
    MartingaleStrategy,
    build_martingale_strategy,
)
from src.grid_martingale_strategy._types import (
    Direction,
    GridMode,
    MarketType,
    QtyMode,
    StrategyState,
)

__all__ = [
    "GridStrategy",
    "build_grid_strategy",
    "MartingaleStrategy",
    "build_martingale_strategy",
    "GridConfig",
    "MartingaleConfig",
    "MarketType",
    "Direction",
    "GridMode",
    "QtyMode",
    "StrategyState",
]
