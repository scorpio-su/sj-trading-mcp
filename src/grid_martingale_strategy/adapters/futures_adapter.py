"""
adapters/futures_adapter.py
---------------------------
FuturesAdapter：包裝 FuturesMarket / FuturesTrader / FuturesAccount。
- 支援 LONG / SHORT 雙向
- get_available_capital → available_margin（可用保證金）
- qty_to_value → qty × price × contract_multiplier
"""
from __future__ import annotations

import logging
from typing import Callable

import shioaji as sj

from src.accounting.futures_account import FuturesAccount
from src.market.futures_market import FuturesMarket
from src.trading.futures_trader import FuturesTrader
from src.grid_martingale_strategy._types import Direction
from src.grid_martingale_strategy.adapters._base import MarketAdapter
from src.grid_martingale_strategy.adapters._tick_hub import _TickHub

_logger = logging.getLogger(__name__)

_DEFAULT_CONTRACT_MULTIPLIER = 200  # 台指期每點 200 元


class FuturesAdapter(MarketAdapter):
    """期貨 Adapter，實作 MarketAdapter 介面，支援雙向。"""

    def __init__(
        self,
        market: FuturesMarket,
        trader: FuturesTrader,
        account: FuturesAccount,
        *,
        contract_multiplier: int = _DEFAULT_CONTRACT_MULTIPLIER,
    ) -> None:
        self._market = market
        self._trader = trader
        self._account = account
        self._contract_multiplier = contract_multiplier

    # ── MarketAdapter 實作 ────────────────────────────────────────────────

    def get_price(self, symbol: str) -> float:
        contract = self._trader.get_contract(symbol)
        api = self._trader._client.api
        results = api.snapshots([contract])
        if not results:
            raise RuntimeError(f"無法取得 {symbol!r} 期貨快照")
        return float(results[0].close)

    def subscribe(self, symbol: str, callback: Callable[[float], None]) -> None:
        """訂閱期貨 Tick，每筆 Tick 以最新成交價回呼 callback。"""
        contract = self._trader.get_contract(symbol)
        api = self._trader._client.api

        api.quote.subscribe(
            contract,
            quote_type=sj.constant.QuoteType.Tick,
            version=sj.constant.QuoteVersion.v1,
        )
        _TickHub.get(api).register_fop(symbol, callback)
        _logger.info("FuturesAdapter: 已訂閱 %s", symbol)

    def unsubscribe(self, symbol: str) -> None:
        _TickHub.get(self._trader._client.api).unregister_fop(symbol)
        try:
            contract = self._trader.get_contract(symbol)
            self._trader._client.api.quote.unsubscribe(
                contract,
                quote_type=sj.constant.QuoteType.Tick,
                version=sj.constant.QuoteVersion.v1,
            )
        except Exception as exc:
            _logger.warning("FuturesAdapter: 取消訂閱 %s 失敗：%s", symbol, exc)

    def place_order(
        self,
        symbol: str,
        direction: Direction,
        qty: int,
        price: float,
    ) -> sj.order.Trade:
        if direction == Direction.LONG:
            return self._trader.open_long(symbol, price, qty)
        return self._trader.open_short(symbol, price, qty)

    def close_position(
        self,
        symbol: str,
        direction: Direction,
        qty: int,
        price: float,
    ) -> sj.order.Trade:
        if direction == Direction.LONG:
            return self._trader.close_long(symbol, price, qty)
        return self._trader.close_short(symbol, price, qty)

    def cancel_order(self, trade: sj.order.Trade) -> None:
        self._trader.cancel(trade)

    def refresh_order_status(self, trade: sj.order.Trade) -> sj.order.Trade:
        return self._trader.update_order_status(trade)

    def get_position(self, symbol: str) -> int:
        positions = self._trader.list_positions()
        for pos in positions:
            code = getattr(pos, "code", None) or getattr(pos, "symbol", None)
            if code == symbol:
                qty = getattr(pos, "quantity", 0)
                return int(qty)
        return 0

    def get_available_capital(self) -> float:
        info = self._account.futures_margin()
        return float(info["available_margin"])

    def qty_to_value(self, qty: int, price: float) -> float:
        return qty * price * self._contract_multiplier

    # ── 期貨專屬屬性 ──────────────────────────────────────────────────────

    @property
    def contract_multiplier(self) -> int:
        return self._contract_multiplier

    def get_margin_info(self) -> dict:
        """回傳完整保證金資訊（供 FuturesRisk 使用）。"""
        return self._account.futures_margin()
