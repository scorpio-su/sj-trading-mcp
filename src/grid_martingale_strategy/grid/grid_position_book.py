"""
grid_position_book.py
---------------------
格位持倉帳本：追蹤已觸發格位與各格成交量（不使用 Martingale Layer）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class GridFill:
    level_index: int
    price: float
    qty: int


@dataclass
class GridPositionBook:
    """純網格持倉帳本。"""

    triggered_indices: set[int] = field(default_factory=set)
    fills: list[GridFill] = field(default_factory=list)

    def is_triggered(self, level_index: int) -> bool:
        return level_index in self.triggered_indices

    def mark_triggered(self, level_index: int) -> None:
        self.triggered_indices.add(level_index)

    def apply_fill(self, level_index: int, price: float, qty: int) -> None:
        self.fills.append(GridFill(level_index=level_index, price=price, qty=qty))

    def total_qty(self) -> int:
        return sum(f.qty for f in self.fills)

    def clear_triggers(self) -> None:
        self.triggered_indices.clear()

    def clear(self) -> None:
        self.triggered_indices.clear()
        self.fills.clear()

    @property
    def triggered_count(self) -> int:
        return len(self.triggered_indices)
