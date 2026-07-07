"""
main.py
-------
sj_trading_framework 快速測試入口（模擬模式）。

執行方式（在 sj_trading_framework/ 目錄下）：
    python main.py                  # 股票 + 期貨 + 選擇權 + 網格 + 馬丁都測
    python main.py stock            # 只測股票
    python main.py futures          # 只測期貨
    python main.py options          # 只測選擇權
    python main.py grid             # 只測純網格策略（現股）
    python main.py grid_futures     # 只測純網格策略（期貨）
    python main.py martingale       # 只測純馬丁策略（現股）
    python main.py martingale_futures  # 只測純馬丁策略（期貨）
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_ROOT))

from src.core.credentials import Credentials, CredentialsLoader

_CONFIG_DIR = _HERE / "config"

def _load_credentials() -> Credentials:
    return CredentialsLoader().load_first_valid(
        _CONFIG_DIR / "credentials.json",
        _CONFIG_DIR / "credentials.txt",
    )


from src.core.api_client import ApiClient
from src.trading.stock_trader import StockTrader
from src.trading.futures_trader import FuturesTrader
from src.trading.options_trader import OptionsTrader
from src.grid_martingale_strategy import (
    build_grid_strategy,
    build_martingale_strategy,
    GridConfig,
    MartingaleConfig,
    MarketType,
    Direction,
    GridMode,
    QtyMode,
)

SIMULATION      = False
STOCK_SYMBOL    = "2330"              # 台積電
FUTURES_SYMBOL  = "TXFR1"            # 台指期近月
OPTIONS_SYMBOL  = "TXO202401C18000"  # 台指選 2024/01 Call 18000（依實際修改）
GRID_STOCK_SYMBOL   = "2330"         # 網格策略測試用股票
GRID_FUTURES_SYMBOL = "TXFR1"        # 網格策略測試用期貨


# ── 輔助列印 ──────────────────────────────────────────────────────────────

def _sep(title: str) -> None:
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}")


def _step(msg: str) -> None:
    print(f"\n[TEST] {msg}")
    print("-" * 50)


# ── 股票測試 ──────────────────────────────────────────────────────────────

def test_stock(client: ApiClient) -> None:
    _sep(f"股票測試  ({STOCK_SYMBOL} 台積電)")
    trader = StockTrader(client)

    _step("取得合約資訊")
    contract = trader.get_contract(STOCK_SYMBOL)
    print(f"  代號     : {contract.code}")
    print(f"  名稱     : {contract.name}")
    print(f"  參考價   : {contract.reference}")
    print(f"  漲停價   : {contract.limit_up}")
    print(f"  跌停價   : {contract.limit_down}")

    ref = contract.reference

    _step(f"以參考價 {ref} 買進 1 張")
    trade = trader.buy(STOCK_SYMBOL, price=ref, quantity=1)
    print(f"  委託單號 : {trade.order.id}")
    print(f"  動作     : {trade.order.action}")
    print(f"  委託價   : {trade.order.price}")
    print(f"  狀態     : {trade.status.status}")

    _step("更新委託狀態")
    trade = trader.update_order_status(trade)
    print(f"  最新狀態 : {trade.status.status}")

    _step("刪單")
    trade = trader.cancel(trade)
    print(f"  刪單後狀態 : {trade.status.status}")

    _step("查詢股票持倉")
    positions = trader.list_positions()
    if positions:
        for pos in positions:
            print(f"  {pos.code}  數量={pos.quantity}  均價={pos.price}  損益={pos.pnl}")
    else:
        print("  （無持倉）")


# ── 期貨測試 ──────────────────────────────────────────────────────────────

def test_futures(client: ApiClient) -> None:
    _sep(f"期貨測試  ({FUTURES_SYMBOL} 台指期近月)")
    trader = FuturesTrader(client)

    _step("取得合約資訊")
    contract = trader.get_contract(FUTURES_SYMBOL)
    print(f"  代號     : {contract.code}")
    print(f"  名稱     : {contract.name}")
    print(f"  參考價   : {contract.reference}")
    print(f"  漲停價   : {contract.limit_up}")
    print(f"  跌停價   : {contract.limit_down}")

    ref = contract.reference

    _step(f"以參考價 {ref} 開多 1 口")
    trade = trader.open_long(FUTURES_SYMBOL, price=ref, quantity=1)
    print(f"  委託單號 : {trade.order.id}")
    print(f"  開平倉   : {trade.order.octype}")
    print(f"  委託價   : {trade.order.price}")
    print(f"  狀態     : {trade.status.status}")

    _step("更新委託狀態")
    trade = trader.update_order_status(trade)
    print(f"  最新狀態 : {trade.status.status}")

    _step("刪單")
    trade = trader.cancel(trade)
    print(f"  刪單後狀態 : {trade.status.status}")

    _step("查詢期貨持倉")
    positions = trader.list_positions()
    if positions:
        for pos in positions:
            print(f"  {pos.code}  口數={pos.quantity}  均價={pos.price}  損益={pos.pnl}")
    else:
        print("  （無持倉）")


# ── 選擇權測試 ────────────────────────────────────────────────────────────

def test_options(client: ApiClient) -> None:
    _sep(f"選擇權測試  ({OPTIONS_SYMBOL})")
    trader = OptionsTrader(client)

    _step("取得合約資訊")
    info = trader.contract_info(OPTIONS_SYMBOL)
    print(f"  代號       : {info['code']}")
    print(f"  名稱       : {info['name']}")
    print(f"  到期月     : {info['delivery_month']}")
    print(f"  履約價     : {info['strike_price']}")
    print(f"  買賣權     : {info['option_right']}")
    print(f"  參考價     : {info['reference']}")

    ref = info["reference"]

    _step(f"以參考價 {ref} 開多倉（buy to open）1 口")
    trade = trader.open_long(OPTIONS_SYMBOL, price=ref, quantity=1)
    print(f"  委託單號   : {trade.order.id}")
    print(f"  動作       : {trade.order.action}")
    print(f"  開平倉     : {trade.order.octype}")
    print(f"  委託價     : {trade.order.price}")
    print(f"  狀態       : {trade.status.status}")

    _step("刪單")
    trade = trader.cancel(trade)
    print(f"  刪單後狀態 : {trade.status.status}")

    _step(f"以參考價 {ref} 開空倉（sell to open）1 口")
    trade = trader.open_short(OPTIONS_SYMBOL, price=ref, quantity=1)
    print(f"  委託單號   : {trade.order.id}")
    print(f"  動作       : {trade.order.action}")
    print(f"  開平倉     : {trade.order.octype}")
    print(f"  委託價     : {trade.order.price}")
    print(f"  狀態       : {trade.status.status}")

    _step("刪單")
    trade = trader.cancel(trade)
    print(f"  刪單後狀態 : {trade.status.status}")

    _step("查詢選擇權持倉")
    positions = trader.list_positions()
    if positions:
        for pos in positions:
            print(f"  {pos.code}  口數={pos.quantity}  均價={pos.price}  損益={pos.pnl}")
    else:
        print("  （無持倉）")


# ── 純網格策略測試 ──────────────────────────────────────────────────────────

def test_grid_stock(client: ApiClient) -> None:
    """純網格策略（現股）：建立 → 觸發格位 → 停止。"""
    _sep(f"Grid 策略測試（現股 {GRID_STOCK_SYMBOL}）")

    _step("取得當前股價作為網格中心")
    from src.market.stock_market import StockMarket
    market = StockMarket(client)
    snapshots = market.stock_snapshot([GRID_STOCK_SYMBOL])
    if not snapshots:
        print("  無法取得快照，跳過測試")
        return
    ref_price = float(snapshots[0]["close"])
    upper = round(ref_price * 1.10, 0)
    lower = round(ref_price * 0.90, 0)
    print(f"  參考價: {ref_price}，網格範圍: {lower} ~ {upper}")

    grid_cfg = GridConfig(
        symbol=GRID_STOCK_SYMBOL,
        upper_price=upper,
        lower_price=lower,
        grid_count=10,
        grid_mode=GridMode.ARITHMETIC,
        grid_unit_qty=1,
    )

    _step("build_grid_strategy + initialize")
    strategy = build_grid_strategy(
        market_type=MarketType.STOCK,
        client=client,
        grid_cfg=grid_cfg,
        direction=Direction.LONG,
        risk_cfg={
            "total_capital": 2_000_000.0,
            "max_capital_per_symbol": 1_000_000.0,
            "max_position_value": 1_500_000.0,
        },
    )
    strategy.initialize()
    print(f"  格位數量: {len(grid_cfg.levels)}")

    _step("start + on_price_update")
    strategy.start()
    test_price = grid_cfg.get_buy_levels()[0].price if grid_cfg.get_buy_levels() else lower
    strategy.on_price_update(test_price)

    status = strategy.get_status()
    print(f"  strategy_type : {status['strategy_type']}")
    print(f"  state         : {status['state']}")
    print(f"  triggered     : {status['triggered_levels']}")

    strategy.shutdown()
    print(f"  最終 state: {strategy.state.value}")


def test_grid_futures(client: ApiClient) -> None:
    """純網格策略（期貨）：驗證建立流程。"""
    _sep(f"Grid 策略測試（期貨 {GRID_FUTURES_SYMBOL}）")

    grid_cfg = GridConfig(
        symbol=GRID_FUTURES_SYMBOL,
        upper_price=24000.0,
        lower_price=20000.0,
        grid_count=8,
        grid_mode=GridMode.ARITHMETIC,
        grid_unit_qty=1,
    )
    strategy = build_grid_strategy(
        market_type=MarketType.FUTURES,
        client=client,
        grid_cfg=grid_cfg,
        direction=Direction.LONG,
        risk_cfg={"max_position_value": 400_000.0},
        contract_multiplier=200,
    )
    strategy.initialize()
    strategy.start()
    print(f"  格位數量: {len(grid_cfg.levels)}, state: {strategy.state.value}")
    strategy.shutdown()


# ── 純馬丁策略測試 ────────────────────────────────────────────────────────

def test_martingale_stock(client: ApiClient) -> None:
    """純馬丁策略（現股）：建立 → 首倉 → 停止。"""
    _sep(f"Martingale 策略測試（現股 {GRID_STOCK_SYMBOL}）")

    from src.market.stock_market import StockMarket
    market = StockMarket(client)
    snapshots = market.stock_snapshot([GRID_STOCK_SYMBOL])
    if not snapshots:
        print("  無法取得快照，跳過測試")
        return
    ref_price = float(snapshots[0]["close"])

    mart_cfg = MartingaleConfig(
        symbol=GRID_STOCK_SYMBOL,
        multiplier=2.0,
        add_trigger_pct=-0.05,
        max_add_times=3,
        mart_initial_qty=2,
        take_profit_pct=0.03,
        qty_mode=QtyMode.MULTIPLY,
    )
    print(f"  參考價: {ref_price}，最深加碼口數: {mart_cfg.estimate_max_qty():.0f} 張")

    strategy = build_martingale_strategy(
        market_type=MarketType.STOCK,
        client=client,
        mart_cfg=mart_cfg,
        direction=Direction.LONG,
        risk_cfg={
            "total_capital": 2_000_000.0,
            "max_capital_per_symbol": 1_000_000.0,
            "max_add_layers": 4,
            "stop_loss_pct": -0.15,
            "daily_loss_limit": -0.05,
            "max_position_value": 1_500_000.0,
        },
    )
    strategy.initialize()
    strategy.start()
    strategy.on_price_update(ref_price)

    status = strategy.get_status()
    print(f"  strategy_type : {status['strategy_type']}")
    print(f"  state         : {status['state']}")
    print(f"  layer_count   : {status['layer_count']}")
    print(f"  frozen        : {status['frozen']}")

    strategy.shutdown()


def test_martingale_futures(client: ApiClient) -> None:
    """純馬丁策略（期貨）：驗證建立流程。"""
    _sep(f"Martingale 策略測試（期貨 {GRID_FUTURES_SYMBOL}）")

    mart_cfg = MartingaleConfig(
        symbol=GRID_FUTURES_SYMBOL,
        multiplier=2.0,
        add_trigger_pct=-0.03,
        max_add_times=3,
        mart_initial_qty=1,
        take_profit_pct=0.02,
        qty_mode=QtyMode.MULTIPLY,
    )
    strategy = build_martingale_strategy(
        market_type=MarketType.FUTURES,
        client=client,
        mart_cfg=mart_cfg,
        direction=Direction.LONG,
        risk_cfg={
            "total_capital": 500_000.0,
            "max_add_layers": 4,
            "stop_loss_pct": -0.20,
            "max_position_value": 400_000.0,
        },
        contract_multiplier=200,
    )
    strategy.initialize()
    strategy.start()
    print(f"  state: {strategy.state.value}")
    strategy.shutdown()


# ── 主程式 ────────────────────────────────────────────────────────────────

def main(mode: str = "all") -> None:
    creds = _load_credentials()
    print(f"[main] 模式 = {'模擬' if SIMULATION else '真實'}")

    with ApiClient(creds, simulation=SIMULATION) as client:
        if mode in ("all", "stock"):
            test_stock(client)
        if mode in ("all", "futures"):
            test_futures(client)
        if mode in ("all", "options"):
            test_options(client)
        if mode in ("all", "grid"):
            test_grid_stock(client)
        if mode == "grid_futures":
            test_grid_futures(client)
        if mode in ("all", "martingale"):
            test_martingale_stock(client)
        if mode == "martingale_futures":
            test_martingale_futures(client)

    print("\n[main] 全部測試完成，ApiClient 已自動登出。")


if __name__ == "__main__":
    _mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if _mode not in ("all", "stock", "futures", "options", "grid", "grid_futures", "martingale", "martingale_futures"):
        print("用法: python main.py [all|stock|futures|options|grid|grid_futures|martingale|martingale_futures]")
        sys.exit(1)
    main(_mode)
