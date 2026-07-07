"""
trade_journal.py
----------------
成交與事件帳冊。策略只委派記錄，不關心格式細節（SRP）。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any


class TradeJournal:
    """策略內部成交 / 拒單 / 自訂事件帳冊。"""

    def __init__(self) -> None:
        self._entries: list[dict[str, Any]] = []
        self._today: date = datetime.now().date()
        self._today_realized_pnl: float = 0.0

    def record_realized_pnl(self, amount: float) -> None:
        """記錄已實現損益（平倉事件觸發），用於單日虧損上限判斷。跨日自動歸零。"""
        today = datetime.now().date()
        if today != self._today:
            self._today = today
            self._today_realized_pnl = 0.0
        self._today_realized_pnl += amount

    @property
    def today_realized_pnl(self) -> float:
        if datetime.now().date() != self._today:
            return 0.0
        return self._today_realized_pnl

    def record_fill(self, price: float, qty: int, **extra: Any) -> None:
        self._entries.append({
            "event": "filled",
            "price": price,
            "qty": qty,
            "timestamp": datetime.now().isoformat(),
            **extra,
        })

    def record_rejection(self, detail: str) -> None:
        self._entries.append({
            "event": "rejected",
            "detail": detail,
            "timestamp": datetime.now().isoformat(),
        })

    def record_event(self, entry: dict[str, Any]) -> None:
        entry.setdefault("timestamp", datetime.now().isoformat())
        self._entries.append(entry)

    @property
    def entries(self) -> list[dict[str, Any]]:
        return list(self._entries)

    def clear(self) -> None:
        self._entries.clear()
