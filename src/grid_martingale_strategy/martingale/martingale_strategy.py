"""
martingale_strategy.py
----------------------
MartingaleStrategy：純馬丁策略，虧損加碼、盈利止盈、停損全平。
"""
from __future__ import annotations

import logging
from typing import Any

from src.grid_martingale_strategy._types import Direction, StrategyState
from src.grid_martingale_strategy.adapters._base import MarketAdapter
from src.grid_martingale_strategy.base.base_strategy import BaseStrategy
from src.grid_martingale_strategy.base.risk_policy import MartingaleRiskPolicy
from src.grid_martingale_strategy.martingale.layer_book import LayerBook
from src.grid_martingale_strategy.martingale.martingale_config import MartingaleConfig

_logger = logging.getLogger(__name__)


class MartingaleStrategy(BaseStrategy):
    """
    純馬丁格爾策略。

    不含網格格位邏輯。
    """

    def __init__(
        self,
        adapter: MarketAdapter,
        risk: MartingaleRiskPolicy,
        mart_cfg: MartingaleConfig,
        direction: Direction = Direction.LONG,
    ) -> None:
        super().__init__(adapter, risk, mart_cfg.symbol, direction)
        self._mart_cfg = mart_cfg
        self._layer_book = LayerBook()

    # ── BaseStrategy hooks ────────────────────────────────────────────────

    def _validate_config(self) -> None:
        self._mart_cfg.validate()

    def _prepare(self) -> None:
        price = self._adapter.get_price(self._symbol)
        if not self._risk.capital_sufficient(self._mart_cfg, self._adapter, price):
            raise RuntimeError("資金不足以撐過最深加碼")

    def _should_process_tick(self, price: float) -> bool:
        if self._state == StrategyState.FROZEN:
            if not self._layer_book.is_empty and self._mart_cfg.should_take_profit(
                self._unrealized_pnl_pct(price)
            ):
                self._close_all(price)
            return False

        if self._state == StrategyState.LIQUIDATING:
            return False

        return self._state == StrategyState.RUNNING

    def _handle_price_tick(self, price: float) -> None:
        self._risk.on_tick_check(self._adapter)

        if self._risk.daily_loss_breached(self._journal.today_realized_pnl):
            if not self._risk.is_liquidating:
                _logger.warning(
                    "MartingaleStrategy: 觸發單日虧損上限，今日已實現損益=%.2f",
                    self._journal.today_realized_pnl,
                )
                self._risk.trigger_liquidation(self._adapter)
                self._state = StrategyState.LIQUIDATING
            if not self._layer_book.is_empty:
                self._close_all(price)
            return

        if self._layer_book.is_empty:
            self._try_initial_entry(price)
            return

        pnl_pct = self._unrealized_pnl_pct(price)

        if self._risk.stop_loss_breached(pnl_pct):
            self._risk.trigger_liquidation(self._adapter)
            self._state = StrategyState.LIQUIDATING
            self._close_all(price)
            return

        if self._mart_cfg.should_take_profit(pnl_pct):
            self._close_all(price)
            return

        if self._mart_cfg.should_add(pnl_pct):
            self._try_add_layer(price)

    def _on_fill(self, trade: Any, price: float, qty: int) -> None:
        self._layer_book.append(price, qty)

    def _on_shutdown(self) -> None:
        self._layer_book.clear()

    # ── 馬丁邏輯 ──────────────────────────────────────────────────────────

    def _try_initial_entry(self, price: float) -> None:
        if self._pending_orders:
            return  # 首倉委託尚未確認成交/取消，避免每個 tick 重複下單
        if not self._risk.can_open_initial(self._adapter):
            return

        qty = self._mart_cfg.calc_layer_qty(0)
        try:
            trade = self._adapter.place_order(
                symbol=self._symbol,
                direction=self._direction,
                qty=qty,
                price=price,
            )
            self._pending_orders[price] = trade
            _logger.info(
                "MartingaleStrategy initial entry: price=%.2f qty=%d",
                price, qty,
            )
        except Exception as exc:
            _logger.error("MartingaleStrategy initial entry failed: %s", exc)

    def _try_add_layer(self, price: float) -> None:
        if not self._risk.allow_add_layer(self._adapter, self._layer_book.layers):
            if not self._risk.is_liquidating:
                self._state = StrategyState.FROZEN
            return

        layer_n = self._layer_book.layer_count
        qty = self._mart_cfg.calc_layer_qty(layer_n)
        try:
            trade = self._adapter.place_order(
                symbol=self._symbol,
                direction=self._direction,
                qty=qty,
                price=price,
            )
            self._pending_orders[price] = trade
            _logger.info(
                "MartingaleStrategy add layer: layer=%d price=%.2f qty=%d",
                layer_n, price, qty,
            )
        except Exception as exc:
            _logger.error("MartingaleStrategy add layer failed: %s", exc)

    def _close_all(self, price: float) -> None:
        total_qty = self._mart_cfg.calc_total_qty(self._layer_book.layers)
        if total_qty <= 0:
            return
        try:
            self._adapter.close_position(
                symbol=self._symbol,
                direction=self._direction,
                qty=total_qty,
                price=price,
            )
            avg_cost = self._mart_cfg.calc_avg_cost(self._layer_book.layers)
            pnl_pct = self._unrealized_pnl_pct(price)
            if self._direction == Direction.LONG:
                realized_pnl = self._adapter.qty_to_value(
                    total_qty, price
                ) - self._adapter.qty_to_value(total_qty, avg_cost)
            else:
                realized_pnl = self._adapter.qty_to_value(
                    total_qty, avg_cost
                ) - self._adapter.qty_to_value(total_qty, price)
            _logger.info(
                "MartingaleStrategy close_all: price=%.2f avg_cost=%.2f pnl_pct=%.2f%% qty=%d realized_pnl=%.2f",
                price, avg_cost, pnl_pct * 100, total_qty, realized_pnl,
            )
            self._journal.record_realized_pnl(realized_pnl)
            self._journal.record_event({
                "event": "close_all",
                "price": price,
                "qty": total_qty,
                "avg_cost": avg_cost,
                "pnl_pct": round(pnl_pct, 4),
                "realized_pnl": round(realized_pnl, 2),
            })
            self._layer_book.clear()
            self._pending_orders.clear()
            self._risk.unfreeze()

            if self._state == StrategyState.FROZEN:
                self._state = StrategyState.RUNNING
            elif self._state == StrategyState.LIQUIDATING:
                self._state = StrategyState.STOPPED

        except Exception as exc:
            _logger.error("MartingaleStrategy close_all failed: %s", exc)

    def _unrealized_pnl_pct(self, current_price: float) -> float:
        avg_cost = self._mart_cfg.calc_avg_cost(self._layer_book.layers)
        if avg_cost == 0.0:
            return 0.0
        if self._direction == Direction.LONG:
            return (current_price - avg_cost) / avg_cost
        return (avg_cost - current_price) / avg_cost

    # ── 公開 API ──────────────────────────────────────────────────────────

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
            "strategy_type": "martingale",
            "layer_count": self._layer_book.layer_count,
            "total_qty": self._mart_cfg.calc_total_qty(self._layer_book.layers),
            "avg_cost": round(
                self._mart_cfg.calc_avg_cost(self._layer_book.layers), 4
            ),
            "current_price": current_price,
            "pnl_pct": round(self._unrealized_pnl_pct(current_price), 4)
            if current_price
            else None,
            "frozen": self._risk.is_frozen,
            "liquidating": self._risk.is_liquidating,
        }

    @property
    def mart_cfg(self) -> MartingaleConfig:
        return self._mart_cfg

    @property
    def layer_book(self) -> LayerBook:
        return self._layer_book
