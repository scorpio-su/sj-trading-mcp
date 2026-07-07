from __future__ import annotations
from ._types import Action, Right, InstrumentType, OptionLeg, FutureLeg, Strategy

__all__ = ["FUTURE_LEGGED_STRATEGIES"]

_B = Action.BUY
_S = Action.SELL
_C = Right.CALL
_P = Right.PUT
_O = InstrumentType.OPTION


def _ol(action: Action, right: Right, strike: str, qty: int = 1) -> OptionLeg:
    return OptionLeg(action=action, instrument_type=_O, right=right, strike=strike, qty=qty)


def _fl(action: Action, qty: int = 1) -> FutureLeg:
    return FutureLeg(action=action, qty=qty)


def _s(sid: str, *legs) -> Strategy:
    return Strategy(strategy_id=sid, legs=legs)


FUTURE_LEGGED_STRATEGIES: dict[str, Strategy] = {
    "long_synthetic_future":  _s("long_synthetic_future",  _ol(_S, _P, "A"), _ol(_B, _C, "A")),
    "short_synthetic_future": _s("short_synthetic_future", _ol(_B, _P, "A"), _ol(_S, _C, "A")),
    "synthetic_put":          _s("synthetic_put",          _fl(_S), _ol(_B, _C, "A")),
    "long_combo":             _s("long_combo",             _ol(_S, _P, "A"), _ol(_B, _C, "B")),
    "short_combo":            _s("short_combo",            _ol(_B, _P, "A"), _ol(_S, _C, "B")),
    "protective_futures_put": _s("protective_futures_put", _fl(_B), _ol(_B, _P, "A")),
    "futures_collar":         _s("futures_collar",         _fl(_B), _ol(_B, _P, "A"), _ol(_S, _C, "B")),
}
