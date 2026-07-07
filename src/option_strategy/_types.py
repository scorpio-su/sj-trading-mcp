from __future__ import annotations
from abc import ABC
from dataclasses import dataclass, field
from enum import Enum

__all__ = [
    "Action",
    "Right",
    "InstrumentType",
    "Expiry",
    "Leg",
    "OptionLeg",
    "StockLeg",
    "FutureLeg",
    "Strategy",
]


class Action(Enum):
    BUY = "BUY"
    SELL = "SELL"


class Right(Enum):
    CALL = "CALL"
    PUT = "PUT"


class InstrumentType(Enum):
    OPTION = "OPTION"
    STOCK = "STOCK"
    FUTURE = "FUTURE"


class Expiry(Enum):
    E1 = "E1"
    E2 = "E2"


@dataclass(frozen=True)
class Leg(ABC):
    action: Action
    instrument_type: InstrumentType
    qty: int = 1


@dataclass(frozen=True, kw_only=True)
class OptionLeg(Leg):
    right: Right
    strike: str
    expiry: Expiry | None = None


@dataclass(frozen=True)
class StockLeg(Leg):
    instrument_type: InstrumentType = field(default=InstrumentType.STOCK, init=False)


@dataclass(frozen=True)
class FutureLeg(Leg):
    instrument_type: InstrumentType = field(default=InstrumentType.FUTURE, init=False)


@dataclass(frozen=True)
class Strategy:
    strategy_id: str
    legs: tuple[Leg, ...]
