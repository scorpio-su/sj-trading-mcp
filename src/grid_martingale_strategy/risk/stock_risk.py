"""
risk/stock_risk.py
------------------
StockRisk：現股足額資金風控。
estimate_worst_case 以全額（足額買進）計算最深層所需資金。
"""
from __future__ import annotations

from src.grid_martingale_strategy.risk._base import RiskControllerBase

_LOTS_PER_SHARE = 1000  # 1 張 = 1000 股


class StockRisk(RiskControllerBase):
    """
    現股足額風控。

    estimate_worst_case 計算邏輯：
        worst_case_qty = sum(calc_layer_qty(n) for n in 0..max_add_times)
        worst_case_capital = worst_case_qty × price × 1000
    """

    def estimate_worst_case(self, mart_config: object, price: float) -> float:
        """
        以全額計算現股最深加碼所需資金。

        Args:
            mart_config: MartingaleConfig 實例
            price:       標的當前股價（元/股）

        Returns:
            最深加碼所需全額資金（元）
        """
        total_qty = mart_config.estimate_max_qty()  # type: ignore[attr-defined]
        return total_qty * price * _LOTS_PER_SHARE
