"""
test_market.py
--------------
市場資料測試腳本。
執行方式：
    python tests/test_market.py          # 預設模擬模式
    python tests/test_market.py --sim    # 模擬模式
    python tests/test_market.py --real   # 真實模式
"""

from __future__ import annotations

import sys
from pathlib import Path

# 讓 tests/ 目錄下的腳本能找到 src 套件
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.credentials import CredentialsLoader
from src.core.api_client import ApiClient
from src.market.stock_market import StockMarket
from src.market.futures_market import FuturesMarket
from src.market.market_info import MarketInfo

_CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def print_step(message: str) -> None:
    print(f"\n[TEST] {message}")
    print("-" * 50)


def test_stock_snapshot(client: ApiClient) -> None:
    print_step("stock_snapshot — 取得股票即時快照 ['2330', '2317']")
    try:
        market = StockMarket(client)
        result = market.stock_snapshot(["2330", "2317"])
        assert isinstance(result, list), f"預期回傳 list，實際為 {type(result)}"
        print(f"  回傳筆數 : {len(result)}")
        if result:
            print(f"  第一筆   : {result[0]}")
        print("  [PASS] stock_snapshot")
    except Exception as exc:
        print(f"  [FAIL] stock_snapshot — {exc}")


def test_stock_kbars(client: ApiClient) -> None:
    print_step("stock_kbars — 查詢 2330 歷史 K 線")
    try:
        market = StockMarket(client)
        result = market.stock_kbars("2330", "2023-01-15", "2023-01-16")
        assert isinstance(result, dict), f"預期回傳 dict，實際為 {type(result)}"
        for key in ("ts", "open", "close"):
            assert key in result, f"回傳 dict 缺少 key: {key}"
        print(f"  回傳 keys : {list(result.keys())}")
        print(f"  資料筆數  : {len(result.get('ts', []))}")
        print("  [PASS] stock_kbars")
    except Exception as exc:
        print(f"  [FAIL] stock_kbars — {exc}")


def test_stock_ticks(client: ApiClient) -> None:
    print_step("stock_ticks — 查詢 2330 歷史 Tick")
    try:
        market = StockMarket(client)
        result = market.stock_ticks("2330", "2023-01-16")
        assert isinstance(result, dict), f"預期回傳 dict，實際為 {type(result)}"
        for key in ("ts", "close", "volume"):
            assert key in result, f"回傳 dict 缺少 key: {key}"
        print(f"  回傳 keys : {list(result.keys())}")
        print(f"  資料筆數  : {len(result.get('ts', []))}")
        print("  [PASS] stock_ticks")
    except Exception as exc:
        print(f"  [FAIL] stock_ticks — {exc}")


def test_futures_kbars(client: ApiClient) -> None:
    print_step("futures_kbars — 查詢 TXFR1 連續合約 K 線")
    try:
        market = FuturesMarket(client)
        result = market.futures_kbars("TXFR1", "2023-01-15", "2023-01-16")
        assert isinstance(result, dict), f"預期回傳 dict，實際為 {type(result)}"
        for key in ("ts", "open", "close"):
            assert key in result, f"回傳 dict 缺少 key: {key}"
        print(f"  回傳 keys : {list(result.keys())}")
        print(f"  資料筆數  : {len(result.get('ts', []))}")
        print("  [PASS] futures_kbars")
    except Exception as exc:
        print(f"  [FAIL] futures_kbars — {exc}")


def test_market_punish(client: ApiClient) -> None:
    print_step("market_punish — 查詢處置股清單")
    try:
        info = MarketInfo(client)
        result = info.market_punish()
        assert isinstance(result, dict), f"預期回傳 dict，實際為 {type(result)}"
        assert "code" in result, "回傳 dict 缺少 key: code"
        print(f"  回傳 keys  : {list(result.keys())}")
        print(f"  處置股數量 : {len(result.get('code', []))}")
        print("  [PASS] market_punish")
    except Exception as exc:
        print(f"  [FAIL] market_punish — {exc}")


def test_market_notice(client: ApiClient) -> None:
    print_step("market_notice — 查詢注意股清單")
    try:
        info = MarketInfo(client)
        result = info.market_notice()
        assert isinstance(result, dict), f"預期回傳 dict，實際為 {type(result)}"
        assert "code" in result, "回傳 dict 缺少 key: code"
        print(f"  回傳 keys  : {list(result.keys())}")
        print(f"  注意股數量 : {len(result.get('code', []))}")
        print("  [PASS] market_notice")
    except Exception as exc:
        print(f"  [FAIL] market_notice — {exc}")


def main(simulation: bool = True) -> None:
    mode_label = "模擬" if simulation else "真實"
    print("=" * 60)
    print(f"  市場資料測試  [{mode_label}模式]")
    print("=" * 60)

    creds = CredentialsLoader().load_first_valid(
        _CONFIG_DIR / "credentials.json",
        _CONFIG_DIR / "credentials.txt",
    )

    with ApiClient(creds, simulation=simulation) as client:
        test_stock_snapshot(client)
        test_stock_kbars(client)
        test_stock_ticks(client)
        test_futures_kbars(client)
        test_market_punish(client)
        test_market_notice(client)

    print("\n[TEST] 測試完成，ApiClient 已自動登出。")


if __name__ == "__main__":
    if "--real" in sys.argv:
        main(simulation=False)
    else:
        main(simulation=True)
