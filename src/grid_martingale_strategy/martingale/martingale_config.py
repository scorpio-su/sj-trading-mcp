"""
martingale_config.py
--------------------
馬丁格爾設定：市場無關，純數值計算。
"""
from __future__ import annotations

from dataclasses import dataclass

from src.grid_martingale_strategy._types import Layer, QtyMode


@dataclass
class MartingaleConfig:
    """
    馬丁格爾參數設定。

    Attributes:
        symbol:           交易標的代碼
        multiplier:       加碼倍數（如 2.0）
        add_trigger_pct:  觸發加碼的虧損百分比閾值（負數，如 -0.03）
        max_add_times:    最大加碼層數
        mart_initial_qty: 首層口/張數
        take_profit_pct:  止盈百分比（正數，如 0.02）
        qty_mode:         multiply / linear
    """

    symbol: str
    multiplier: float
    add_trigger_pct: float
    max_add_times: int
    mart_initial_qty: int
    take_profit_pct: float
    qty_mode: QtyMode

    def calc_layer_qty(self, layer_n: int) -> int:
        if self.qty_mode == QtyMode.MULTIPLY:
            return max(1, round(self.mart_initial_qty * (self.multiplier ** layer_n)))
        return max(
            1,
            self.mart_initial_qty
            + round(layer_n * (self.multiplier - 1) * self.mart_initial_qty),
        )

    def calc_total_qty(self, layers: list[Layer]) -> int:
        return sum(lv.qty for lv in layers)

    def calc_avg_cost(self, layers: list[Layer]) -> float:
        total_qty = self.calc_total_qty(layers)
        if total_qty == 0:
            return 0.0
        return sum(lv.price * lv.qty for lv in layers) / total_qty

    def should_add(self, pnl_pct: float) -> bool:
        return pnl_pct <= self.add_trigger_pct

    def should_take_profit(self, pnl_pct: float) -> bool:
        return pnl_pct >= self.take_profit_pct

    def estimate_max_qty(self) -> float:
        """預估最深加碼所需的總口/張數（非金額，呼叫端需自行乘上價格換算資金）。"""
        return float(
            sum(self.calc_layer_qty(n) for n in range(self.max_add_times + 1))
        )

    def validate(self) -> None:
        if not self.symbol:
            raise ValueError("symbol 不可為空")
        if self.multiplier <= 1.0:
            raise ValueError(f"multiplier 必須 > 1.0，目前為 {self.multiplier}")
        if not (-1.0 < self.add_trigger_pct < 0.0):
            raise ValueError(
                f"add_trigger_pct 應為 (-1, 0) 的負數，目前為 {self.add_trigger_pct}"
            )
        if self.max_add_times < 1:
            raise ValueError(f"max_add_times 至少為 1，目前為 {self.max_add_times}")
        if self.mart_initial_qty < 1:
            raise ValueError(f"mart_initial_qty 至少為 1，目前為 {self.mart_initial_qty}")
        if self.take_profit_pct <= 0.0:
            raise ValueError(f"take_profit_pct 必須 > 0，目前為 {self.take_profit_pct}")
