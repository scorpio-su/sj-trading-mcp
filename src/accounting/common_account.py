"""
common_account.py
-----------------
通用帳務模組：提供跨帳戶損益及持倉明細查詢。
Common accounting module: provides cross-account profit/loss and position detail queries.
"""

from __future__ import annotations

from typing import Literal

from src.core.api_client import ApiClient


class CommonAccount:
    """
    通用帳務查詢執行器（股票與期貨共用）。
    Common account query executor (shared between stock and futures accounts).

    職責：封裝跨帳戶的損益查詢與持倉明細查詢。
    Responsibility: encapsulates cross-account profit/loss and position detail queries.
    依賴 ApiClient，不直接操作 Shioaji instance。
    Depends on ApiClient; does not operate Shioaji instance directly.
    """

    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def _get_account(self, account_type: Literal["stock", "futopt"]):
        """
        根據帳戶類型回傳對應的帳戶物件。
        Return the corresponding account object based on account type.

        Args:
            account_type: 帳戶類型，"stock" 為股票帳戶，"futopt" 為期貨/選擇權帳戶
                          Account type: "stock" for stock account, "futopt" for futures/options account

        Returns:
            Shioaji account object (stock_account or futopt_account)
        """
        if account_type == "stock":
            return self._client.api.stock_account
        return self._client.api.futopt_account

    def list_profit_loss(
        self,
        account_type: Literal["stock", "futopt"],
        begin_date: str,
        end_date: str,
    ) -> list[dict]:
        """
        查詢指定期間的損益紀錄。
        Query profit and loss records for a specified period.

        Args:
            account_type: 帳戶類型，"stock" 或 "futopt"
                          Account type: "stock" or "futopt"
            begin_date: 查詢起始日期，格式 "YYYY-MM-DD"
                        Start date in "YYYY-MM-DD" format
            end_date: 查詢結束日期，格式 "YYYY-MM-DD"
                      End date in "YYYY-MM-DD" format

        Returns:
            list of dicts, each with keys:
                - code (str): 商品代號 / instrument code
                - quantity (int): 數量 / quantity
                - buy_price (float): 買進均價 / average buy price
                - sell_price (float): 賣出均價 / average sell price
                - pnl (float): 損益 / profit and loss
                - pr_ratio (float): 損益率 / profit/loss ratio
                - fee (float): 手續費 / fee
                - tax (float): 稅額 / tax
                - trade_date (str): 交易日期 / trade date
                - settle_date (str): 交割日期 / settlement date
                - cond (str): 交易條件 / trade condition

        Raises:
            RuntimeError: Shioaji API 呼叫失敗時拋出 / raised when Shioaji API call fails
        """
        try:
            account = self._get_account(account_type)
            pnl_list = self._client.api.list_profit_loss(
                account,
                begin_date=begin_date,
                end_date=end_date,
            )
            return [
                {
                    "id": item.id,
                    "code": item.code,
                    "quantity": item.quantity,
                    "price": float(item.price),
                    "pnl": float(item.pnl),
                    "pr_ratio": float(item.pr_ratio),
                    "date": str(item.date),
                    "dseq": item.dseq,
                    "cond": str(item.cond),
                    "seqno": item.seqno,
                }
                for item in pnl_list
            ]
        except Exception as exc:
            raise RuntimeError(f"list_profit_loss failed: {exc}") from exc

    def list_position_detail(
        self,
        account_type: Literal["stock", "futopt"],
        detail_id: str | None = None,
    ) -> list[dict]:
        """
        查詢持倉明細。可查詢全部明細或指定明細 ID。
        Query position details. Can query all details or a specific detail by ID.

        Args:
            account_type: 帳戶類型，"stock" 或 "futopt"
                          Account type: "stock" or "futopt"
            detail_id: 持倉明細 ID；None 表示查詢全部明細
                       Position detail ID; None means query all details

        Returns:
            list of dicts, each with keys:
                - id (str): 明細 ID / detail ID
                - code (str): 商品代號 / instrument code
                - quantity (int): 數量 / quantity
                - cost_price (float): 成本價 / cost price
                - entry_date (str): 建倉日期 / entry date
                - fee (float): 手續費 / fee

        Raises:
            RuntimeError: Shioaji API 呼叫失敗時拋出 / raised when Shioaji API call fails
        """
        try:
            account = self._get_account(account_type)
            if detail_id is not None:
                details = self._client.api.list_position_detail(
                    account, detail_id=detail_id
                )
            else:
                details = self._client.api.list_position_detail(account)
            return [
                {
                    "date": str(item.date),
                    "code": item.code,
                    "quantity": item.quantity,
                    "price": float(item.price),
                    "last_price": float(item.last_price),
                    "dseq": item.dseq,
                    "direction": str(item.direction),
                    "pnl": float(item.pnl),
                    "currency": str(item.currency),
                    "fee": float(item.fee),
                    "cond": str(item.cond),
                    "ex_dividends": int(item.ex_dividends),
                    "interest": int(item.interest),
                }
                for item in details
            ]
        except Exception as exc:
            raise RuntimeError(f"list_position_detail failed: {exc}") from exc
