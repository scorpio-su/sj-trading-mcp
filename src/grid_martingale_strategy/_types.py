"""
_types.py
---------
共用資料模型與列舉。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class MarketType(Enum):
    STOCK = "STOCK"
    FUTURES = "FUTURES"


class Direction(Enum):
    LONG = "LONG"
    SHORT = "SHORT"


class GridMode(Enum):
    ARITHMETIC = "arithmetic"
    GEOMETRIC = "geometric"


class QtyMode(Enum):
    MULTIPLY = "multiply"
    LINEAR = "linear"


class StrategyState(Enum):
    IDLE = "idle"
    RUNNING = "running"
    FROZEN = "frozen"
    LIQUIDATING = "liquidating"
    STOPPED = "stopped"


@dataclass(frozen=True)
class Layer:
    """馬丁格爾加碼層紀錄。"""
    price: float
    qty: int
    timestamp: datetime


@dataclass(frozen=True)
class GridLevel:
    """網格格位。"""
    price: float
    index: int
    side: Direction
