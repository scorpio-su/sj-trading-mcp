"""
adapters/_tick_hub.py
----------------------
_TickHub：每個 Shioaji api 物件唯一一份的 Tick 回呼派送中心。

背景：api.set_on_tick_fop_v1_callback / set_on_tick_stk_v1_callback 是單一
全域插槽，重複呼叫會直接覆蓋前一個回呼，而不是疊加。多個 GridStrategy /
MartingaleStrategy 各自建立 Adapter 但共用同一個 session 的 api 物件時，
若各自直接呼叫 set_on_tick_*_callback，後建立的策略會讓先前的策略停止收到
Tick。_TickHub 依 api 物件註冊一份回呼，內部再依 symbol 分派給對應的
callback，讓多個 Adapter 實例可以安全共用同一個 api 物件。
"""
from __future__ import annotations

from typing import Callable

import shioaji as sj


class _TickHub:
    """每個 api 物件唯一一份，集中派送 Tick 回呼。"""

    _hubs: dict[int, "_TickHub"] = {}

    def __init__(self, api: sj.Shioaji) -> None:
        self._api = api
        self._fop_subs: dict[str, Callable[[float], None]] = {}
        self._stk_subs: dict[str, Callable[[float], None]] = {}
        api.set_on_tick_fop_v1_callback(self._dispatch_fop)
        api.set_on_tick_stk_v1_callback(self._dispatch_stk)

    @classmethod
    def get(cls, api: sj.Shioaji) -> "_TickHub":
        key = id(api)
        hub = cls._hubs.get(key)
        if hub is None:
            hub = cls(api)
            cls._hubs[key] = hub
        return hub

    # ── 期貨 ──────────────────────────────────────────────────────────────

    def register_fop(self, symbol: str, callback: Callable[[float], None]) -> None:
        self._fop_subs[symbol] = callback

    def unregister_fop(self, symbol: str) -> None:
        self._fop_subs.pop(symbol, None)

    def _dispatch_fop(self, exchange: object, tick: object) -> None:  # type: ignore[override]
        code = getattr(tick, "code", None) or getattr(tick, "symbol", None)
        callback = self._fop_subs.get(code)
        if callback is None:
            return
        close = getattr(tick, "close", None)
        if close is not None:
            callback(float(close))

    # ── 股票 ──────────────────────────────────────────────────────────────

    def register_stk(self, symbol: str, callback: Callable[[float], None]) -> None:
        self._stk_subs[symbol] = callback

    def unregister_stk(self, symbol: str) -> None:
        self._stk_subs.pop(symbol, None)

    def _dispatch_stk(self, exchange: object, tick: object) -> None:  # type: ignore[override]
        code = getattr(tick, "code", None)
        callback = self._stk_subs.get(code)
        if callback is None:
            return
        close = getattr(tick, "close", None)
        if close is not None:
            callback(float(close))
