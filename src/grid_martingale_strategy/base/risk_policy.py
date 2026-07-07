"""
risk_policy.py
--------------
風控抽象介面（ISP）：Grid 與 Martingale 各自依賴所需子集。
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from src.grid_martingale_strategy._types import Layer, StrategyState
from src.grid_martingale_strategy.adapters._base import MarketAdapter


class RiskPolicy(ABC):
    """所有策略共用的 tick 門檻。"""

    @abstractmethod
    def allow_tick(self, state: StrategyState) -> bool:
        """是否允許處理本次行情 tick。"""


class GridRiskPolicy(RiskPolicy):
    """純網格策略所需風控：開倉與持倉市值上限。"""

    @abstractmethod
    def allow_open(self, adapter: MarketAdapter) -> bool:
        """是否允許建立新倉位。"""

    @abstractmethod
    def position_value_exceeded(
        self,
        adapter: MarketAdapter,
        symbol: str,
        price: float,
    ) -> bool:
        """持倉市值是否超出上限。"""


class MartingaleRiskPolicy(RiskPolicy):
    """純馬丁策略所需風控：加碼否決、停損、資金估算。"""

    @abstractmethod
    def can_open_initial(self, adapter: MarketAdapter) -> bool:
        """是否可建立首次倉位。"""

    @abstractmethod
    def allow_add_layer(
        self,
        adapter: MarketAdapter,
        layers: list[Layer],
    ) -> bool:
        """馬丁加碼否決權。"""

    @abstractmethod
    def stop_loss_breached(self, unrealized_pnl_pct: float) -> bool:
        """是否觸發總停損。"""

    @abstractmethod
    def daily_loss_breached(self, today_realized_pnl: float) -> bool:
        """是否觸發單日虧損上限。"""

    @abstractmethod
    def on_tick_check(self, adapter: MarketAdapter) -> None:
        """
        每個 tick 的市場專屬健康檢查 hook（如期貨保證金追繳監控）。
        非期貨/無對應檢查的市場可為 no-op。
        """

    @abstractmethod
    def capital_sufficient(
        self,
        mart_config: object,
        adapter: MarketAdapter,
        price: float,
    ) -> bool:
        """啟動前：資金是否足以撐過最深加碼。"""

    @abstractmethod
    def trigger_liquidation(self, adapter: MarketAdapter) -> None:
        """進入清倉路徑。"""

    @abstractmethod
    def unfreeze(self) -> None:
        """止盈後解凍。"""

    @property
    @abstractmethod
    def is_frozen(self) -> bool:
        ...

    @property
    @abstractmethod
    def is_liquidating(self) -> bool:
        ...
