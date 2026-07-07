"""
martingale_factory.py
---------------------
build_martingale_strategy：組裝純馬丁策略（Composition Root）。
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
from src.grid_martingale_strategy.base.risk_policy import MartingaleRiskPolicy
from src.grid_martingale_strategy.martingale.martingale_config import MartingaleConfig
from src.grid_martingale_strategy.martingale.martingale_strategy import MartingaleStrategy
from src.grid_martingale_strategy.risk.martingale_futures_risk import MartingaleFuturesRisk
from src.grid_martingale_strategy.risk.martingale_stock_risk import MartingaleStockRisk

_DEFAULT_MART_RISK_CFG: dict = {
    "total_capital": 1_000_000.0,
    "max_capital_per_symbol": 500_000.0,
    "max_add_layers": 4,
    "stop_loss_pct": -0.15,
    "daily_loss_limit": -0.05,
    "max_position_value": 800_000.0,
}


def build_martingale_strategy(
    market_type: MarketType,
    client: ApiClient,
    mart_cfg: MartingaleConfig,
    direction: Direction = Direction.LONG,
    *,
    risk_cfg: dict | None = None,
    contract_multiplier: int = 200,
    margin_per_lot: float = 0.0,
) -> MartingaleStrategy:
    """
    組裝並回傳 MartingaleStrategy（尚未啟動）。

    使用方式：strategy.initialize() → strategy.start()
    """
    cfg = {**_DEFAULT_MART_RISK_CFG, **(risk_cfg or {})}

    if market_type == MarketType.STOCK:
        if direction == Direction.SHORT:
            raise ValueError("現股市場不支援 SHORT 方向")
        adapter = StockAdapter(
            market=StockMarket(client),
            trader=StockTrader(client),
            account=StockAccount(client),
        )
        risk: MartingaleRiskPolicy = MartingaleStockRisk(**cfg)
    else:
        adapter = FuturesAdapter(
            market=FuturesMarket(client),
            trader=FuturesTrader(client),
            account=FuturesAccount(client),
            contract_multiplier=contract_multiplier,
        )
        risk = MartingaleFuturesRisk(
            **cfg,
            contract_multiplier=contract_multiplier,
            margin_per_lot=margin_per_lot,
        )

    return MartingaleStrategy(
        adapter=adapter,
        risk=risk,
        mart_cfg=mart_cfg,
        direction=direction,
    )
