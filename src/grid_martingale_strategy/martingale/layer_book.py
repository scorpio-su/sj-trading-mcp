"""
layer_book.py
-------------
馬丁格爾層帳本：追蹤各加碼層（不使用 GridLevel）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from src.grid_martingale_strategy._types import Layer


@dataclass
class LayerBook:
    """純馬丁持倉帳本。"""

    layers: list[Layer] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return len(self.layers) == 0

    @property
    def layer_count(self) -> int:
        return len(self.layers)

    def append(self, price: float, qty: int) -> None:
        self.layers.append(Layer(price=price, qty=qty, timestamp=datetime.now()))

    def clear(self) -> None:
        self.layers.clear()
