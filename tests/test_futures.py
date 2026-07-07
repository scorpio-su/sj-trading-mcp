"""
test_futures.py
---------------
期貨測試腳本（台指期近月 TXFR1）。
執行方式：
    python tests/test_futures.py          # 預設模擬模式
    python tests/test_futures.py --sim    # 模擬模式
    python tests/test_futures.py --real   # 真實下單
"""

from __future__ import annotations

import sys
from pathlib import Path

# 讓 tests/ 目錄下的腳本能找到 src 套件
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.credentials import CredentialsLoader
from src.core.api_client import ApiClient
from src.trading.futures_trader import FuturesTrader

_CONFIG_DIR   = Path(__file__).resolve().parent.parent / "config"
TARGET_SYMBOL = "TXFR1"  # 台指期近月


def print_step(message: str) -> None:
    print(f"\n[TEST] {message}")
    print("-" * 50)


def print_contract_info(contract) -> None:
    print(f"  代號     : {contract.code}")
    print(f"  名稱     : {contract.name}")
    print(f"  參考價   : {contract.reference}")
    print(f"  漲停價   : {contract.limit_up}")
    print(f"  跌停價   : {contract.limit_down}")
    print(f"  最小跳動 : {contract.unit} 點")


def print_trade_info(trade) -> None:
    print(f"  委託單號 : {trade.order.id}")
    print(f"  商品代號 : {trade.contract.code}")
    print(f"  動作     : {trade.order.action}")
    print(f"  開平倉   : {trade.order.octype}")
    print(f"  委託價   : {trade.order.price}")
    print(f"  數量     : {trade.order.quantity} 口")
    print(f"  狀態     : {trade.status.status}")


def print_positions(positions: list) -> None:
    if not positions:
        print("  （無持倉）")
        return
    for pos in positions:
        print(f"  {pos.code}  口數={pos.quantity}  均價={pos.price}  損益={pos.pnl}")


def run_futures_test(trader: FuturesTrader, simulation: bool = True) -> None:
    import shioaji

    # ── Step 1：取得合約 ──────────────────────────────────────────────
    print_step(f"取得 {TARGET_SYMBOL} 合約資訊")
    contract = trader.get_contract(TARGET_SYMBOL)
    print_contract_info(contract)

    ref_price = contract.reference

    # ── Step 2–4：下單 / 更新 / 刪單（TAIFEX 模擬帳戶需簽署 CA 才能下期貨單）──
    print_step(f"以參考價 {ref_price} 開多 {TARGET_SYMBOL} 1 口")
    try:
        trade = trader.open_long(TARGET_SYMBOL, price=ref_price, quantity=1)
        print_trade_info(trade)

        print_step("更新委託狀態")
        trade = trader.update_order_status(trade)
        print(f"  最新狀態 : {trade.status.status}")

        print_step("執行刪單")
        trade = trader.cancel(trade)
        print(f"  刪單後狀態 : {trade.status.status}")

    except shioaji.ServerError as exc:
        if simulation and "406" in str(exc):
            print(f"  [SKIP] 模擬帳戶需在 TAIFEX 簽署 CA 才能下期貨單（{exc}）")
        else:
            raise

    # ── Step 5：查持倉 ────────────────────────────────────────────────
    print_step("查詢期貨持倉")
    positions = trader.list_positions()
    print_positions(positions)


def main(simulation: bool = True) -> None:
    mode_label = "模擬" if simulation else "真實"
    print("=" * 60)
    print(f"  期貨測試  [{mode_label}模式]")
    print("=" * 60)

    creds = CredentialsLoader().load_first_valid(
        _CONFIG_DIR / "credentials.json",
        _CONFIG_DIR / "credentials.txt",
    )

    with ApiClient(creds, simulation=simulation) as client:
        trader = FuturesTrader(client)
        run_futures_test(trader, simulation=simulation)

    print("\n[TEST] 測試完成，ApiClient 已自動登出。")


if __name__ == "__main__":
    if "--real" in sys.argv:
        main(simulation=False)
    else:
        main(simulation=True)
