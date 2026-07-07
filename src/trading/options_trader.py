"""
options_trader.py
-----------------
選擇權交易模組：提供開多、開空、平多、平空、刪單、查持倉等操作。
octype 由語意方法名稱決定（open_* → OCType.New，close_* → OCType.Cover）。
"""

from __future__ import annotations

import shioaji as sj
from shioaji import constant

from src.core.api_client import ApiClient

DEFAULT_PRICE_TYPE = constant.FuturesPriceType.LMT
DEFAULT_ORDER_TYPE = constant.OrderType.ROD


class OptionsTrader:
    """
    選擇權交易執行器。

    職責：封裝選擇權下單、刪單、查持倉操作。
    依賴 ApiClient，不直接操作 Shioaji instance。
    """

    def __init__(self, client: ApiClient) -> None:
        self._client = client

    # ------------------------------------------------------------------
    # Contract
    # ------------------------------------------------------------------

    def search_contracts(
        self,
        product: str = "TXO",
        delivery_month: str | None = None,
        option_right: str | None = None,
        strike_price: float | None = None,
    ) -> list[dict]:
        """搜尋選擇權合約清單，支援多條件篩選。

        Args:
            product:        商品代號（預設 'TXO'，台指選）
            delivery_month: 到期月份篩選，格式 'YYYYMM'，例如 '202407'；None 表示不篩選
            option_right:   買賣權篩選，'Call' 或 'Put'；None 表示不篩選
            strike_price:   履約價篩選；None 表示不篩選

        Returns:
            合約資訊 list，每筆含 code, delivery_month, option_right, strike_price, reference

        Raises:
            ValueError: 找不到該商品
        """
        product_contracts = self._client.api.Contracts.Options.get(product)
        if product_contracts is None:
            raise ValueError(f"找不到選擇權商品：{product!r}")

        results = []
        for c in product_contracts:
            if delivery_month and str(c.delivery_month) != delivery_month:
                continue
            if option_right and str(c.option_right).lower() != option_right.lower():
                continue
            if strike_price is not None and float(c.strike_price) != strike_price:
                continue
            results.append({
                "code":           c.code,
                "delivery_month": str(c.delivery_month),
                "option_right":   str(c.option_right),
                "strike_price":   float(c.strike_price),
                "reference":      float(c.reference),
                "limit_up":       float(c.limit_up),
                "limit_down":     float(c.limit_down),
            })
        return results

    def get_contract(self, symbol: str) -> sj.contracts.Contract:
        """取得選擇權合約。

        Symbol format: product + YYYYMM + C/P + strike price,
        e.g. 'TXO202401C18000' (台指選 2024/01 Call 18000)。

        Args:
            symbol: options contract code

        Returns:
            Shioaji Contract object

        Raises:
            ValueError: if the contract cannot be found
        """
        contract = self._client.api.Contracts.Options.get(symbol)
        if contract is None:
            raise ValueError(f"找不到選擇權合約：{symbol!r}")
        return contract

    def contract_info(self, symbol: str) -> dict:
        """回傳選擇權合約基本資訊。

        Args:
            symbol: options contract code

        Returns:
            dict with keys: code, name, delivery_month, strike_price,
            option_right, limit_up, limit_down, reference

        Raises:
            ValueError: if the contract cannot be found
        """
        contract = self.get_contract(symbol)
        return {
            "code":           contract.code,
            "name":           contract.name,
            "delivery_month": contract.delivery_month,
            "strike_price":   float(contract.strike_price),
            "option_right":   contract.option_right,
            "limit_up":       float(contract.limit_up),
            "limit_down":     float(contract.limit_down),
            "reference":      float(contract.reference),
        }

    # ------------------------------------------------------------------
    # Open positions
    # ------------------------------------------------------------------

    def open_long(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """開多倉（Buy + OCType.New）。

        買進選擇權合約（買進 Call 或 Put），建立新多頭部位。

        Args:
            symbol:   options contract code e.g. 'TXO202401C18000'
            price:    limit price (權利金)
            quantity: contracts (default 1)

        Returns:
            Trade object

        Raises:
            ValueError: contract not found
            RuntimeError: if API call fails
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Buy,
            price=price,
            quantity=quantity,
            octype=constant.FuturesOCType.New,
        )
        try:
            return self._client.api.place_order(contract, order)
        except Exception as exc:
            raise RuntimeError(f"選擇權開多倉失敗：{exc}") from exc

    def open_short(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """開空倉（Sell + OCType.New）。

        賣出選擇權合約（賣出 Call 或 Put），建立新空頭部位。

        Args:
            symbol:   options contract code
            price:    limit price (權利金)
            quantity: contracts (default 1)

        Returns:
            Trade object

        Raises:
            ValueError: contract not found
            RuntimeError: if API call fails
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Sell,
            price=price,
            quantity=quantity,
            octype=constant.FuturesOCType.New,
        )
        try:
            return self._client.api.place_order(contract, order)
        except Exception as exc:
            raise RuntimeError(f"選擇權開空倉失敗：{exc}") from exc

    # ------------------------------------------------------------------
    # Close positions
    # ------------------------------------------------------------------

    def close_long(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """平多倉（Sell + OCType.Cover）。

        賣出平倉已持有的多頭部位（買進 Call/Put 後平倉）。

        Args:
            symbol:   options contract code
            price:    limit price (權利金)
            quantity: contracts (default 1)

        Returns:
            Trade object

        Raises:
            ValueError: contract not found
            RuntimeError: if API call fails
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Sell,
            price=price,
            quantity=quantity,
            octype=constant.FuturesOCType.Cover,
        )
        try:
            return self._client.api.place_order(contract, order)
        except Exception as exc:
            raise RuntimeError(f"選擇權平多倉失敗：{exc}") from exc

    def close_short(
        self,
        symbol: str,
        price: float,
        quantity: int = 1,
    ) -> sj.order.Trade:
        """平空倉（Buy + OCType.Cover）。

        買進平倉已持有的空頭部位（賣出 Call/Put 後平倉）。

        Args:
            symbol:   options contract code
            price:    limit price (權利金)
            quantity: contracts (default 1)

        Returns:
            Trade object

        Raises:
            ValueError: contract not found
            RuntimeError: if API call fails
        """
        contract = self.get_contract(symbol)
        order = self._build_order(
            action=constant.Action.Buy,
            price=price,
            quantity=quantity,
            octype=constant.FuturesOCType.Cover,
        )
        try:
            return self._client.api.place_order(contract, order)
        except Exception as exc:
            raise RuntimeError(f"選擇權平空倉失敗：{exc}") from exc

    # ------------------------------------------------------------------
    # Cancel
    # ------------------------------------------------------------------

    def cancel(self, trade: sj.order.Trade) -> sj.order.Trade:
        """刪除選擇權委託單。

        Args:
            trade: Trade object returned by a previous place_order call

        Returns:
            Updated Trade object

        Raises:
            RuntimeError: if API call fails
        """
        try:
            self._client.api.cancel_order(trade)
            self._client.api.update_status(self._client.api.futopt_account)
            return trade
        except Exception as exc:
            raise RuntimeError(f"刪單失敗：{exc}") from exc

    # ------------------------------------------------------------------
    # Status & Positions
    # ------------------------------------------------------------------

    def list_positions(self) -> list:
        """查詢目前選擇權（futopt）持倉。

        Returns:
            List of Position objects
        """
        try:
            return list(
                self._client.api.list_positions(self._client.api.futopt_account)
            )
        except Exception as exc:
            raise RuntimeError(f"查詢持倉失敗：{exc}") from exc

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