"""
futures_account.py
------------------
期貨帳務模組：提供保證金查詢等操作。
Futures accounting module: provides margin query and related operations.
"""

from __future__ import annotations

from src.core.api_client import ApiClient


class FuturesAccount:
    """
    期貨帳務查詢執行器。
    Futures account query executor.

    職責：封裝期貨帳務相關查詢操作。
    Responsibility: encapsulates futures account-related query operations.
    依賴 ApiClient，不直接操作 Shioaji instance。
    Depends on ApiClient; does not operate Shioaji instance directly.
    """

    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def futures_margin(self) -> dict:
        """
        查詢期貨保證金資訊。
        Query futures margin information.

        Returns:
            dict with keys:
                - yesterday_balance (float): 前日餘額 / yesterday balance
                - today_balance (float): 今日餘額 / today balance
                - deposit_withdrawal (float): 存提款 / deposit and withdrawal
                - fee (float): 手續費 / fee
                - tax (float): 稅額 / tax
                - initial_margin (float): 原始保證金 / initial margin
                - maintenance_margin (float): 維持保證金 / maintenance margin
                - margin_call (float): 追繳保證金 / margin call amount
                - available_margin (float): 可用保證金 / available margin
                - risk_indicator (float): 風險指標 / risk indicator
                - future_open_position (float): 期貨未平倉 / futures open position
                - option_open_position (float): 選擇權未平倉 / options open position
                - future_settle_profitloss (float): 期貨結算損益 / futures settlement profit/loss
                - option_settle_profitloss (float): 選擇權結算損益 / options settlement profit/loss

        Raises:
            RuntimeError: Shioaji API 呼叫失敗時拋出 / raised when Shioaji API call fails
        """
        try:
            margin = self._client.api.margin(
                self._client.api.futopt_account
            )
            return {
                "yesterday_balance": float(margin.yesterday_balance),
                "today_balance": float(margin.today_balance),
                "deposit_withdrawal": float(margin.deposit_withdrawal),
                "fee": float(margin.fee),
                "tax": float(margin.tax),
                "initial_margin": float(margin.initial_margin),
                "maintenance_margin": float(margin.maintenance_margin),
                "margin_call": float(margin.margin_call),
                "available_margin": float(margin.available_margin),
                "risk_indicator": float(margin.risk_indicator),
                "future_open_position": float(margin.future_open_position),
                "option_open_position": float(margin.option_open_position),
                "future_settle_profitloss": float(margin.future_settle_profitloss),
                "option_settle_profitloss": float(margin.option_settle_profitloss),
            }
        except Exception as exc:
            raise RuntimeError(f"futures_margin failed: {exc}") from exc
