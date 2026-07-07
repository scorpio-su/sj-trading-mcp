"""
adapters/_base.py
-----------------
MarketAdapter 抽象介面：策略唯一認識的市場邊界。
strategy.py 全程只透過此介面操作，不感知底層是股票還是期貨。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable

import shioaji as sj

from src.grid_martingale_strategy._types import Direction


class MarketAdapter(ABC):
    """策略通過此介面操作市場，隱藏底層差異。"""

    @abstractmethod
    def get_price(self, symbol: str) -> float:
        """取得即時/快照報價（最新成交價）。"""

    @abstractmethod
    def subscribe(self, symbol: str, callback: Callable[[float], None]) -> None:
        """
        訂閱 Tick 行情。
        每次收到新 Tick 時，以最新成交價呼叫 callback(price: float)。
        """

    @abstractmethod
    def unsubscribe(self, symbol: str) -> None:
        """取消訂閱行情推送。"""

    @abstractmethod
    def place_order(
        self,
        symbol: str,
        direction: Direction,
        qty: int,
        price: float,
    ) -> sj.order.Trade:
        """
        送出限價委託單（開倉/加倉）。

        Args:
            symbol:    標的代碼
            direction: LONG（買進）或 SHORT（賣空）
            qty:       口/張數
            price:     委託限價

        Returns:
            Trade 物件（含委託單號）
        """

    @abstractmethod
    def close_position(
        self,
        symbol: str,
        direction: Direction,
        qty: int,
        price: float,
    ) -> sj.order.Trade:
        """
        送出平倉委託單。

        Args:
            symbol:    標的代碼
            direction: 持倉方向（LONG → 賣出平倉；SHORT → 買回平倉）
            qty:       平倉口/張數
            price:     委託限價
        """

    @abstractmethod
    def cancel_order(self, trade: sj.order.Trade) -> None:
        """撤銷未成交委託。"""

    @abstractmethod
    def refresh_order_status(self, trade: sj.order.Trade) -> sj.order.Trade:
        """
        查詢並更新委託單最新狀態（成交/取消/失敗）。
        回傳同一個 Trade 物件（狀態已被 update_status 就地更新）。
        """

    @abstractmethod
    def get_position(self, symbol: str) -> int:
        """
        查詢目前持倉量（口/張）。
        無持倉時回傳 0。
        """

    @abstractmethod
    def get_available_capital(self) -> float:
        """
        可用資金：
        - 股票 → 交割可用餘額
        - 期貨 → 可用保證金
        """

    @abstractmethod
    def qty_to_value(self, qty: int, price: float) -> float:
        """
        口/張 → 市值。
        - 股票：qty × price × 1000
        - 期貨：qty × price × 契約乘數
        """
