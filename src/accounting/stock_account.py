"""
stock_account.py
----------------
股票帳務模組：提供帳戶餘額、交易限額、交割款查詢等操作。
Stock accounting module: provides account balance, trading limits, and settlement queries.
"""

from __future__ import annotations

from src.core.api_client import ApiClient


class StockAccount:
    """
    股票帳務查詢執行器。
    Stock account query executor.

    職責：封裝股票帳務相關查詢操作。
    Responsibility: encapsulates stock account-related query operations.
    依賴 ApiClient，不直接操作 Shioaji instance。
    Depends on ApiClient; does not operate Shioaji instance directly.
    """

    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def account_balance(self) -> dict:
        """
        查詢股票帳戶餘額。
        Query stock account balance.

        Returns:
            dict with keys:
                - date (str): 查詢日期 / query date
                - acc_balance (float): 帳戶餘額 / account balance
                - status (str): 帳戶狀態 / account status

        Raises:
            RuntimeError: Shioaji API 呼叫失敗時拋出 / raised when Shioaji API call fails
        """
        try:
            balance = self._client.api.account_balance(
                account=self._client.api.stock_account
            )
            return {
                "date": balance.date,
                "acc_balance": float(balance.acc_balance),
                "status": str(balance.status),
            }
        except Exception as exc:
            raise RuntimeError(f"account_balance failed: {exc}") from exc

    def trading_limits(self) -> dict:
        """
        查詢股票交易限額。
        Query stock trading limits.

        Returns:
            dict with keys:
                - trading_limit (int): 交易限額 / trading limit
                - trading_used (int): 已使用交易額 / used trading amount
                - trading_available (int): 可用交易額 / available trading amount
                - margin_limit (int): 融資限額 / margin limit
                - margin_used (int): 已使用融資額 / used margin amount
                - margin_available (int): 可用融資額 / available margin amount
                - short_limit (int): 融券限額 / short selling limit
                - short_used (int): 已使用融券額 / used short selling amount
                - short_available (int): 可用融券額 / available short selling amount

        Raises:
            RuntimeError: Shioaji API 呼叫失敗時拋出 / raised when Shioaji API call fails
        """
        try:
            limits = self._client.api.trading_limits(
                self._client.api.stock_account
            )
            return {
                "trading_limit": limits.trading_limit,
                "trading_used": limits.trading_used,
                "trading_available": limits.trading_available,
                "margin_limit": limits.margin_limit,
                "margin_used": limits.margin_used,
                "margin_available": limits.margin_available,
                "short_limit": limits.short_limit,
                "short_used": limits.short_used,
                "short_available": limits.short_available,
            }
        except Exception as exc:
            raise RuntimeError(f"trading_limits failed: {exc}") from exc

    def list_settlements(self) -> list[dict]:
        """
        查詢股票交割款明細。
        Query stock settlement details.

        Returns:
            list of dicts, each with keys:
                - date (str): 交割日期 / settlement date
                - amount (float): 交割金額 / settlement amount
                - t_money (float): T日金額 / T-day money
                - t1_money (float): T+1日金額 / T+1-day money
                - t2_money (float): T+2日金額 / T+2-day money

        Raises:
            RuntimeError: Shioaji API 呼叫失敗時拋出 / raised when Shioaji API call fails
        """
        try:
            settlements = self._client.api.settlements(
                self._client.api.stock_account
            )
            return [
                {
                    "date": str(item.date),
                    "amount": float(item.amount),
                    "T": int(item.T),
                }
                for item in settlements
            ]
        except Exception as exc:
            raise RuntimeError(f"list_settlements failed: {exc}") from exc
