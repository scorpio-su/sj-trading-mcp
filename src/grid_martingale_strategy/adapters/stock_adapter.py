"""
adapters/stock_adapter.py
-------------------------
StockAdapter：包裝 StockMarket / StockTrader / StockAccount。
- 只允許 LONG 方向（現股不支援做空）
- 數量單位為張（1 張 = 1000 股）
- get_available_capital → acc_balance（交割可用餘額）
- qty_to_value → qty × price × 1000
"""
from __future__ import annotations

import logging
from typing import Callable

import shioaji as sj

from src.accounting.stock_account import StockAccount
from src.market.stock_market import StockMarket
from src.trading.stock_trader import StockTrader
from src.grid_martingale_strategy._types import Direction
from src.grid_martingale_strategy.adapters._base import MarketAdapter
from src.grid_martingale_strategy.adapters._tick_hub import _TickHub

_logger = logging.getLogger(__name__)

_LOTS_PER_SHARE = 1000  # 1 張 = 1000 股
_PRICE_TOLERANCE = 0.005  # 格位觸發容忍度（0.5%）


class StockAdapter(MarketAdapter):
    """現股 Adapter，實作 MarketAdapter 介面。"""

    def __init__(
        self,
        market: StockMarket,
        trader: StockTrader,
        account: StockAccount,
    ) -> None:
        self._market = market
        self._trader = trader
        self._account = account

    # ── MarketAdapter 實作 ────────────────────────────────────────────────

    def get_price(self, symbol: str) -> float:
        snapshots = self._market.stock_snapshot([symbol])
        if not snapshots:
            raise RuntimeError(f"無法取得 {symbol!r} 快照")
        return float(snapshots[0]["close"])

    def subscribe(self, symbol: str, callback: Callable[[float], None]) -> None:
        """訂閱股票 Tick，每筆 Tick 以最新成交價回呼 callback。"""
        contract = self._trader.get_contract(symbol)
        api = self._trader._client.api

        api.quote.subscribe(
            contract,
            quote_type=sj.constant.QuoteType.Tick,
            version=sj.constant.QuoteVersion.v1,
        )
        _TickHub.get(api).register_stk(symbol, callback)
        _logger.info("StockAdapter: 已訂閱 %s", symbol)

    def unsubscribe(self, symbol: str) -> None:
        _TickHub.get(self._trader._client.api).unregister_stk(symbol)
        try:
            contract = self._trader.get_contract(symbol)
            self._trader._client.api.quote.unsubscribe(
                contract,
                quote_type=sj.constant.QuoteType.Tick,
                version=sj.constant.QuoteVersion.v1,
            )
        except Exception as exc:
            _logger.warning("StockAdapter: 取消訂閱 %s 失敗：%s", symbol, exc)

    def place_order(
        self,
        symbol: str,
        direction: Direction,
        qty: int,
        price: float,
    ) -> sj.order.Trade:
        if direction != Direction.LONG:
            raise ValueError(
                f"StockAdapter 只允許 LONG 方向，收到 {direction.value}"
            )
        return self._trader.buy(symbol, price, qty)

    def close_position(
        self,
        symbol: str,
        direction: Direction,
        qty: int,
        price: float,
    ) -> sj.order.Trade:
        if direction != Direction.LONG:
            raise ValueError(
                f"StockAdapter close_position 只處理 LONG 持倉，收到 {direction.value}"
            )
        return self._trader.sell(symbol, price, qty)

    def cancel_order(self, trade: sj.order.Trade) -> None:
        self._trader.cancel(trade)

    def refresh_order_status(self, trade: sj.order.Trade) -> sj.order.Trade:
        return self._trader.update_order_status(trade)

    def get_position(self, symbol: str) -> int:
        positions = self._trader.list_positions()
        for pos in positions:
            code = getattr(pos, "code", None) or getattr(pos, "stock_id", None)
            if code == symbol:
                qty = getattr(pos, "quantity", 0)
                return int(qty)
        return 0

    def get_available_capital(self) -> float:
        info = self._account.account_balance()
        return float(info["acc_balance"])

    def qty_to_value(self, qty: int, price: float) -> float:
        return qty * price * _LOTS_PER_SHARE
