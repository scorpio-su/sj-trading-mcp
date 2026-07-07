"""
market_info.py
--------------
市場資訊模組：掃描器排行、處置股、注意股。
Market info: scanners, disposition stocks, attention stocks.
"""

from __future__ import annotations
import shioaji as sj
from src.core.api_client import ApiClient

_SCANNER_MAP = {
    "ChangePercentRank": sj.constant.ScannerType.ChangePercentRank,
    "ChangePriceRank":   sj.constant.ScannerType.ChangePriceRank,
    "DayRangeRank":      sj.constant.ScannerType.DayRangeRank,
    "VolumeRank":        sj.constant.ScannerType.VolumeRank,
    "AmountRank":        sj.constant.ScannerType.AmountRank,
}


class MarketInfo:
    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def market_scanners(
        self,
        scanner_type: str,
        ascending: bool = False,
        count: int = 10,
    ) -> list[dict]:
        """Get market rankings by scanner type.
        取得市場排行（掃描器）。

        Args:
            scanner_type: "ChangePercentRank" | "ChangePriceRank" | "DayRangeRank"
                          | "VolumeRank" | "AmountRank"
            ascending:    True for ascending order, False for descending (default False)
            count:        Number of results to return (default 10)

        Returns:
            List of dicts with code, name, close, change_price, total_volume, volume_ratio.

        Raises:
            ValueError: If scanner_type is not recognised.
            RuntimeError: If the API call fails.
        """
        if scanner_type not in _SCANNER_MAP:
            raise ValueError(
                f"Invalid scanner_type '{scanner_type}'. Must be one of {list(_SCANNER_MAP)}"
            )
        try:
            results = self._client.api.scanners(
                scanner_type=_SCANNER_MAP[scanner_type],
                ascending=ascending,
                count=count,
            )
            return [
                {
                    "code":         getattr(r, "code", ""),
                    "name":         getattr(r, "name", ""),
                    "close":        float(getattr(r, "close", 0) or 0),
                    "change_price": float(getattr(r, "change_price", 0) or 0),
                    "total_volume": int(getattr(r, "total_volume", 0) or 0),
                    "volume_ratio": float(getattr(r, "volume_ratio", 0) or 0),
                }
                for r in results
            ]
        except Exception as exc:
            raise RuntimeError(f"market_scanners failed (type={scanner_type}): {exc}") from exc

    def market_punish(self) -> dict:
        """Get list of disposition stocks (處置股).
        取得處置股清單。

        Returns:
            Dict with keys code, start_date, end_date, interval, unit_limit, description
            (each a list of the same length).

        Raises:
            RuntimeError: If the API call fails.
        """
        try:
            punish = self._client.api.punish()
            return {
                "code":        list(punish.code),
                "start_date":  [str(d) for d in punish.start_date],
                "end_date":    [str(d) for d in punish.end_date],
                "interval":    list(punish.interval),
                "unit_limit":  [float(x) if x is not None else None for x in punish.unit_limit],
                "description": list(punish.description),
            }
        except Exception as exc:
            raise RuntimeError(f"market_punish failed: {exc}") from exc

    def market_notice(self) -> dict:
        """Get list of attention stocks (注意股).
        取得注意股清單。

        Returns:
            Dict with keys code, reason, close, announced_date (each a list).

        Raises:
            RuntimeError: If the API call fails.
        """
        try:
            notice = self._client.api.notice()
            return {
                "code":           list(notice.code),
                "reason":         list(notice.reason),
                "close":          [float(x) if x is not None else None for x in notice.close],
                "announced_date": [str(d) for d in notice.announced_date],
            }
        except Exception as exc:
            raise RuntimeError(f"market_notice failed: {exc}") from exc
