"""
api_client.py
-------------
封裝 Shioaji 的登入、CA 啟動與登出流程。
支援 with 語法，確保 logout 必然執行。
"""

from __future__ import annotations

from types import TracebackType

import shioaji as sj

from .credentials import Credentials

FETCH_CONTRACT_ON_LOGIN = True


class ApiClient:
    """
    Shioaji 連線管理器。

    使用方式：
        with ApiClient(creds, simulation=True) as client:
            api = client.api
    """

    def __init__(self, credentials: Credentials, simulation: bool = True) -> None:
        self._credentials = credentials
        self._simulation = simulation
        self._api: sj.Shioaji | None = None

    # ------------------------------------------------------------------
    # Context manager
    # ------------------------------------------------------------------

    def __enter__(self) -> "ApiClient":
        self._connect()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool:
        self._disconnect()
        return False

    # ------------------------------------------------------------------
    # Public properties
    # ------------------------------------------------------------------

    @property
    def api(self) -> sj.Shioaji:
        if self._api is None:
            raise RuntimeError(
                "ApiClient 尚未連線，請在 with 區塊內使用，或先呼叫 connect()。"
            )
        return self._api

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _connect(self) -> None:
        mode_label = "模擬" if self._simulation else "真實"
        print(f"[ApiClient] 連線中 (Shioaji {sj.__version__}, {mode_label}模式) ...")

        self._api = sj.Shioaji(simulation=self._simulation)
        accounts = self._api.login(
            api_key=self._credentials.api_key,
            secret_key=self._credentials.secret_key,
            fetch_contract=FETCH_CONTRACT_ON_LOGIN,
        )

        self._print_accounts(accounts)

        if self._credentials.has_ca:
            self._activate_ca()

        print("[ApiClient] 連線成功")

    def _activate_ca(self) -> None:
        creds = self._credentials
        if not creds.has_ca:
            raise RuntimeError(
                "真實下單需要 CA 憑證，請在 credentials 檔案中填寫：\n"
                "  ca_path     = <永豐 CA 憑證檔路徑>\n"
                "  ca_password = <CA 密碼>\n"
                "  person_id   = <身分證字號>"
            )
        print("[ApiClient] 啟動 CA 憑證 ...")
        self._api.activate_ca(
            ca_path=creds.ca_path,
            ca_passwd=creds.ca_password,
            person_id=creds.person_id,
        )
        print("[ApiClient] CA 啟動成功")

    def _disconnect(self) -> None:
        if self._api is not None:
            self._api.logout()
            self._api = None
            print("[ApiClient] 已登出")

    @staticmethod
    def _print_accounts(accounts: list) -> None:
        print("[ApiClient] 登入帳戶：")
        for acc in accounts:
            print(
                f"  {acc.account_type} | "
                f"{acc.broker_id}-{acc.account_id} | "
                f"{acc.username}"
            )
