from __future__ import annotations
from ._types import Action, Right, InstrumentType, OptionLeg, StockLeg, Strategy

__all__ = ["STOCK_LEGGED_STRATEGIES"]

_B = Action.BUY
_S = Action.SELL
_C = Right.CALL
_P = Right.PUT
_O = InstrumentType.OPTION


def _ol(action: Action, right: Right, strike: str, qty: int = 1) -> OptionLeg:
    return OptionLeg(action=action, instrument_type=_O, right=right, strike=strike, qty=qty)


def _sl(action: Action, qty: int = 1) -> StockLeg:
    return StockLeg(action=action, qty=qty)


def _s(sid: str, *legs) -> Strategy:
    return Strategy(strategy_id=sid, legs=legs)


STOCK_LEGGED_STRATEGIES: dict[str, Strategy] = {
    "covered_call":           _s("covered_call",           _sl(_B), _ol(_S, _C, "A")),
    "cash_secured_put":       _s("cash_secured_put",       _sl(_S), _ol(_S, _P, "A")),
    "protective_put":         _s("protective_put",         _sl(_B), _ol(_B, _P, "A")),
    "collar":                 _s("collar",                 _sl(_B), _ol(_B, _P, "A"), _ol(_S, _C, "B")),
    "covered_short_straddle": _s("covered_short_straddle", _sl(_B), _ol(_S, _P, "A"), _ol(_S, _C, "A")),
    "covered_short_strangle": _s("covered_short_strangle", _sl(_B), _ol(_S, _P, "A"), _ol(_S, _C, "B")),
}
