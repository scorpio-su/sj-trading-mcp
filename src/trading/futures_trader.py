"""
futures_trader.py
-----------------
期貨交易模組：提供開多、開空、平多、平空、刪單、查持倉等操作。
octype 由語意方法名稱決定（open_* → OCType.NewPosition，close_* → OCType.Cover）。
"""

from __future__ import annotations

import shioaji as sj
from shioaji import constant

from src.core.api_client import ApiClient

DEFAULT_PRICE_TYPE = constant.FuturesPriceType.LMT
DEFAULT_ORDER_TYPE = constant.OrderType.ROD


class FuturesTrader:
    """
    期貨交易執行器。

    職責：封裝期貨下單、刪單、查持倉操作。
    依賴 ApiClient，不直接操作 Shioaji instance。
    """

    def __init__(self, client: ApiClient) -> None:
        self._client = client

    # ------------------------------------------------------------------
    # Contract
    # ------------------------------------------------------------------

    def get_contract(self, symbol: str) -> sj.contracts.Contract:
        """
        取得期貨合約。

        Args:
            symbol: 期貨代號，例如 'TXFR1'（台指期近月）

        Returns:
            Shioaji Contract 物件

        Raises:
            ValueError: 找不到合約
        """
        contract = self._client.api.Contracts.Futures.get(symbol)
        if contract is None:
            raise ValueError(f"找不到期貨合約：{symbol!r}")
        return contract

    # ------------------------------------------------------------------
    # Open positions
    # ------------------------------------------------------------------

    def open_long(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """
        開多倉（Buy + OCType.NewPosition）。

        Args:
            symbol:   期貨代號
            price:    委託限價
            quantity: 委託口數（預設 1 口）

        Returns:
            Trade 物件
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Buy,
            price=price,
            quantity=quantity,
            octype=constant.FuturesOCType.New,
        )
        return self._client.api.place_order(contract, order)

    def open_short(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """
        開空倉（Sell + OCType.NewPosition）。

        Args:
            symbol:   期貨代號
            price:    委託限價
            quantity: 委託口數（預設 1 口）

        Returns:
            Trade 物件
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Sell,
            price=price,
            quantity=quantity,
            octype=constant.FuturesOCType.New,
        )
        return self._client.api.place_order(contract, order)

    # ------------------------------------------------------------------
    # Close positions
    # ------------------------------------------------------------------

    def close_long(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """
        平多倉（Sell + OCType.Cover）。

        Args:
            symbol:   期貨代號
            price:    委託限價
            quantity: 委託口數（預設 1 口）

        Returns:
            Trade 物件
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Sell,
            price=price,
            quantity=quantity,
            octype=constant.FuturesOCType.Cover,
        )
        return self._client.api.place_order(contract, order)

    def close_short(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """
        平空倉（Buy + OCType.Cover）。

        Args:
            symbol:   期貨代號
            price:    委託限價
            quantity: 委託口數（預設 1 口）

        Returns:
            Trade 物件
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Buy,
            price=price,
            quantity=quantity,
            octype=constant.FuturesOCType.Cover,
        )
        return self._client.api.place_order(contract, order)

    # ------------------------------------------------------------------
    # Cancel
    # ------------------------------------------------------------------

    def cancel(self, trade: sj.order.Trade) -> sj.order.Trade:
        """
        刪除委託單。

        Args:
            trade: 先前下單回傳的 Trade 物件

        Returns:
            更新後的 Trade 物件
        """
        self._client.api.cancel_order(trade)
        return self.update_order_status(trade)

    def update_order(
        self,
        trade: sj.order.Trade,
        price: float | None = None,
        qty: int | None = None,
    ) -> sj.order.Trade:
        """Modify futures order price or reduce quantity.
        期貨改單：改價或減量（二選一）。

        Args:
            trade: original Trade object
            price: new limit price
            qty:   new quantity (can only reduce)

        Raises:
            ValueError: if neither price nor qty is provided
            RuntimeError: if API call fails
        """
        if price is None and qty is None:
            raise ValueError("price 或 qty 至少需傳入一個")
        try:
            if price is not None:
                self._client.api.update_order(trade=trade, price=price)
            else:
                self._client.api.update_order(trade=trade, qty=qty)
            self._client.api.update_status(self._client.api.futopt_account)
            return trade
        except Exception as exc:
            raise RuntimeError(f"期貨改單失敗：{exc}") from exc

    # ------------------------------------------------------------------
    # Status & Positions
    # ------------------------------------------------------------------

    def update_order_status(self, trade: sj.order.Trade) -> sj.order.Trade:
        """更新並回傳最新委託狀態。"""
        self._client.api.update_status(self._client.api.futopt_account)
        return trade

    def list_positions(self) -> list:
        """查詢目前期貨持倉。"""
        positions = self._client.api.list_positions(
            self._client.api.futopt_account,
        )
        return list(positions)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _build_order(
        self,
        action: constant.Action,
        price: float,
        quantity: int,
        octype: constant.FuturesOCType,
    ) -> sj.Order:
        return sj.Order(
            action=action,
            price=price,
            quantity=quantity,
            price_type=DEFAULT_PRICE_TYPE,
            order_type=DEFAULT_ORDER_TYPE,
            octype=octype,
            account=self._client.api.futopt_account,
        )
