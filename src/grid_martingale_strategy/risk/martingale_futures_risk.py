"""
martingale_futures_risk.py
--------------------------
MartingaleFuturesRisk：期貨馬丁風控，實作 MartingaleRiskPolicy。
"""
from __future__ import annotations

from src.grid_martingale_strategy.adapters._base import MarketAdapter
from src.grid_martingale_strategy.base.risk_policy import MartingaleRiskPolicy
from src.grid_martingale_strategy.risk._martingale_adapter_mixin import (
    MartingaleRiskAdapterMixin,
)
from src.grid_martingale_strategy.risk.futures_risk import FuturesRisk


class MartingaleFuturesRisk(MartingaleRiskAdapterMixin, FuturesRisk, MartingaleRiskPolicy):
    """期貨馬丁風控。額外覆寫 on_tick_check 以監控維持保證金追繳。"""

    def on_tick_check(self, adapter: MarketAdapter) -> None:
        self.check_margin_call(adapter)
