"""
risk/_martingale_adapter_mixin.py
----------------------------------
MartingaleRiskAdapterMixin：把 RiskControllerBase 的通用方法轉接為
MartingaleRiskPolicy 介面所需的簽名。

MartingaleFuturesRisk / MartingaleStockRisk 過去各自重複實作這些轉接方法，
內容完全相同（皆只是委派給 RiskControllerBase），改為共用此 mixin 避免
日後修改需同步兩份程式碼。使用時需與 RiskControllerBase 的子類別一起多重
繼承（mixin 假設 self 具備 can_add_layer / check_stop_loss /
check_daily_limit / check_capital_sufficient / is_liquidating 等方法）。
"""
from __future__ import annotations

from src.grid_martingale_strategy._types import Layer, StrategyState
from src.grid_martingale_strategy.adapters._base import MarketAdapter


class MartingaleRiskAdapterMixin:
    """
    MartingaleRiskPolicy 介面 <-> RiskControllerBase 的轉接層。

    注意：can_open_initial 不在此重複定義 —— RiskControllerBase 已提供
    同名同簽名的方法，子類別透過一般繼承（而非本 mixin）即可滿足
    MartingaleRiskPolicy 介面的 can_open_initial 抽象方法。
    """

    def allow_tick(self, state: StrategyState) -> bool:
        if state == StrategyState.STOPPED:
            return False
        if self.is_liquidating and state != StrategyState.LIQUIDATING:  # type: ignore[attr-defined]
            return False
        return True

    def allow_add_layer(
        self,
        adapter: MarketAdapter,
        layers: list[Layer],
    ) -> bool:
        return self.can_add_layer(adapter, layers)  # type: ignore[attr-defined]

    def stop_loss_breached(self, unrealized_pnl_pct: float) -> bool:
        return self.check_stop_loss(unrealized_pnl_pct)  # type: ignore[attr-defined]

    def daily_loss_breached(self, today_realized_pnl: float) -> bool:
        return self.check_daily_limit(today_realized_pnl)  # type: ignore[attr-defined]

    def capital_sufficient(
        self,
        mart_config: object,
        adapter: MarketAdapter,
        price: float,
    ) -> bool:
        return self.check_capital_sufficient(mart_config, adapter, price)  # type: ignore[attr-defined]

    def on_tick_check(self, adapter: MarketAdapter) -> None:
        """預設無市場專屬的 tick 健康檢查；期貨等有需要的市場請覆寫。"""
