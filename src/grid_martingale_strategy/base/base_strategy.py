"""
base_strategy.py
----------------
BaseStrategy：策略生命週期與行情訂閱的 Template Method 骨架。
"""
from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from typing import Any

import shioaji as sj

from src.grid_martingale_strategy._types import Direction, StrategyState
from src.grid_martingale_strategy.adapters._base import MarketAdapter
from src.grid_martingale_strategy.base.risk_policy import RiskPolicy
from src.grid_martingale_strategy.base.trade_journal import TradeJournal

_logger = logging.getLogger(__name__)

_FILL_POLL_INTERVAL = 1.0  # 秒；有未結委託時，查詢成交狀態的節流間隔


class BaseStrategy(ABC):
    """
    策略共用骨架。

    子類實作 _validate_config / _prepare / _handle_price_tick / _on_fill / get_status。
    on_price_update 為 Template Method，子類不應覆寫。
    """

    def __init__(
        self,
        adapter: MarketAdapter,
        risk: RiskPolicy,
        symbol: str,
        direction: Direction,
    ) -> None:
        self._adapter = adapter
        self._risk = risk
        self._symbol = symbol
        self._direction = direction
        self._state = StrategyState.IDLE
        self._journal = TradeJournal()
        self._pending_orders: dict[float, sj.order.Trade] = {}
        self._last_fill_poll_ts: float = 0.0

    # ── 生命週期 ──────────────────────────────────────────────────────────

    def initialize(self) -> None:
        """驗證設定、執行準備（不訂閱行情，訂閱延後至 start()，讓 stop()/start() 可重複切換）。"""
        self._validate_config()
        self._prepare()
        _logger.info(
            "%s: 初始化完成 symbol=%s direction=%s",
            type(self).__name__,
            self._symbol,
            self._direction.value,
        )

    def start(self) -> None:
        if self._state != StrategyState.IDLE:
            raise RuntimeError(
                f"只能從 idle 啟動策略，目前狀態為 {self._state.value}"
            )
        self._adapter.subscribe(self._symbol, self.on_price_update)
        self._state = StrategyState.RUNNING
        _logger.info("%s: started", type(self).__name__)

    def stop(self) -> None:
        """停止行情訂閱，並將狀態重置為 idle，讓策略可透過 start() 重新啟動。"""
        self._adapter.unsubscribe(self._symbol)
        self._state = StrategyState.IDLE
        _logger.info("%s: stop（已取消訂閱，狀態重置為 idle）", type(self).__name__)

    def shutdown(self) -> None:
        self.stop()
        self._pending_orders.clear()
        self._on_shutdown()
        self._state = StrategyState.STOPPED
        _logger.info("%s: shutdown", type(self).__name__)

    # ── 事件入口（Template Method）────────────────────────────────────────

    def on_price_update(self, price: float) -> None:
        self._poll_pending_orders()
        if not self._risk.allow_tick(self._state):
            return
        if not self._should_process_tick(price):
            return
        self._handle_price_tick(price)

    def _poll_pending_orders(self) -> None:
        """
        查詢未結委託是否已成交/取消。

        Shioaji 未提供跨 Adapter 實例共用的成交回呼機制，因此改以
        update_status 輪詢的方式偵測成交 —— 只在有未結委託時、且距離上次
        查詢超過 _FILL_POLL_INTERVAL 秒才會呼叫broker，避免每個 tick 都
        觸發帳務查詢。
        """
        if not self._pending_orders:
            return
        now = time.monotonic()
        if now - self._last_fill_poll_ts < _FILL_POLL_INTERVAL:
            return
        self._last_fill_poll_ts = now

        for key, trade in list(self._pending_orders.items()):
            try:
                trade = self._adapter.refresh_order_status(trade)
            except Exception as exc:
                _logger.error(
                    "%s: 查詢委託狀態失敗：%s", type(self).__name__, exc
                )
                continue

            status = getattr(trade.status, "status", None)
            if status == sj.constant.Status.Filled:
                self._pending_orders.pop(key, None)
                self.on_order_filled(trade)
            elif status in (
                sj.constant.Status.Cancelled,
                sj.constant.Status.Failed,
                sj.constant.Status.Inactive,
            ):
                self._pending_orders.pop(key, None)
                self.on_order_rejected(trade)

    def on_order_filled(self, trade: Any) -> None:
        order = getattr(trade, "order", None)
        status = getattr(trade, "status", None)
        price = float(getattr(order, "price", 0.0) if order else 0.0)
        qty = int(getattr(status, "deal_quantity", 0) if status else 0)
        _logger.info(
            "%s on_order_filled: %s price=%.2f qty=%d",
            type(self).__name__, self._symbol, price, qty,
        )
        if qty > 0 and price > 0:
            self._on_fill(trade, price, qty)
            self._journal.record_fill(price, qty)

    def on_order_rejected(self, trade: Any) -> None:
        _logger.warning("%s on_order_rejected: %s", type(self).__name__, trade)
        self._journal.record_rejection(str(trade))

    # ── 子類必須實作 ──────────────────────────────────────────────────────

    @abstractmethod
    def _validate_config(self) -> None:
        ...

    @abstractmethod
    def _prepare(self) -> None:
        ...

    @abstractmethod
    def _handle_price_tick(self, price: float) -> None:
        ...

    @abstractmethod
    def _on_fill(self, trade: Any, price: float, qty: int) -> None:
        ...

    @abstractmethod
    def get_status(self) -> dict[str, Any]:
        ...

    # ── 子類可覆寫 ────────────────────────────────────────────────────────

    def _should_process_tick(self, price: float) -> bool:
        return self._state == StrategyState.RUNNING

    def _on_shutdown(self) -> None:
        """shutdown 時的子類清理 hook。"""

    # ── 唯讀屬性 ──────────────────────────────────────────────────────────

    @property
    def state(self) -> StrategyState:
        return self._state

    @property
    def trade_log(self) -> list[dict[str, Any]]:
        return self._journal.entries
