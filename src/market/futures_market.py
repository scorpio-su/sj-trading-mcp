"""
futures_market.py
-----------------
期貨市場資料模組：歷史 K 線。
Futures market data: historical K-bars.
"""

from __future__ import annotations
from src.core.api_client import ApiClient


class FuturesMarket:
    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def futures_kbars(self, symbol: str, start: str, end: str) -> dict:
        """Get historical 1-min K-bars for a futures contract (supports continuous TXFR1/R2).
        查詢期貨歷史 K 線（支援連續合約 TXFR1/R2）。

        Args:
            symbol: Futures code, e.g. "TXFR1", "TXFR2", or a specific month contract
            start:  Start date string "YYYY-MM-DD"
            end:    End date string "YYYY-MM-DD"

        Returns:
            Dict with keys ts, open, high, low, close, volume (each a list).

        Raises:
            ValueError: If the futures contract is not found.
            RuntimeError: If the API call fails.
        """
        contract = self._client.api.Contracts.Futures.get(symbol)
        if contract is None:
            raise ValueError(f"Futures contract not found: {symbol}")
        try:
            kbars = self._client.api.kbars(contract, start=start, end=end)
            return {
                "ts":     list(kbars.ts),
                "open":   list(kbars.Open),
                "high":   list(kbars.High),
                "low":    list(kbars.Low),
                "close":  list(kbars.Close),
                "volume": list(kbars.Volume),
            }
        except Exception as exc:
            raise RuntimeError(f"futures_kbars failed for {symbol} [{start}~{end}]: {exc}") from exc
