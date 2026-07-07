from __future__ import annotations
from ._types import Action, Right, InstrumentType, Expiry, OptionLeg, Strategy

__all__ = ["PURE_OPTION_STRATEGIES"]

_B = Action.BUY
_S = Action.SELL
_C = Right.CALL
_P = Right.PUT
_O = InstrumentType.OPTION


def _ol(
    action: Action,
    right: Right,
    strike: str,
    qty: int = 1,
    expiry: Expiry | None = None,
) -> OptionLeg:
    return OptionLeg(
        action=action, instrument_type=_O,
        right=right, strike=strike, qty=qty, expiry=expiry,
    )


def _s(sid: str, *legs: OptionLeg) -> Strategy:
    return Strategy(strategy_id=sid, legs=legs)


PURE_OPTION_STRATEGIES: dict[str, Strategy] = {
    # Basic
    "long_call":   _s("long_call",   _ol(_B, _C, "A")),
    "long_put":    _s("long_put",    _ol(_B, _P, "A")),
    "short_call":  _s("short_call",  _ol(_S, _C, "A")),
    "short_put":   _s("short_put",   _ol(_S, _P, "A")),

    # Vertical spreads (A < B)
    "bull_call_spread": _s("bull_call_spread", _ol(_B, _C, "A"), _ol(_S, _C, "B")),
    "bear_call_spread": _s("bear_call_spread", _ol(_S, _C, "A"), _ol(_B, _C, "B")),
    "bull_put_spread":  _s("bull_put_spread",  _ol(_B, _P, "A"), _ol(_S, _P, "B")),
    "bear_put_spread":  _s("bear_put_spread",  _ol(_S, _P, "A"), _ol(_B, _P, "B")),

    # Straddle / Strangle family
    "straddle":       _s("straddle",       _ol(_B, _P, "A"), _ol(_B, _C, "A")),
    "short_straddle": _s("short_straddle", _ol(_S, _P, "A"), _ol(_S, _C, "A")),
    "strangle":       _s("strangle",       _ol(_B, _P, "A"), _ol(_B, _C, "B")),
    "short_strangle": _s("short_strangle", _ol(_S, _P, "A"), _ol(_S, _C, "B")),
    "guts":           _s("guts",           _ol(_B, _C, "A"), _ol(_B, _P, "B")),
    "short_guts":     _s("short_guts",     _ol(_S, _C, "A"), _ol(_S, _P, "B")),
    "strip":          _s("strip",          _ol(_B, _P, "A", qty=2), _ol(_B, _C, "A")),
    "strap":          _s("strap",          _ol(_B, _P, "A"), _ol(_B, _C, "A", qty=2)),

    # Butterfly (1:2:1, A < B < C)
    "long_call_butterfly":  _s("long_call_butterfly",  _ol(_B, _C, "A"), _ol(_S, _C, "B", qty=2), _ol(_B, _C, "C")),
    "short_call_butterfly": _s("short_call_butterfly", _ol(_S, _C, "A"), _ol(_B, _C, "B", qty=2), _ol(_S, _C, "C")),
    "long_put_butterfly":   _s("long_put_butterfly",   _ol(_B, _P, "A"), _ol(_S, _P, "B", qty=2), _ol(_B, _P, "C")),
    "short_put_butterfly":  _s("short_put_butterfly",  _ol(_S, _P, "A"), _ol(_B, _P, "B", qty=2), _ol(_S, _P, "C")),

    # Iron Butterfly / Iron Condor (A < B <= C < D)
    "iron_butterfly":         _s("iron_butterfly",         _ol(_B, _P, "A"), _ol(_S, _P, "B"), _ol(_S, _C, "C"), _ol(_B, _C, "D")),
    "inverse_iron_butterfly": _s("inverse_iron_butterfly", _ol(_S, _P, "A"), _ol(_B, _P, "B"), _ol(_B, _C, "C"), _ol(_S, _C, "D")),
    "iron_condor":            _s("iron_condor",            _ol(_B, _P, "A"), _ol(_S, _P, "B"), _ol(_S, _C, "C"), _ol(_B, _C, "D")),
    "inverse_iron_condor":    _s("inverse_iron_condor",    _ol(_S, _P, "A"), _ol(_B, _P, "B"), _ol(_B, _C, "C"), _ol(_S, _C, "D")),

    # Condor (A < B < C < D, same right)
    "long_call_condor":  _s("long_call_condor",  _ol(_B, _C, "A"), _ol(_S, _C, "B"), _ol(_S, _C, "C"), _ol(_B, _C, "D")),
    "short_call_condor": _s("short_call_condor", _ol(_S, _C, "A"), _ol(_B, _C, "B"), _ol(_B, _C, "C"), _ol(_S, _C, "D")),
    "long_put_condor":   _s("long_put_condor",   _ol(_B, _P, "A"), _ol(_S, _P, "B"), _ol(_S, _P, "C"), _ol(_B, _P, "D")),
    "short_put_condor":  _s("short_put_condor",  _ol(_S, _P, "A"), _ol(_B, _P, "B"), _ol(_B, _P, "C"), _ol(_S, _P, "D")),

    # Ratio spreads (A < B)
    "call_ratio_spread":     _s("call_ratio_spread",     _ol(_B, _C, "A"),        _ol(_S, _C, "B", qty=2)),
    "put_ratio_spread":      _s("put_ratio_spread",      _ol(_S, _P, "A", qty=2), _ol(_B, _P, "B")),
    "call_ratio_backspread": _s("call_ratio_backspread", _ol(_S, _C, "A"),        _ol(_B, _C, "B", qty=2)),
    "put_ratio_backspread":  _s("put_ratio_backspread",  _ol(_B, _P, "A", qty=2), _ol(_S, _P, "B")),

    # Broken wing butterfly (A < B < C, asymmetric wings)
    "call_broken_wing":         _s("call_broken_wing",         _ol(_B, _C, "A"), _ol(_S, _C, "B", qty=2), _ol(_B, _C, "C")),
    "put_broken_wing":          _s("put_broken_wing",          _ol(_B, _P, "A"), _ol(_S, _P, "B", qty=2), _ol(_B, _P, "C")),
    "inverse_call_broken_wing": _s("inverse_call_broken_wing", _ol(_S, _C, "A"), _ol(_B, _C, "B", qty=2), _ol(_S, _C, "C")),
    "inverse_put_broken_wing":  _s("inverse_put_broken_wing",  _ol(_S, _P, "A"), _ol(_B, _P, "B", qty=2), _ol(_S, _P, "C")),

    # Ladder (A < B < C)
    "bull_call_ladder": _s("bull_call_ladder", _ol(_B, _C, "A"), _ol(_S, _C, "B"), _ol(_S, _C, "C")),
    "bear_call_ladder": _s("bear_call_ladder", _ol(_S, _C, "A"), _ol(_B, _C, "B"), _ol(_B, _C, "C")),
    "bull_put_ladder":  _s("bull_put_ladder",  _ol(_S, _P, "A"), _ol(_S, _P, "B"), _ol(_B, _P, "C")),
    "bear_put_ladder":  _s("bear_put_ladder",  _ol(_B, _P, "A"), _ol(_B, _P, "B"), _ol(_S, _P, "C")),

    # Misc (A < B < C)
    "jade_lizard":         _s("jade_lizard",         _ol(_S, _P, "A"), _ol(_S, _C, "B"), _ol(_B, _C, "C")),
    "reverse_jade_lizard": _s("reverse_jade_lizard", _ol(_B, _P, "A"), _ol(_S, _P, "B"), _ol(_B, _C, "C")),

    # Calendar / Diagonal (expiry required)
    "calendar_call_spread": _s("calendar_call_spread",
        _ol(_S, _C, "A", expiry=Expiry.E1), _ol(_B, _C, "A", expiry=Expiry.E2)),
    "calendar_put_spread": _s("calendar_put_spread",
        _ol(_S, _P, "A", expiry=Expiry.E1), _ol(_B, _P, "A", expiry=Expiry.E2)),
    "diagonal_call_spread": _s("diagonal_call_spread",
        _ol(_S, _C, "A", expiry=Expiry.E1), _ol(_B, _C, "B", expiry=Expiry.E2)),
    "diagonal_put_spread": _s("diagonal_put_spread",
        _ol(_B, _P, "A", expiry=Expiry.E2), _ol(_S, _P, "B", expiry=Expiry.E1)),
    "double_diagonal": _s("double_diagonal",
        _ol(_B, _P, "A", expiry=Expiry.E2), _ol(_S, _P, "B", expiry=Expiry.E1),
        _ol(_S, _C, "C", expiry=Expiry.E1), _ol(_B, _C, "D", expiry=Expiry.E2)),
}
