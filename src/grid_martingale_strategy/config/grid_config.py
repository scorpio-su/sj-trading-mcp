"""
grid_config.py（deprecated path）
---------------------------------
向後相容 re-export，canonical 位置為 grid/grid_config.py。
"""
from src.grid_martingale_strategy.grid.grid_config import GRID_TRIGGER_TOLERANCE, GridConfig

__all__ = ["GridConfig", "GRID_TRIGGER_TOLERANCE"]
