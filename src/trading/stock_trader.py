"""
stock_trader.py
---------------
股票交易模組：提供買進、賣出、刪單、查持倉等操作。
預設使用限價單（LMT）、ROD 效期。
"""

from __future__ import annotations

import shioaji as sj
from shioaji import constant

from src.core.api_client import ApiClient

DEFAULT_PRICE_TYPE = constant.StockPriceType.LMT
DEFAULT_ORDER_LOT = constant.StockOrderLot.Common
ODD_INTRADAY_ORDER_LOT = constant.StockOrderLot.IntradayOdd  # 盤中零股（限價）
ODD_AFTER_ORDER_LOT = constant.StockOrderLot.Odd  # 盤後零股（市價）


class StockTrader:
    """
    股票交易執行器。

    職責：封裝股票下單、刪單、查持倉操作。
    依賴 ApiClient，不直接操作 Shioaji instance。
    """

    def __init__(self, client: ApiClient) -> None:
        self._client = client

    # ------------------------------------------------------------------
    # Contract
    # ------------------------------------------------------------------

    def get_contract(self, symbol: str) -> sj.contracts.Contract:
        """
        取得股票合約。

        Args:
            symbol: 股票代號，例如 '2330'

        Returns:
            Shioaji Contract 物件

        Raises:
            ValueError: 找不到合約
        """
        contract = self._client.api.Contracts.Stocks.get(symbol)
        if contract is None:
            raise ValueError(f"找不到股票合約：{symbol!r}")
        return contract

    # ------------------------------------------------------------------
    # Orders
    # ------------------------------------------------------------------

    def buy(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """
        市場買進（限價、ROD、整股）。

        Args:
            symbol:   股票代號
            price:    委託限價
            quantity: 委託張數（預設 1 張）

        Returns:
            Trade 物件（含委託單號）
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Buy,
            price=price,
            quantity=quantity,
        )
        return self._client.api.place_order(contract, order)

    def sell(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """
        市場賣出（限價、ROD、整股）。

        Args:
            symbol:   股票代號
            price:    委託限價
            quantity: 委託張數（預設 1 張）

        Returns:
            Trade 物件
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Sell,
            price=price,
            quantity=quantity,
        )
        return self._client.api.place_order(contract, order)

    def buy_odd(
        self,
        symbol: str,
        price: float,
        quantity: int,
        *,
        intraday: bool = True,
    ) -> sj.order.Trade:
        """
        零股買進。

        Args:
            symbol:   股票代號
            price:    委託限價（盤後零股傳 0 即可，以市價成交）
            quantity: 委託股數（非張數）
            intraday: True=盤中零股（限價）；False=盤後零股（市價）
        """
        contract = self.get_contract(symbol)
        order = self._build_odd_order(
            action=constant.Action.Buy,
            price=price,
            quantity=quantity,
            intraday=intraday,
        )
        return self._client.api.place_order(contract, order)

    def sell_odd(
        self,
        symbol: str,
        price: float,
        quantity: int,
        *,
        intraday: bool = True,
    ) -> sj.order.Trade:
        """
        零股賣出。

        Args:
            symbol:   股票代號
            price:    委託限價（盤後零股傳 0 即可，以市價成交）
            quantity: 委託股數（非張數）
            intraday: True=盤中零股（限價）；False=盤後零股（市價）
        """
        contract = self.get_contract(symbol)
        order = self._build_odd_order(
            action=constant.Action.Sell,
            price=price,
            quantity=quantity,
            intraday=intraday,
        )
        return self._client.api.place_order(contract, order)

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

    # ------------------------------------------------------------------
    # Status & Positions
    # ------------------------------------------------------------------

    def update_order_status(self, trade: sj.order.Trade) -> sj.order.Trade:
        """更新並回傳最新委託狀態。"""
        self._client.api.update_status(self._client.api.stock_account)
        return trade

    def list_positions(self) -> list:
        """查詢目前股票持倉。"""
        positions = self._client.api.list_positions(
            self._client.api.stock_account,
            unit=constant.Unit.Share,
        )
        return list(positions)

    def list_trades(self) -> list:
        """Update status and return all trade records (stock + futures).
        更新狀態並回傳所有委託紀錄（含股票與期貨）。

        Returns:
            List of Trade objects
        """
        try:
            self._client.api.update_status(self._client.api.stock_account)
            return list(self._client.api.list_trades())
        except Exception as exc:
            raise RuntimeError(f"查詢委託失敗：{exc}") from exc

    def update_order(
        self,
        trade: sj.order.Trade,
        price: float | None = None,
        qty: int | None = None,
    ) -> sj.order.Trade:
        """Modify order price or reduce quantity (one at a time).
        改單：改價或減量（二選一，不可同時傳入）。

        Args:
            trade: original Trade object
            price: new limit price (for price change)
            qty:   new quantity (can only reduce, not increase)

        Raises:
            ValueError: if neither price nor qty is provided
            RuntimeError: if API call fails
        """
        if price is None and qty is None:
            raise ValueError("price 或 qty 至少需傳入一個 / price or qty must be provided")
        try:
            if price is not None:
                self._client.api.update_order(trade=trade, price=price)
            else:
                self._client.api.update_order(trade=trade, qty=qty)
            self._client.api.update_status(self._client.api.stock_account)
            return trade
        except Exception as exc:
            raise RuntimeError(f"改單失敗：{exc}") from exc

    def market_buy(self, symbol: str, quantity: int = 1) -> sj.order.Trade:
        """Market order buy (MKT price type, IOC, common lot).
        股票市價買進（MKT + IOC，整股）。

        Args:
            symbol:   stock code e.g. '2330'
            quantity: lots (default 1)

        Returns:
            Trade object
        """
        contract = self.get_contract(symbol)
        order = sj.Order(
            action=constant.Action.Buy,
            price=0,
            quantity=quantity,
            price_type=constant.StockPriceType.MKT,
            order_type=constant.OrderType.IOC,
            order_lot=DEFAULT_ORDER_LOT,
            account=self._client.api.stock_account,
        )
        return self._client.api.place_order(contract, order)

    def market_sell(self, symbol: str, quantity: int = 1) -> sj.order.Trade:
        """Market order sell (MKT price type, IOC, common lot).
        股票市價賣出（MKT + IOC，整股）。

        Args:
            symbol:   stock code
            quantity: lots (default 1)

        Returns:
            Trade object
        """
        contract = self.get_contract(symbol)
        order = sj.Order(
            action=constant.Action.Sell,
            price=0,
            quantity=quantity,
            price_type=constant.StockPriceType.MKT,
            order_type=constant.OrderType.IOC,
            order_lot=DEFAULT_ORDER_LOT,
            account=self._client.api.stock_account,
        )
        return self._client.api.place_order(contract, order)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def margin_buy(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """
        融資買進（MarginTrading + Buy）。

        Args:
            symbol:   股票代號
            price:    委託限價
            quantity: 委託張數（預設 1 張）
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Buy,
            price=price,
            quantity=quantity,
            order_cond=constant.StockOrderCond.MarginTrading,
        )
        return self._client.api.place_order(contract, order)

    def margin_sell(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """
        融資賣出／還券（MarginTrading + Sell）。

        Args:
            symbol:   股票代號
            price:    委託限價
            quantity: 委託張數（預設 1 張）
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Sell,
            price=price,
            quantity=quantity,
            order_cond=constant.StockOrderCond.MarginTrading,
        )
        return self._client.api.place_order(contract, order)

    def short_sell(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """
        融券賣出（ShortSelling + Sell）。

        Args:
            symbol:   股票代號
            price:    委託限價
            quantity: 委託張數（預設 1 張）
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Sell,
            price=price,
            quantity=quantity,
            order_cond=constant.StockOrderCond.ShortSelling,
        )
        return self._client.api.place_order(contract, order)

    def short_cover(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """
        融券回補（ShortSelling + Buy）。

        Args:
            symbol:   股票代號
            price:    委託限價
            quantity: 委託張數（預設 1 張）
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Buy,
            price=price,
            quantity=quantity,
            order_cond=constant.StockOrderCond.ShortSelling,
        )
        return self._client.api.place_order(contract, order)

    def _build_order(
        self,
        action: constant.Action,
        price: float,
        quantity: int,
        order_cond: constant.StockOrderCond = constant.StockOrderCond.Cash,
    ) -> sj.Order:
        return sj.Order(
            action=action,
            price=price,
            quantity=quantity,
            price_type=DEFAULT_PRICE_TYPE,
            order_type=constant.OrderType.ROD,
            order_lot=DEFAULT_ORDER_LOT,
            order_cond=order_cond,
            daytrade_short=False,
            account=self._client.api.stock_account,
        )

    def _build_odd_order(
        self,
        action: constant.Action,
        price: float,
        quantity: int,
        intraday: bool,
    ) -> sj.Order:
        if intraday:
            # 盤中零股：限價、ROD
            return sj.Order(
                action=action,
                price=price,
                quantity=quantity,
                price_type=constant.StockPriceType.LMT,
                order_type=constant.OrderType.ROD,
                order_lot=ODD_INTRADAY_ORDER_LOT,
                account=self._client.api.stock_account,
            )
        else:
            # 盤後零股：市價、ROD
            return sj.Order(
                action=action,
                price=0,
                quantity=quantity,
                price_type=constant.StockPriceType.MKT,
                order_type=constant.OrderType.ROD,
                order_lot=ODD_AFTER_ORDER_LOT,
                account=self._client.api.stock_account,
            )
