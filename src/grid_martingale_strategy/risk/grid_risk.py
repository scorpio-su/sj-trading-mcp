"""
grid_risk.py
------------
GridRiskPolicy 實作：網格策略所需的最小風控集合。
"""
from __future__ import annotations

import logging
import time

from src.grid_martingale_strategy._types import StrategyState
from src.grid_martingale_strategy.adapters._base import MarketAdapter
from src.grid_martingale_strategy.base.risk_policy import GridRiskPolicy

_logger = logging.getLogger(__name__)

# 持倉市值查詢節流間隔（秒）；避免每個 tick 都對 broker 發出帳務查詢
_POSITION_CHECK_INTERVAL = 1.0


class GridRisk(GridRiskPolicy):
    """
    純網格風控。

    不含 can_add_layer / estimate_worst_case 等馬丁專用邏輯。
    """

    def __init__(
        self,
        total_capital: float,
        max_capital_per_symbol: float,
        max_position_value: float,
    ) -> None:
        self.total_capital = total_capital
        self.max_capital_per_symbol = max_capital_per_symbol
        self.max_position_value = max_position_value
        self._last_position_check_ts = 0.0
        self._last_position_exceeded = False

    def allow_tick(self, state: StrategyState) -> bool:
        return state != StrategyState.STOPPED

    def allow_open(self, adapter: MarketAdapter) -> bool:
        return adapter.get_available_capital() > 0

    def position_value_exceeded(
        self,
        adapter: MarketAdapter,
        symbol: str,
        price: float,
    ) -> bool:
        """
        持倉市值是否超出上限。
        每 _POSITION_CHECK_INTERVAL 秒才實際查詢一次 broker 持倉，
        避免每個 tick 都觸發帳務 API 呼叫；期間沿用上次查詢結果。
        """
        now = time.monotonic()
        if now - self._last_position_check_ts < _POSITION_CHECK_INTERVAL:
            return self._last_position_exceeded
        self._last_position_check_ts = now

        qty = adapter.get_position(symbol)
        value = adapter.qty_to_value(qty, price)
        exceeded = value > self.max_position_value
        if exceeded:
            _logger.warning(
                "GridRisk: 持倉市值 %.2f 超出上限 %.2f",
                value, self.max_position_value,
            )
        self._last_position_exceeded = exceeded
        return exceeded
