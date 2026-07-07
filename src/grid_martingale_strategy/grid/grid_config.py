"""
grid_config.py
--------------
網格設定：市場無關，純數值計算。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from src.grid_martingale_strategy._types import Direction, GridLevel, GridMode

# 格位觸發容忍度（0.3%）
GRID_TRIGGER_TOLERANCE = 0.003


@dataclass
class GridConfig:
    """
    網格參數設定。

    Attributes:
        symbol:        交易標的代碼
        upper_price:   網格上界
        lower_price:   網格下界
        grid_count:    網格數量（格線數，格距數 = grid_count）
        grid_mode:     等差（ARITHMETIC）或等比（GEOMETRIC）
        grid_unit_qty: 每格固定口/張
        grid_spacing:  自動計算格距（generate_levels 後填入）
        levels:        展開後的格位列表（generate_levels 後填入）
    """

    symbol: str
    upper_price: float
    lower_price: float
    grid_count: int
    grid_mode: GridMode
    grid_unit_qty: int
    grid_spacing: float = field(init=False, default=0.0)
    levels: list[GridLevel] = field(init=False, default_factory=list)

    def generate_levels(self) -> None:
        """依 grid_mode 計算格距並填充 levels。中點以下為 LONG，以上為 SHORT。"""
        prices: list[float] = []
        if self.grid_mode == GridMode.ARITHMETIC:
            step = (self.upper_price - self.lower_price) / self.grid_count
            self.grid_spacing = round(step, 4)
            prices = [
                round(self.lower_price + i * step, 4)
                for i in range(self.grid_count + 1)
            ]
        else:  # GEOMETRIC
            ratio = (self.upper_price / self.lower_price) ** (1.0 / self.grid_count)
            self.grid_spacing = round(ratio, 6)
            prices = [
                round(self.lower_price * (ratio ** i), 4)
                for i in range(self.grid_count + 1)
            ]

        mid = len(prices) // 2
        self.levels = [
            GridLevel(
                price=p,
                index=i,
                side=Direction.LONG if i < mid else Direction.SHORT,
            )
            for i, p in enumerate(prices)
        ]

    def get_buy_levels(self) -> list[GridLevel]:
        return [lv for lv in self.levels if lv.side == Direction.LONG]

    def get_sell_levels(self) -> list[GridLevel]:
        return [lv for lv in self.levels if lv.side == Direction.SHORT]

    def nearest_grid(self, price: float) -> GridLevel | None:
        if not self.levels:
            return None
        return min(self.levels, key=lambda lv: abs(lv.price - price))

    def level_to_index(self, level: GridLevel) -> int:
        return level.index

    def validate(self) -> None:
        if not self.symbol:
            raise ValueError("symbol 不可為空")
        if self.upper_price <= self.lower_price:
            raise ValueError(
                f"upper_price ({self.upper_price}) 必須大於 lower_price ({self.lower_price})"
            )
        if self.grid_count < 2:
            raise ValueError(f"grid_count 至少為 2，目前為 {self.grid_count}")
        if self.grid_unit_qty < 1:
            raise ValueError(f"grid_unit_qty 至少為 1，目前為 {self.grid_unit_qty}")
