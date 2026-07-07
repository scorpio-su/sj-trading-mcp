"""
risk/_base.py
-------------
RiskControllerBase：風控共用介面、屬性與邏輯。
子類別必須覆寫 estimate_worst_case。
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from src.grid_martingale_strategy._types import Layer, StrategyState
from src.grid_martingale_strategy.adapters._base import MarketAdapter

_logger = logging.getLogger(__name__)


class RiskControllerBase(ABC):
    """
    風控基底類別。

    Attributes:
        total_capital:          帳戶總資金上限
        max_capital_per_symbol: 單一標的最大佔用資金
        max_add_layers:         最大加碼層數（達到觸發 freeze）
        stop_loss_pct:          總停損觸發百分比（負數，如 -0.15）
        daily_loss_limit:       單日虧損上限百分比（負數，如 -0.05）
        max_position_value:     最大持倉市值
    """

    def __init__(
        self,
        total_capital: float,
        max_capital_per_symbol: float,
        max_add_layers: int,
        stop_loss_pct: float,
        daily_loss_limit: float,
        max_position_value: float,
    ) -> None:
        self.total_capital = total_capital
        self.max_capital_per_symbol = max_capital_per_symbol
        self.max_add_layers = max_add_layers
        self.stop_loss_pct = stop_loss_pct
        self.daily_loss_limit = daily_loss_limit
        self.max_position_value = max_position_value

        self._frozen: bool = False
        self._liquidating: bool = False

    # ── 前置門檻 ──────────────────────────────────────────────────────────

    def pre_check(self, adapter: MarketAdapter, state: StrategyState) -> bool:
        """
        on_price_update 的前置門檻。
        返回 False 表示此次 tick 應跳過（策略不可動作）。
        """
        if state in (StrategyState.STOPPED,):
            return False
        if self._liquidating and state != StrategyState.LIQUIDATING:
            return False
        return True

    # ── 開倉 / 加碼判斷 ───────────────────────────────────────────────────

    def can_open_initial(self, adapter: MarketAdapter) -> bool:
        """是否可建立首次倉位。"""
        if self._frozen or self._liquidating:
            return False
        return adapter.get_available_capital() > 0

    def can_add_layer(self, adapter: MarketAdapter, current_layers: list[Layer]) -> bool:
        """
        馬丁加碼的否決權：必須通過才能加碼。
        否決時自動記錄原因；若達到層數上限則同時執行 freeze。
        """
        if self._frozen:
            self.log_breach("can_add_layer: 策略已凍結")
            return False
        if self._liquidating:
            self.log_breach("can_add_layer: 策略清倉中")
            return False
        if len(current_layers) >= self.max_add_layers:
            self.log_breach(
                f"can_add_layer: 已達最大加碼層數 {self.max_add_layers}（目前 {len(current_layers)} 層）"
            )
            self.freeze()
            return False
        if adapter.get_available_capital() <= 0:
            self.log_breach("can_add_layer: 可用資金不足")
            return False
        return True

    # ── 停損 / 日損 ───────────────────────────────────────────────────────

    def check_stop_loss(self, unrealized_pnl_pct: float) -> bool:
        """
        是否觸發總停損。

        Args:
            unrealized_pnl_pct: 未實現損益百分比（負數 = 虧損）

        Returns:
            True = 觸發停損
        """
        return unrealized_pnl_pct <= self.stop_loss_pct

    def check_daily_limit(self, today_pnl: float) -> bool:
        """
        是否觸發單日虧損上限。

        Args:
            today_pnl: 今日已實現損益（負數 = 虧損）

        Returns:
            True = 觸發單日上限
        """
        if self.total_capital <= 0:
            return False
        return (today_pnl / self.total_capital) <= self.daily_loss_limit

    def check_position_value(
        self,
        adapter: MarketAdapter,
        symbol: str,
        current_price: float,
    ) -> bool:
        """
        持倉市值是否超出 max_position_value。

        Returns:
            True = 超出上限
        """
        qty = adapter.get_position(symbol)
        value = adapter.qty_to_value(qty, current_price)
        return value > self.max_position_value

    # ── 狀態轉換 ──────────────────────────────────────────────────────────

    def trigger_liquidation(self, adapter: MarketAdapter) -> None:
        """發出清倉信號（認賠路徑）。"""
        self._liquidating = True
        self._frozen = False
        _logger.warning("RiskController: trigger_liquidation")

    def freeze(self) -> None:
        """凍結策略（續抱等反彈路徑）。"""
        self._frozen = True
        _logger.warning("RiskController: freeze")

    def unfreeze(self) -> None:
        """解凍（止盈後復原至 running 狀態前呼叫）。"""
        self._frozen = False
        _logger.info("RiskController: unfreeze")

    def log_breach(self, reason: str) -> None:
        """記錄風控觸發原因。"""
        _logger.warning("RiskController breach: %s", reason)

    # ── 資金估算 ──────────────────────────────────────────────────────────

    @abstractmethod
    def estimate_worst_case(self, mart_config: object, price: float) -> float:
        """
        預估最深加碼所需資金，由子類別依市場特性實作。

        Args:
            mart_config: MartingaleConfig 實例
            price:       當前標的價格

        Returns:
            所需資金（元）
        """

    def check_capital_sufficient(
        self,
        mart_config: object,
        adapter: MarketAdapter,
        price: float,
    ) -> bool:
        """
        啟動前驗證：資金是否足夠撐過最深加碼。

        Returns:
            True = 資金充足
        """
        needed = self.estimate_worst_case(mart_config, price)
        available = adapter.get_available_capital()
        if available < needed:
            _logger.warning(
                "資金不足：需 %.2f，可用 %.2f", needed, available
            )
            return False
        return True

    # ── 狀態屬性 ──────────────────────────────────────────────────────────

    @property
    def is_frozen(self) -> bool:
        return self._frozen

    @property
    def is_liquidating(self) -> bool:
        return self._liquidating
