"""
test_stock.py
-------------
股票測試腳本。
執行方式：
    python tests/test_stock.py          # 預設模擬模式
    python tests/test_stock.py --sim    # 模擬模式
    python tests/test_stock.py --real   # 真實下單
"""

from __future__ import annotations

import sys
from pathlib import Path

# 讓 tests/ 目錄下的腳本能找到 src 套件
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.credentials import CredentialsLoader
from src.core.api_client import ApiClient
from src.trading.stock_trader import StockTrader

_CONFIG_DIR  = Path(__file__).resolve().parent.parent / "config"
TARGET_SYMBOL = "2330"  # 台積電


def print_step(message: str) -> None:
    print(f"\n[TEST] {message}")
    print("-" * 50)


def print_contract_info(contract) -> None:
    print(f"  代號     : {contract.code}")
    print(f"  名稱     : {contract.name}")
    print(f"  參考價   : {contract.reference}")
    print(f"  漲停價   : {contract.limit_up}")
    print(f"  跌停價   : {contract.limit_down}")


def print_trade_info(trade) -> None:
    print(f"  委託單號 : {trade.order.id}")
    print(f"  股票代號 : {trade.contract.code}")
    print(f"  動作     : {trade.order.action}")
    print(f"  委託價   : {trade.order.price}")
    print(f"  數量     : {trade.order.quantity} 張")
    print(f"  狀態     : {trade.status.status}")


def print_positions(positions: list) -> None:
    if not positions:
        print("  （無持倉）")
        return
    for pos in positions:
        print(f"  {pos.code}  數量={pos.quantity}  均價={pos.price}  損益={pos.pnl}")


def run_odd_test(trader: StockTrader) -> None:
    print_step(f"零股測試 — 盤中買進 {TARGET_SYMBOL} 100 股（限價）")
    contract = trader.get_contract(TARGET_SYMBOL)
    ref_price = contract.reference
    trade = trader.buy_odd(TARGET_SYMBOL, price=ref_price, quantity=100, intraday=True)
    print_trade_info(trade)

    print_step("刪單（零股）")
    trade = trader.cancel(trade)
    print(f"  刪單後狀態 : {trade.status.status}")


def run_stock_test(trader: StockTrader) -> None:
    # ── Step 1：取得合約 ──────────────────────────────────────────────
    print_step(f"取得 {TARGET_SYMBOL} 合約資訊")
    contract = trader.get_contract(TARGET_SYMBOL)
    print_contract_info(contract)

    ref_price = contract.reference

    # ── Step 2：以參考價買進 1 張 ─────────────────────────────────────
    # print_step(f"以參考價 {ref_price} 買進 {TARGET_SYMBOL} 1 張")
    # trade = trader.buy(TARGET_SYMBOL, price=ref_price, quantity=1)
    # print_trade_info(trade)
    print_step(f"以參考價 1000 買進 {TARGET_SYMBOL} 1 張")
    trade = trader.buy(TARGET_SYMBOL, price=1000, quantity=1)
    print_trade_info(trade)

    # ── Step 3：更新並印出委託狀態 ────────────────────────────────────
    print_step("更新委託狀態")
    trade = trader.update_order_status(trade)
    print(f"  最新狀態 : {trade.status.status}")

    # ── Step 4：刪單 ──────────────────────────────────────────────────
    print_step("執行刪單")
    trade = trader.cancel(trade)
    print(f"  刪單後狀態 : {trade.status.status}")

    # ── Step 5：查持倉 ────────────────────────────────────────────────
    print_step("查詢股票持倉")
    positions = trader.list_positions()
    print_positions(positions)


def main(simulation: bool = True) -> None:
    mode_label = "模擬" if simulation else "真實"
    print("=" * 60)
    print(f"  股票測試  [{mode_label}模式]")
    print("=" * 60)

    creds = CredentialsLoader().load_first_valid(
        _CONFIG_DIR / "credentials.json",
        _CONFIG_DIR / "credentials.txt",
    )

    with ApiClient(creds, simulation=simulation) as client:
        trader = StockTrader(client)
        run_stock_test(trader)
        run_odd_test(trader)

    print("\n[TEST] 測試完成，ApiClient 已自動登出。")


if __name__ == "__main__":
    if "--real" in sys.argv:
        main(simulation=False)
    else:
        main(simulation=True)
