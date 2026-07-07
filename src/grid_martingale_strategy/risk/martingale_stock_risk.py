"""
martingale_stock_risk.py
------------------------
MartingaleStockRisk：現股馬丁風控，實作 MartingaleRiskPolicy。
"""
from __future__ import annotations

from src.grid_martingale_strategy.base.risk_policy import MartingaleRiskPolicy
from src.grid_martingale_strategy.risk._martingale_adapter_mixin import (
    MartingaleRiskAdapterMixin,
)
from src.grid_martingale_strategy.risk.stock_risk import StockRisk


class MartingaleStockRisk(MartingaleRiskAdapterMixin, StockRisk, MartingaleRiskPolicy):
    """現股馬丁風控。現股無保證金追繳機制，沿用 on_tick_check 預設 no-op。"""
