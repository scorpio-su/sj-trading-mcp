"""
stock_market.py
---------------
股票市場資料模組：快照、K 線、Tick、資券、券源。
Stock market data: snapshots, kbars, ticks, credit, short sources.
"""

from __future__ import annotations
import shioaji as sj
from src.core.api_client import ApiClient

_QUERY_TYPE_MAP = {
    "AllDay":    sj.constant.TicksQueryType.AllDay,
    "RangeTime": sj.constant.TicksQueryType.RangeTime,
    "LastCount": sj.constant.TicksQueryType.LastCount,
}


class StockMarket:
    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def stock_snapshot(self, symbols: list[str]) -> list[dict]:
        """Get current snapshot for multiple stocks (max 500).
        取得多檔股票即時快照（最多 500 檔）。

        Args:
            symbols: List of stock codes, e.g. ["2330", "2317"]

        Returns:
            List of dicts with snapshot fields per stock.

        Raises:
            RuntimeError: If the API call fails.
        """
        try:
            contracts = [self._client.api.Contracts.Stocks[s] for s in symbols]
            results = self._client.api.snapshots(contracts)
            return [
                {
                    "ts":           r.ts,
                    "code":         r.code,
                    "open":         float(r.open),
                    "high":         float(r.high),
                    "low":          float(r.low),
                    "close":        float(r.close),
                    "change_price": float(r.change_price),
                    "change_rate":  float(r.change_rate),
                    "volume":       int(r.volume),
                    "total_volume": int(r.total_volume),
                    "buy_price":    float(r.buy_price),
                    "sell_price":   float(r.sell_price),
                }
                for r in results
            ]
        except Exception as exc:
            raise RuntimeError(f"stock_snapshot failed for {symbols}: {exc}") from exc

    def stock_kbars(self, symbol: str, start: str, end: str) -> dict:
        """Get historical 1-min K-bars for a stock.
        查詢股票歷史 K 線（1 分鐘）。

        Args:
            symbol: Stock code, e.g. "2330"
            start:  Start date string "YYYY-MM-DD"
            end:    End date string "YYYY-MM-DD"

        Returns:
            Dict with keys ts, open, high, low, close, volume (each a list).

        Raises:
            ValueError: If the stock contract is not found.
            RuntimeError: If the API call fails.
        """
        contract = self._client.api.Contracts.Stocks.get(symbol)
        if contract is None:
            raise ValueError(f"Stock contract not found: {symbol}")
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
            raise RuntimeError(f"stock_kbars failed for {symbol} [{start}~{end}]: {exc}") from exc

    def stock_ticks(
        self,
        symbol: str,
        date: str,
        query_type: str = "AllDay",
        time_start: str | None = None,
        time_end: str | None = None,
        last_cnt: int = 0,
    ) -> dict:
        """Get historical ticks for a stock.
        查詢股票歷史 Tick 資料。

        Args:
            symbol:     Stock code, e.g. "2330"
            date:       Date string "YYYY-MM-DD"
            query_type: "AllDay" | "RangeTime" | "LastCount"
            time_start: Start time string (for RangeTime), e.g. "09:00:00"
            time_end:   End time string (for RangeTime), e.g. "13:30:00"
            last_cnt:   Number of last ticks to retrieve (for LastCount)

        Returns:
            Dict with keys ts, close, volume, bid_price, ask_price, tick_type (each a list).

        Raises:
            ValueError: If the stock contract is not found or query_type is invalid.
            RuntimeError: If the API call fails.
        """
        if query_type not in _QUERY_TYPE_MAP:
            raise ValueError(f"Invalid query_type '{query_type}'. Must be one of {list(_QUERY_TYPE_MAP)}")
        contract = self._client.api.Contracts.Stocks.get(symbol)
        if contract is None:
            raise ValueError(f"Stock contract not found: {symbol}")
        try:
            ticks = self._client.api.ticks(
                contract=contract,
                date=date,
                query_type=_QUERY_TYPE_MAP[query_type],
                time_start=time_start,
                time_end=time_end,
                last_cnt=last_cnt,
            )
            return {
                "ts":        list(ticks.ts),
                "close":     list(ticks.close),
                "volume":    list(ticks.volume),
                "bid_price": list(ticks.bid_price),
                "ask_price": list(ticks.ask_price),
                "tick_type": list(ticks.tick_type),
            }
        except Exception as exc:
            raise RuntimeError(f"stock_ticks failed for {symbol} on {date}: {exc}") from exc

    def credit_enquiries(self, symbols: list[str]) -> list[dict]:
        """Query margin and short balance for stocks.
        查詢股票資券餘額。

        Args:
            symbols: List of stock codes, e.g. ["2330", "2317"]

        Returns:
            List of dicts with stock_id, margin_unit, short_unit, update_time.

        Raises:
            RuntimeError: If the API call fails.
        """
        try:
            contracts = [self._client.api.Contracts.Stocks[s] for s in symbols]
            results = self._client.api.credit_enquires(contracts)
            return [
                {
                    "stock_id":    r.stock_id,
                    "margin_unit": int(r.margin_unit),
                    "short_unit":  int(r.short_unit),
                    "update_time": str(r.update_time),
                }
                for r in results
            ]
        except Exception as exc:
            raise RuntimeError(f"credit_enquiries failed for {symbols}: {exc}") from exc

    def short_stock_sources(self, symbols: list[str]) -> list[dict]:
        """Query available short stock sources.
        查詢可借券來源。

        Args:
            symbols: List of stock codes, e.g. ["2330", "2317"]

        Returns:
            List of dicts with code, short_stock_source, ts.

        Raises:
            RuntimeError: If the API call fails.
        """
        try:
            contracts = [self._client.api.Contracts.Stocks[s] for s in symbols]
            results = self._client.api.short_stock_sources(contracts)
            return [
                {
                    "code":              r.code,
                    "short_stock_source": int(r.short_stock_source),
                    "ts":                int(r.ts),
                }
                for r in results
            ]
        except Exception as exc:
            raise RuntimeError(f"short_stock_sources failed for {symbols}: {exc}") from exc
