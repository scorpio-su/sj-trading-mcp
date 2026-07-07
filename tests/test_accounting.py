"""
test_accounting.py
------------------
帳務查詢測試腳本。
執行方式：
    python tests/test_accounting.py          # 預設模擬模式
    python tests/test_accounting.py --sim    # 模擬模式
    python tests/test_accounting.py --real   # 真實模式
"""

from __future__ import annotations

import sys
from pathlib import Path

# 讓 tests/ 目錄下的腳本能找到 src 套件
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.credentials import CredentialsLoader
from src.core.api_client import ApiClient
from src.accounting.stock_account import StockAccount
from src.accounting.futures_account import FuturesAccount
from src.accounting.common_account import CommonAccount

_CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def print_step(message: str) -> None:
    print(f"\n[TEST] {message}")
    print("-" * 50)


def test_account_balance(client: ApiClient) -> None:
    print_step("account_balance — 查詢股票帳戶餘額")
    try:
        acct = StockAccount(client)
        result = acct.account_balance()
        assert isinstance(result, dict), f"預期回傳 dict，實際為 {type(result)}"
        assert "acc_balance" in result, "回傳 dict 缺少 key: acc_balance"
        print(f"  回傳 keys    : {list(result.keys())}")
        print(f"  acc_balance  : {result.get('acc_balance')}")
        print("  [PASS] account_balance")
    except Exception as exc:
        print(f"  [FAIL] account_balance — {exc}")


def test_futures_margin(client: ApiClient) -> None:
    print_step("futures_margin — 查詢期貨保證金")
    try:
        acct = FuturesAccount(client)
        result = acct.futures_margin()
        assert isinstance(result, dict), f"預期回傳 dict，實際為 {type(result)}"
        assert "available_margin" in result, "回傳 dict 缺少 key: available_margin"
        print(f"  回傳 keys       : {list(result.keys())}")
        print(f"  available_margin: {result.get('available_margin')}")
        print("  [PASS] futures_margin")
    except Exception as exc:
        print(f"  [FAIL] futures_margin — {exc}")


def test_list_settlements(client: ApiClient) -> None:
    print_step("list_settlements — 查詢交割款明細")
    try:
        acct = StockAccount(client)
        result = acct.list_settlements()
        assert isinstance(result, list), f"預期回傳 list，實際為 {type(result)}"
        print(f"  回傳筆數 : {len(result)}")
        if result:
            print(f"  第一筆   : {result[0]}")
        print("  [PASS] list_settlements")
    except Exception as exc:
        print(f"  [FAIL] list_settlements — {exc}")


def test_list_profit_loss(client: ApiClient) -> None:
    print_step("list_profit_loss — 查詢股票損益（2024-01）")
    try:
        acct = CommonAccount(client)
        result = acct.list_profit_loss("stock", "2024-01-01", "2024-01-31")
        assert isinstance(result, list), f"預期回傳 list，實際為 {type(result)}"
        print(f"  回傳筆數 : {len(result)}")
        if result:
            print(f"  第一筆   : {result[0]}")
        print("  [PASS] list_profit_loss")
    except Exception as exc:
        print(f"  [FAIL] list_profit_loss — {exc}")


def main(simulation: bool = True) -> None:
    mode_label = "模擬" if simulation else "真實"
    print("=" * 60)
    print(f"  帳務查詢測試  [{mode_label}模式]")
    print("=" * 60)

    creds = CredentialsLoader().load_first_valid(
        _CONFIG_DIR / "credentials.json",
        _CONFIG_DIR / "credentials.txt",
    )

    with ApiClient(creds, simulation=simulation) as client:
        test_account_balance(client)
        test_futures_margin(client)
        test_list_settlements(client)
        test_list_profit_loss(client)

    print("\n[TEST] 測試完成，ApiClient 已自動登出。")


if __name__ == "__main__":
    if "--real" in sys.argv:
        main(simulation=False)
    else:
        main(simulation=True)
