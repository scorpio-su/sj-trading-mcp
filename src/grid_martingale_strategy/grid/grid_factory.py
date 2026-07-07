"""
grid_factory.py
---------------
build_grid_strategy：組裝純網格策略（Composition Root）。
"""
from __future__ import annotations

from src.accounting.futures_account import FuturesAccount
from src.accounting.stock_account import StockAccount
from src.core.api_client import ApiClient
from src.market.futures_market import FuturesMarket
from src.market.stock_market import StockMarket
from src.trading.futures_trader import FuturesTrader
from src.trading.stock_trader import StockTrader

from src.grid_martingale_strategy._types import Direction, MarketType
from src.grid_martingale_strategy.adapters.futures_adapter import FuturesAdapter
from src.grid_martingale_strategy.adapters.stock_adapter import StockAdapter
from src.grid_martingale_strategy.base.risk_policy import GridRiskPolicy
from src.grid_martingale_strategy.grid.grid_config import GridConfig
from src.grid_martingale_strategy.grid.grid_strategy import GridStrategy
from src.grid_martingale_strategy.risk.grid_risk import GridRisk

_DEFAULT_GRID_RISK_CFG: dict = {
    "total_capital": 1_000_000.0,
    "max_capital_per_symbol": 500_000.0,
    "max_position_value": 800_000.0,
}


def build_grid_strategy(
    market_type: MarketType,
    client: ApiClient,
    grid_cfg: GridConfig,
    direction: Direction = Direction.LONG,
    *,
    risk_cfg: dict | None = None,
    contract_multiplier: int = 200,
) -> GridStrategy:
    """
    組裝並回傳 GridStrategy（尚未啟動）。

    使用方式：strategy.initialize() → strategy.start()
    """
    cfg = {**_DEFAULT_GRID_RISK_CFG, **(risk_cfg or {})}
    risk: GridRiskPolicy = GridRisk(**cfg)

    if market_type == MarketType.STOCK:
        if direction == Direction.SHORT:
            raise ValueError("現股市場不支援 SHORT 方向")
        adapter = StockAdapter(
            market=StockMarket(client),
            trader=StockTrader(client),
            account=StockAccount(client),
        )
    else:
        adapter = FuturesAdapter(
            market=FuturesMarket(client),
            trader=FuturesTrader(client),
            account=FuturesAccount(client),
            contract_multiplier=contract_multiplier,
        )

    return GridStrategy(
        adapter=adapter,
        risk=risk,
        grid_cfg=grid_cfg,
        direction=direction,
    )
