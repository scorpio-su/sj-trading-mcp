"""
grid_strategy.py
----------------
GridStrategy：純網格策略，價格觸及格位 → 限價買/賣。
"""
from __future__ import annotations

import logging
from enum import Enum
from typing import Any

from src.grid_martingale_strategy._types import Direction, GridLevel
from src.grid_martingale_strategy.adapters._base import MarketAdapter
from src.grid_martingale_strategy.base.base_strategy import BaseStrategy
from src.grid_martingale_strategy.base.risk_policy import GridRiskPolicy
from src.grid_martingale_strategy.grid.grid_config import GRID_TRIGGER_TOLERANCE, GridConfig
from src.grid_martingale_strategy.grid.grid_position_book import GridPositionBook

_logger = logging.getLogger(__name__)


class GridAction(Enum):
    BUY = "buy"
    SELL = "sell"
    NONE = "none"


class GridStrategy(BaseStrategy):
    """
    純網格策略。

    不含馬丁加碼、不含全平止盈邏輯。
    """

    def __init__(
        self,
        adapter: MarketAdapter,
        risk: GridRiskPolicy,
        grid_cfg: GridConfig,
        direction: Direction = Direction.LONG,
    ) -> None:
        super().__init__(adapter, risk, grid_cfg.symbol, direction)
        self._grid_cfg = grid_cfg
        self._position_book = GridPositionBook()
        self._pending_level_map: dict[float, int] = {}

    # ── BaseStrategy hooks ────────────────────────────────────────────────

    def _validate_config(self) -> None:
        self._grid_cfg.validate()

    def _prepare(self) -> None:
        self._grid_cfg.generate_levels()

    def _handle_price_tick(self, price: float) -> None:
        if self._risk.position_value_exceeded(self._adapter, self._symbol, price):
            return

        action, level = self._resolve_grid_action(price)
        if action == GridAction.BUY:
            self._execute_grid_buy(level)
        elif action == GridAction.SELL:
            self._execute_grid_sell(level)

    def _on_fill(self, trade: Any, price: float, qty: int) -> None:
        level_index = self._pending_level_map.pop(price, -1)
        if level_index >= 0:
            self._position_book.apply_fill(level_index, price, qty)

    def _on_shutdown(self) -> None:
        self._position_book.clear()
        self._pending_level_map.clear()

    # ── 網格決策 ──────────────────────────────────────────────────────────

    def _resolve_grid_action(self, price: float) -> tuple[GridAction, GridLevel | None]:
        nearest = self._grid_cfg.nearest_grid(price)
        if nearest is None:
            return GridAction.NONE, None
        if self._position_book.is_triggered(nearest.index):
            return GridAction.NONE, None

        distance_pct = abs(nearest.price - price) / price
        if distance_pct > GRID_TRIGGER_TOLERANCE:
            return GridAction.NONE, None

        if self._direction == Direction.LONG:
            if nearest.side == Direction.LONG:
                return GridAction.BUY, nearest
            if nearest.side == Direction.SHORT and self._position_book.total_qty() > 0:
                return GridAction.SELL, nearest
        else:  # SHORT
            if nearest.side == Direction.SHORT:
                return GridAction.SELL, nearest
            if nearest.side == Direction.LONG and self._position_book.total_qty() > 0:
                return GridAction.BUY, nearest

        return GridAction.NONE, None

    def _execute_grid_buy(self, level: GridLevel) -> None:
        if self._position_book.is_triggered(level.index):
            return
        if not self._risk.allow_open(self._adapter):
            return
        try:
            trade = self._adapter.place_order(
                symbol=self._symbol,
                direction=Direction.LONG,
                qty=self._grid_cfg.grid_unit_qty,
                price=level.price,
            )
            self._position_book.mark_triggered(level.index)
            self._pending_orders[level.price] = trade
            self._pending_level_map[level.price] = level.index
            _logger.info(
                "GridStrategy buy: level_idx=%d price=%.2f qty=%d",
                level.index, level.price, self._grid_cfg.grid_unit_qty,
            )
        except Exception as exc:
            _logger.error("GridStrategy buy failed: %s", exc)

    def _execute_grid_sell(self, level: GridLevel) -> None:
        if self._position_book.is_triggered(level.index):
            return
        try:
            trade = self._adapter.close_position(
                symbol=self._symbol,
                direction=self._direction,
                qty=self._grid_cfg.grid_unit_qty,
                price=level.price,
            )
            self._position_book.mark_triggered(level.index)
            self._pending_orders[level.price] = trade
            self._pending_level_map[level.price] = level.index
            _logger.info(
                "GridStrategy sell: level_idx=%d price=%.2f qty=%d",
                level.index, level.price, self._grid_cfg.grid_unit_qty,
            )
        except Exception as exc:
            _logger.error("GridStrategy sell failed: %s", exc)

    # ── 公開 API ──────────────────────────────────────────────────────────

    def rebalance(self) -> None:
        """標的漂移後重新對齊格位。"""
        self._position_book.clear_triggers()
        self._grid_cfg.generate_levels()
        _logger.info(
            "GridStrategy: rebalanced，重建 %d 個格位",
            len(self._grid_cfg.levels),
        )

    def get_status(self) -> dict[str, Any]:
        current_price = 0.0
        try:
            current_price = self._adapter.get_price(self._symbol)
        except Exception:
            pass

        return {
            "state": self._state.value,
            "symbol": self._symbol,
            "direction": self._direction.value,
            "strategy_type": "grid",
            "level_count": len(self._grid_cfg.levels),
            "triggered_levels": self._position_book.triggered_count,
            "total_qty": self._position_book.total_qty(),
            "current_price": current_price,
        }

    @property
    def grid_cfg(self) -> GridConfig:
        return self._grid_cfg

    @property
    def position_book(self) -> GridPositionBook:
        return self._position_book
