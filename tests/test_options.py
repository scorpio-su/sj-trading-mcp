"""
test_options.py
---------------
選擇權測試腳本（僅查詢，不測試下單）。
執行方式：
    python tests/test_options.py          # 預設模擬模式
    python tests/test_options.py --sim    # 模擬模式
    python tests/test_options.py --real   # 真實模式

注意：模擬模式下不測試 buy/sell/cancel，僅測試合約查詢與持倉查詢。
"""

from __future__ import annotations

import sys
from pathlib import Path

# 讓 tests/ 目錄下的腳本能找到 src 套件
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import shioaji as sj

from src.core.credentials import CredentialsLoader
from src.core.api_client import ApiClient
from src.trading.options_trader import OptionsTrader

_CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def _find_first_txo_symbol(api: sj.Shioaji) -> str | None:
    """Return the first available TXO Call contract code by parsing the repr."""
    import re
    txo = getattr(api.Contracts.Options, "TXO", None)
    if txo is None:
        return None
    # repr looks like: TXO(TXO20260620200C, TXO20260620200P, ...)
    for code in re.findall(r"TXO\w+C\b", repr(txo)):
        return code
    return None


def print_step(message: str) -> None:
    print(f"\n[TEST] {message}")
    print("-" * 50)


def test_options_contract_info(client: ApiClient) -> None:
    symbol = _find_first_txo_symbol(client.api)
    if symbol is None:
        print_step("options_contract_info — [SKIP] 找不到任何 TXO 合約")
        return
    print_step(f"options_contract_info — 查詢合約資訊 {symbol}")
    try:
        options = OptionsTrader(client)
        result = options.contract_info(symbol)
        assert isinstance(result, dict), f"預期回傳 dict，實際為 {type(result)}"
        for key in ("code", "name", "delivery_month", "strike_price", "option_right"):
            assert key in result, f"回傳 dict 缺少 key: {key}"
        print(f"  代號           : {result.get('code')}")
        print(f"  名稱           : {result.get('name')}")
        print(f"  到期月         : {result.get('delivery_month')}")
        print(f"  履約價         : {result.get('strike_price')}")
        print(f"  買賣權         : {result.get('option_right')}")
        print("  [PASS] options_contract_info")
    except Exception as exc:
        print(f"  [FAIL] options_contract_info — {exc}")


def test_options_positions(client: ApiClient) -> None:
    print_step("options_positions — 查詢選擇權/期貨持倉")
    try:
        options = OptionsTrader(client)
        result = options.list_positions()
        assert isinstance(result, list), f"預期回傳 list，實際為 {type(result)}"
        print(f"  持倉筆數 : {len(result)}")
        if result:
            pos = result[0]
            print(f"  第一筆   : {pos}")
        else:
            print("  （無持倉）")
        print("  [PASS] options_positions")
    except Exception as exc:
        print(f"  [FAIL] options_positions — {exc}")


def main(simulation: bool = True) -> None:
    mode_label = "模擬" if simulation else "真實"
    print("=" * 60)
    print(f"  選擇權測試  [{mode_label}模式]")
    print("=" * 60)
    print("  注意：本腳本不執行買賣委託，僅測試查詢功能。")

    creds = CredentialsLoader().load_first_valid(
        _CONFIG_DIR / "credentials.json",
        _CONFIG_DIR / "credentials.txt",
    )

    with ApiClient(creds, simulation=simulation) as client:
        test_options_contract_info(client)
        test_options_positions(client)

    print("\n[TEST] 測試完成，ApiClient 已自動登出。")


if __name__ == "__main__":
    if "--real" in sys.argv:
        main(simulation=False)
    else:
        main(simulation=True)
