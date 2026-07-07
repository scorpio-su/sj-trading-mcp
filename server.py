"""
server.py  ─  永豐 Shioaji MCP Server
"""

from __future__ import annotations

import asyncio
import json
import logging
import logging.handlers
import os
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_CONFIG_DIR = _HERE / "config"

_LOG_DIR = Path(os.getenv("LOG_DIR", "logs"))
_LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        logging.handlers.RotatingFileHandler(
            _LOG_DIR / "server.log",
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        ),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("sj-trading")

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from src.core.api_client import ApiClient
from src.core.credentials import CredentialsLoader
from src.trading.futures_trader import FuturesTrader
from src.trading.stock_trader import StockTrader
from src.market.stock_market import StockMarket
from src.market.futures_market import FuturesMarket
from src.market.market_info import MarketInfo
from src.accounting.stock_account import StockAccount
from src.accounting.futures_account import FuturesAccount
from src.accounting.common_account import CommonAccount
from src.trading.options_trader import OptionsTrader
from src.option_strategy import (
    STRATEGIES,
    get_strategy,
    Action,
    InstrumentType,
    OptionLeg,
    StockLeg,
    FutureLeg,
    PURE_OPTION_STRATEGIES,
    STOCK_LEGGED_STRATEGIES,
    FUTURE_LEGGED_STRATEGIES,
)
from src.grid_martingale_strategy import (
    build_grid_strategy,
    build_martingale_strategy,
    GridConfig,
    MartingaleConfig,
    GridStrategy,
    MartingaleStrategy,
    MarketType as GmMarketType,
    Direction as GmDirection,
    GridMode,
    QtyMode,
)

SERVER_NAME = "sj-trading"


# ── Session ────────────────────────────────────────────────────────────────


class _Session:
    """MCP 生命週期內的單例交易狀態。"""

    def __init__(self) -> None:
        self._client: ApiClient | None = None
        self._simulation: bool = True
        self._stock: StockTrader | None = None
        self._futures: FuturesTrader | None = None
        self._trades: dict[str, Any] = {}  # order_id → Trade
        self._market_stock: StockMarket | None = None
        self._market_futures: FuturesMarket | None = None
        self._market_info: MarketInfo | None = None
        self._stock_acct: StockAccount | None = None
        self._futures_acct: FuturesAccount | None = None
        self._common_acct: CommonAccount | None = None
        self._options: OptionsTrader | None = None
        self._grid_strategies: dict[str, GridStrategy] = {}
        self._mart_strategies: dict[str, MartingaleStrategy] = {}
        self._grid_counter: int = 0
        self._mart_counter: int = 0

    @property
    def connected(self) -> bool:
        return self._client is not None

    @property
    def simulation(self) -> bool:
        return self._simulation

    def connect(self, simulation: bool) -> None:
        creds = CredentialsLoader().load_first_valid(
            _CONFIG_DIR / "credentials.json",
            _CONFIG_DIR / "credentials.txt",
        )
        client = ApiClient(creds, simulation=simulation)
        client.__enter__()
        self._client = client
        self._simulation = simulation
        self._stock = StockTrader(client)
        self._futures = FuturesTrader(client)
        self._market_stock = StockMarket(client)
        self._market_futures = FuturesMarket(client)
        self._market_info = MarketInfo(client)
        self._stock_acct = StockAccount(client)
        self._futures_acct = FuturesAccount(client)
        self._common_acct = CommonAccount(client)
        self._options = OptionsTrader(client)

    def disconnect(self) -> None:
        for s in list(self._grid_strategies.values()):
            try:
                s.shutdown()
            except Exception:
                pass
        for s in list(self._mart_strategies.values()):
            try:
                s.shutdown()
            except Exception:
                pass
        self._grid_strategies.clear()
        self._mart_strategies.clear()
        if self._client is not None:
            self._client.__exit__(None, None, None)
        self._client = None
        self._stock = None
        self._futures = None
        self._market_stock = None
        self._market_futures = None
        self._market_info = None
        self._stock_acct = None
        self._futures_acct = None
        self._common_acct = None
        self._options = None
        self._trades.clear()

    # ── Grid / Martingale strategy management ──────────────────────────────

    def _require_client(self) -> ApiClient:
        if self._client is None:
            raise RuntimeError("尚未連線，請先呼叫 connect_api。")
        return self._client

    def grid_add(self, strategy: GridStrategy) -> str:
        self._grid_counter += 1
        sid = f"grid-{self._grid_counter}"
        self._grid_strategies[sid] = strategy
        return sid

    def grid_get(self, sid: str) -> GridStrategy:
        s = self._grid_strategies.get(sid)
        if s is None:
            raise ValueError(f"找不到網格策略 {sid!r}，請先呼叫 grid_create。")
        return s

    def grid_remove(self, sid: str) -> None:
        self._grid_strategies.pop(sid, None)

    def grid_list_all(self) -> dict[str, GridStrategy]:
        return dict(self._grid_strategies)

    def mart_add(self, strategy: MartingaleStrategy) -> str:
        self._mart_counter += 1
        sid = f"mart-{self._mart_counter}"
        self._mart_strategies[sid] = strategy
        return sid

    def mart_get(self, sid: str) -> MartingaleStrategy:
        s = self._mart_strategies.get(sid)
        if s is None:
            raise ValueError(f"找不到馬丁策略 {sid!r}，請先呼叫 martingale_create。")
        return s

    def mart_remove(self, sid: str) -> None:
        self._mart_strategies.pop(sid, None)

    def mart_list_all(self) -> dict[str, MartingaleStrategy]:
        return dict(self._mart_strategies)

    def stock(self) -> StockTrader:
        if self._stock is None:
            raise RuntimeError("尚未連線，請先呼叫 connect_api。")
        return self._stock

    def futures(self) -> FuturesTrader:
        if self._futures is None:
            raise RuntimeError("尚未連線，請先呼叫 connect_api。")
        return self._futures

    def market_stock(self) -> StockMarket:
        if self._market_stock is None:
            raise RuntimeError("尚未連線，請先呼叫 connect_api。")
        return self._market_stock

    def market_futures(self) -> FuturesMarket:
        if self._market_futures is None:
            raise RuntimeError("尚未連線，請先呼叫 connect_api。")
        return self._market_futures

    def market_info(self) -> MarketInfo:
        if self._market_info is None:
            raise RuntimeError("尚未連線，請先呼叫 connect_api。")
        return self._market_info

    def stock_acct(self) -> StockAccount:
        if self._stock_acct is None:
            raise RuntimeError("尚未連線，請先呼叫 connect_api。")
        return self._stock_acct

    def futures_acct(self) -> FuturesAccount:
        if self._futures_acct is None:
            raise RuntimeError("尚未連線，請先呼叫 connect_api。")
        return self._futures_acct

    def common_acct(self) -> CommonAccount:
        if self._common_acct is None:
            raise RuntimeError("尚未連線，請先呼叫 connect_api。")
        return self._common_acct

    def options(self) -> OptionsTrader:
        if self._options is None:
            raise RuntimeError("尚未連線，請先呼叫 connect_api。")
        return self._options

    def record_trade(self, trade: Any) -> None:
        self._trades[str(trade.order.id)] = trade

    def get_trade(self, order_id: str) -> Any | None:
        return self._trades.get(order_id)


_session = _Session()
mcp = FastMCP(
    SERVER_NAME,
    host=os.getenv("MCP_HOST", "0.0.0.0"),
    port=int(os.getenv("MCP_PORT", "9090")),
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False,
    ),
)


# ── Serialization helpers ──────────────────────────────────────────────────


def _trade_dict(trade: Any) -> dict:
    try:
        return {
            "id": str(trade.order.id),
            "status": str(trade.status.status),
            "action": str(trade.order.action),
            "price": float(trade.order.price),
            "quantity": int(trade.order.quantity),
            "filled_quantity": int(trade.status.deal_quantity),
            "symbol": str(trade.contract.code),
            "name": str(trade.contract.name),
        }
    except Exception as exc:
        return {"raw": str(trade), "error": str(exc)}


def _position_dict(pos: Any) -> dict:
    try:
        return {
            "code": str(pos.code),
            "quantity": int(pos.quantity),
            "direction": str(pos.direction),
            "price": float(pos.price),
            "last_price": float(pos.last_price),
            "pnl": float(pos.pnl),
        }
    except Exception as exc:
        return {"raw": str(pos), "error": str(exc)}


def _ok(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


# ── Connection tools ───────────────────────────────────────────────────────


@mcp.tool()
async def connect_api(simulation: bool = True) -> str:
    """
    連線到永豐 Shioaji API。

    Args:
        simulation: True=模擬模式（預設，安全），False=真實下單（需 CA 憑證）
    """
    if _session.connected:
        return "已連線中，請先呼叫 disconnect_api 再重新連線。"
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, _session.connect, simulation)
    mode = "模擬" if simulation else "真實"
    log.info("API 連線成功（%s模式）", mode)
    return f"連線成功（{mode}模式）"


@mcp.tool()
async def disconnect_api() -> str:
    """登出並斷開 Shioaji 連線。"""
    if not _session.connected:
        return "目前未連線。"
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, _session.disconnect)
    log.info("API 已登出")
    return "已成功登出。"


@mcp.tool()
def connection_status() -> str:
    """查詢目前 API 連線狀態。"""
    if _session.connected:
        return f"已連線（{'模擬' if _session.simulation else '真實'}模式）"
    return "未連線，請呼叫 connect_api。"


# ── Stock tools ────────────────────────────────────────────────────────────


@mcp.tool()
def stock_buy(symbol: str, price: float, quantity: int = 1) -> str:
    """
    股票限價買進（整股，ROD）。

    Args:
        symbol:   股票代號，例如 '2330'（台積電）
        price:    委託限價
        quantity: 委託張數（預設 1 張）
    """
    trade = _session.stock().buy(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def stock_sell(symbol: str, price: float, quantity: int = 1) -> str:
    """
    股票限價賣出（整股，ROD）。

    Args:
        symbol:   股票代號
        price:    委託限價
        quantity: 委託張數（預設 1 張）
    """
    trade = _session.stock().sell(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def stock_buy_odd(
    symbol: str, price: float, quantity: int, intraday: bool = True
) -> str:
    """
    零股買進。

    Args:
        symbol:   股票代號
        price:    委託限價（盤後零股填 0）
        quantity: 委託股數（非張數）
        intraday: True=盤中零股；False=盤後零股
    """
    trade = _session.stock().buy_odd(symbol, price, quantity, intraday=intraday)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def stock_sell_odd(
    symbol: str, price: float, quantity: int, intraday: bool = True
) -> str:
    """
    零股賣出。

    Args:
        symbol:   股票代號
        price:    委託限價（盤後零股填 0）
        quantity: 委託股數（非張數）
        intraday: True=盤中零股；False=盤後零股
    """
    trade = _session.stock().sell_odd(symbol, price, quantity, intraday=intraday)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def stock_cancel(order_id: str) -> str:
    """
    刪除股票委託單。

    Args:
        order_id: 委託單 ID（由 stock_buy / stock_sell 回傳的 id 欄位）
    """
    trade = _session.get_trade(order_id)
    if trade is None:
        return _ok({"error": f"找不到委託單 ID：{order_id}"})
    return _ok(_trade_dict(_session.stock().cancel(trade)))


@mcp.tool()
def stock_positions() -> str:
    """查詢目前股票持倉。"""
    return _ok([_position_dict(p) for p in _session.stock().list_positions()])


@mcp.tool()
def stock_contract_info(symbol: str) -> str:
    """
    查詢股票合約基本資訊。

    Args:
        symbol: 股票代號，例如 '2330'
    """
    c = _session.stock().get_contract(symbol)
    return _ok(
        {
            "code": str(c.code),
            "name": str(c.name),
            "exchange": str(c.exchange),
            "category": str(c.category),
            "currency": str(c.currency),
            "limit_up": float(c.limit_up),
            "limit_down": float(c.limit_down),
            "reference": float(c.reference),
        }
    )


# ── Margin / Short tools ───────────────────────────────────────────────────


@mcp.tool()
def stock_margin_buy(symbol: str, price: float, quantity: int = 1) -> str:
    """
    融資買進（MarginTrading + Buy，整股，ROD）。

    Args:
        symbol:   股票代號，例如 '2330'
        price:    委託限價
        quantity: 委託張數（預設 1 張）
    """
    trade = _session.stock().margin_buy(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def stock_margin_sell(symbol: str, price: float, quantity: int = 1) -> str:
    """
    融資賣出／還券（MarginTrading + Sell，整股，ROD）。

    Args:
        symbol:   股票代號
        price:    委託限價
        quantity: 委託張數（預設 1 張）
    """
    trade = _session.stock().margin_sell(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def stock_short_sell(symbol: str, price: float, quantity: int = 1) -> str:
    """
    融券賣出（ShortSelling + Sell，整股，ROD）。

    Args:
        symbol:   股票代號
        price:    委託限價
        quantity: 委託張數（預設 1 張）
    """
    trade = _session.stock().short_sell(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def stock_short_cover(symbol: str, price: float, quantity: int = 1) -> str:
    """
    融券回補（ShortSelling + Buy，整股，ROD）。

    Args:
        symbol:   股票代號
        price:    委託限價
        quantity: 委託張數（預設 1 張）
    """
    trade = _session.stock().short_cover(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


# ── Futures tools ──────────────────────────────────────────────────────────


@mcp.tool()
def futures_open_long(symbol: str, price: float, quantity: int = 1) -> str:
    """
    期貨開多倉（Buy + Open）。

    Args:
        symbol:   期貨代號，例如 'TXFR1'（台指期近月）
        price:    委託限價
        quantity: 委託口數（預設 1 口）
    """
    trade = _session.futures().open_long(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def futures_open_short(symbol: str, price: float, quantity: int = 1) -> str:
    """
    期貨開空倉（Sell + Open）。

    Args:
        symbol:   期貨代號
        price:    委託限價
        quantity: 委託口數（預設 1 口）
    """
    trade = _session.futures().open_short(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def futures_close_long(symbol: str, price: float, quantity: int = 1) -> str:
    """
    期貨平多倉（Sell + Close）。

    Args:
        symbol:   期貨代號
        price:    委託限價
        quantity: 委託口數（預設 1 口）
    """
    trade = _session.futures().close_long(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def futures_close_short(symbol: str, price: float, quantity: int = 1) -> str:
    """
    期貨平空倉（Buy + Close）。

    Args:
        symbol:   期貨代號
        price:    委託限價
        quantity: 委託口數（預設 1 口）
    """
    trade = _session.futures().close_short(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def futures_cancel(order_id: str) -> str:
    """
    刪除期貨委託單。

    Args:
        order_id: 委託單 ID
    """
    trade = _session.get_trade(order_id)
    if trade is None:
        return _ok({"error": f"找不到委託單 ID：{order_id}"})
    return _ok(_trade_dict(_session.futures().cancel(trade)))


@mcp.tool()
def futures_positions() -> str:
    """查詢目前期貨持倉。"""
    return _ok([_position_dict(p) for p in _session.futures().list_positions()])


@mcp.tool()
def futures_contract_info(symbol: str) -> str:
    """
    查詢期貨合約基本資訊。

    Args:
        symbol: 期貨代號，例如 'TXFR1'
    """
    c = _session.futures().get_contract(symbol)
    return _ok(
        {
            "code": str(c.code),
            "name": str(c.name),
            "exchange": str(c.exchange),
            "delivery_month": str(c.delivery_month),
            "underlying_kind": str(c.underlying_kind),
            "limit_up": float(c.limit_up),
            "limit_down": float(c.limit_down),
            "reference": float(c.reference),
        }
    )


# ── Entry point ────────────────────────────────────────────────────────────

# ─────────────────────────────────────────────────────────────────────────────
# Market tools
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool()
async def stock_snapshot(symbols: list[str]) -> str:
    """取得股票即時快照（最多 500 檔）/ Get stock snapshots (max 500 symbols).

    Args:
        symbols: list of stock codes e.g. ['2330', '2317']
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _session.market_stock().stock_snapshot, symbols)
    return _ok(result)


@mcp.tool()
async def stock_kbars(symbol: str, start: str, end: str) -> str:
    """查詢股票歷史 K 線（1 分鐘）/ Query stock 1-min historical K-bars.

    Args:
        symbol: e.g. '2330', start/end: 'YYYY-MM-DD'
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _session.market_stock().stock_kbars, symbol, start, end)
    return _ok(result)


@mcp.tool()
async def stock_ticks(
    symbol: str,
    date: str,
    query_type: str = "AllDay",
    time_start: str | None = None,
    time_end: str | None = None,
    last_cnt: int = 0,
) -> str:
    """查詢股票歷史 Tick / Query stock historical tick data.

    Args:
        symbol: stock code, date: 'YYYY-MM-DD',
        query_type: 'AllDay'/'RangeTime'/'LastCount',
        time_start/time_end: 'HH:MM:SS' for RangeTime, last_cnt: N for LastCount
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        None,
        lambda: _session.market_stock().stock_ticks(symbol, date, query_type, time_start, time_end, last_cnt),
    )
    return _ok(result)


@mcp.tool()
async def stock_credit_enquiries(symbols: list[str]) -> str:
    """查詢股票資券餘額 / Query margin and short balance.

    Args:
        symbols: list of stock codes
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _session.market_stock().credit_enquiries, symbols)
    return _ok(result)


@mcp.tool()
async def stock_short_sources(symbols: list[str]) -> str:
    """查詢可借券來源 / Query available short stock sources.

    Args:
        symbols: list of stock codes
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _session.market_stock().short_stock_sources, symbols)
    return _ok(result)


@mcp.tool()
async def futures_kbars(symbol: str, start: str, end: str) -> str:
    """查詢期貨歷史 K 線（支援連續合約 TXFR1/R2）/ Query futures K-bars.

    Args:
        symbol: e.g. 'TXFR1' or 'TXF202401', start/end: 'YYYY-MM-DD'
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _session.market_futures().futures_kbars, symbol, start, end)
    return _ok(result)


@mcp.tool()
async def market_scanners(scanner_type: str, ascending: bool = False, count: int = 10) -> str:
    """市場排行掃描器 / Market scanner rankings.

    Args:
        scanner_type: 'ChangePercentRank'/'VolumeRank'/'AmountRank'/'ChangePriceRank'/'DayRangeRank',
        ascending: False=descending (gainers), True=ascending (losers), count: result count
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        None, lambda: _session.market_info().market_scanners(scanner_type, ascending, count)
    )
    return _ok(result)


@mcp.tool()
async def market_punish() -> str:
    """查詢處置股清單 / Query disposition stock list."""
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _session.market_info().market_punish)
    return _ok(result)


@mcp.tool()
async def market_notice() -> str:
    """查詢注意股清單 / Query attention stock list."""
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _session.market_info().market_notice)
    return _ok(result)


# ─────────────────────────────────────────────────────────────────────────────
# Accounting tools
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool()
async def account_balance() -> str:
    """查詢股票帳戶餘額 / Query stock account balance."""
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _session.stock_acct().account_balance)
    return _ok(result)


@mcp.tool()
async def stock_trading_limits() -> str:
    """查詢股票交易額度（融資/融券/現股）/ Query stock trading limits."""
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _session.stock_acct().trading_limits)
    return _ok(result)


@mcp.tool()
async def list_settlements() -> str:
    """查詢交割資訊（T/T+1/T+2）/ Query settlement schedule."""
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _session.stock_acct().list_settlements)
    return _ok(result)


@mcp.tool()
async def futures_margin() -> str:
    """查詢期貨保證金（可用保證金、風險指標等）/ Query futures margin info."""
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _session.futures_acct().futures_margin)
    return _ok(result)


@mcp.tool()
async def list_profit_loss(account_type: str, begin_date: str, end_date: str) -> str:
    """查詢已實現損益 / Query realized profit and loss.

    Args:
        account_type: 'stock' or 'futopt',
        begin_date/end_date: 'YYYY-MM-DD'
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        None, lambda: _session.common_acct().list_profit_loss(account_type, begin_date, end_date)
    )
    return _ok(result)


@mcp.tool()
async def list_position_detail(account_type: str, detail_id: str | None = None) -> str:
    """查詢持倉明細 / Query position detail.

    Args:
        account_type: 'stock' or 'futopt', detail_id: specific position ID (optional)
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        None, lambda: _session.common_acct().list_position_detail(account_type, detail_id)
    )
    return _ok(result)


# ─────────────────────────────────────────────────────────────────────────────
# Trading tools (sync)
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool()
def stock_list_trades() -> str:
    """查詢所有委託紀錄（含股票與期貨）/ List all trade records."""
    trades = _session.stock().list_trades()
    return _ok([_trade_dict(t) for t in trades])


@mcp.tool()
def stock_update_order(order_id: str, price: float | None = None, qty: int | None = None) -> str:
    """改股票委託單（改價或減量，二選一）/ Modify stock order price or quantity.

    Args:
        order_id: trade ID from stock_buy/sell,
        price: new limit price (for price change),
        qty: new quantity (can only reduce, not increase)
    """
    trade = _session.get_trade(order_id)
    if trade is None:
        return _ok({"error": f"找不到委託單 ID：{order_id}"})
    updated = _session.stock().update_order(trade, price=price, qty=qty)
    return _ok(_trade_dict(updated))


@mcp.tool()
def stock_market_buy(symbol: str, quantity: int = 1) -> str:
    """股票市價買進（MKT + IOC）/ Market order buy.

    Args:
        symbol: stock code e.g. '2330', quantity: lots (default 1)
    """
    trade = _session.stock().market_buy(symbol, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def stock_market_sell(symbol: str, quantity: int = 1) -> str:
    """股票市價賣出（MKT + IOC）/ Market order sell.

    Args:
        symbol: stock code, quantity: lots (default 1)
    """
    trade = _session.stock().market_sell(symbol, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def futures_update_order(order_id: str, price: float | None = None, qty: int | None = None) -> str:
    """改期貨委託單（改價或減量）/ Modify futures order.

    Args:
        order_id: trade ID from futures_open_*/close_*,
        price: new limit price, qty: new quantity (reduce only)
    """
    trade = _session.get_trade(order_id)
    if trade is None:
        return _ok({"error": f"找不到委託單 ID：{order_id}"})
    updated = _session.futures().update_order(trade, price=price, qty=qty)
    return _ok(_trade_dict(updated))


@mcp.tool()
def options_search_contracts(
    product: str = "TXO",
    delivery_month: str | None = None,
    option_right: str | None = None,
    strike_price: float | None = None,
) -> str:
    """搜尋可用的選擇權合約代號 / Search available options contracts.

    Args:
        product:        商品代號（預設 'TXO' 台指選）
        delivery_month: 到期月份，格式 'YYYYMM'，例如 '202407'；不填則列出所有月份
        option_right:   'Call' 或 'Put'；不填則兩者都列
        strike_price:   履約價，例如 21000.0；不填則列出所有履約價
    """
    return _ok(_session.options().search_contracts(product, delivery_month, option_right, strike_price))


@mcp.tool()
def options_contract_info(symbol: str) -> str:
    """查詢選擇權合約資訊（到期月、履約價、買賣權）/ Query options contract info.

    Args:
        symbol: full options code e.g. 'TXO202401C18000'
    """
    return _ok(_session.options().contract_info(symbol))


@mcp.tool()
def options_open_long(symbol: str, price: float, quantity: int = 1) -> str:
    """選擇權開多倉（Buy + NewPosition，LMT, ROD）/ Buy to open options position.

    買進 Call 或 Put 建立多頭部位。

    Args:
        symbol:   options code e.g. 'TXO202401C18000'
        price:    premium (權利金)
        quantity: contracts (default 1)
    """
    trade = _session.options().open_long(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def options_open_short(symbol: str, price: float, quantity: int = 1) -> str:
    """選擇權開空倉（Sell + NewPosition，LMT, ROD）/ Sell to open options position.

    賣出 Call 或 Put 建立空頭部位。

    Args:
        symbol:   options code
        price:    premium (權利金)
        quantity: contracts (default 1)
    """
    trade = _session.options().open_short(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def options_close_long(symbol: str, price: float, quantity: int = 1) -> str:
    """選擇權平多倉（Sell + Cover，LMT, ROD）/ Sell to close long options position.

    賣出平倉已持有的多頭（買進 Call/Put 後平倉）。

    Args:
        symbol:   options code
        price:    premium (權利金)
        quantity: contracts (default 1)
    """
    trade = _session.options().close_long(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def options_close_short(symbol: str, price: float, quantity: int = 1) -> str:
    """選擇權平空倉（Buy + Cover，LMT, ROD）/ Buy to close short options position.

    買進平倉已持有的空頭（賣出 Call/Put 後平倉）。

    Args:
        symbol:   options code
        price:    premium (權利金)
        quantity: contracts (default 1)
    """
    trade = _session.options().close_short(symbol, price, quantity)
    _session.record_trade(trade)
    return _ok(_trade_dict(trade))


@mcp.tool()
def options_cancel(order_id: str) -> str:
    """刪除選擇權委託單 / Cancel options order.

    Args:
        order_id: trade ID from options_buy/options_sell
    """
    trade = _session.get_trade(order_id)
    if trade is None:
        return _ok({"error": f"找不到委託單 ID：{order_id}"})
    return _ok(_trade_dict(_session.options().cancel(trade)))


@mcp.tool()
def options_positions() -> str:
    """查詢選擇權/期貨持倉 / List options and futures positions."""
    return _ok([_position_dict(p) for p in _session.options().list_positions()])


# ── Option Strategy tools ──────────────────────────────────────────────────


@mcp.tool()
def strategy_list() -> str:
    """列出所有可用的選擇權策略（依標的類型分組）/ List all available option strategies.

    回傳 pure_option / stock_legged / future_legged 三類策略的 ID 清單。
    使用 strategy_info 可取得特定策略的腿部細節。
    """
    return _ok({
        "pure_option": list(PURE_OPTION_STRATEGIES),
        "stock_legged": list(STOCK_LEGGED_STRATEGIES),
        "future_legged": list(FUTURE_LEGGED_STRATEGIES),
        "total": len(STRATEGIES),
    })


@mcp.tool()
def strategy_info(strategy_id: str) -> str:
    """查詢策略腿部結構 / Get leg structure for a strategy.

    顯示每一腿的方向（BUY/SELL）、標的類型、Put/Call、履約價位（A/B/C/D）、口數。
    執行策略前請先呼叫此工具確認腿部順序，再提供對應的 symbol 與 price。

    Args:
        strategy_id: 策略 ID，例如 'iron_condor'、'covered_call'
    """
    try:
        s = get_strategy(strategy_id)
    except KeyError as exc:
        return _ok({"error": str(exc)})

    legs = []
    for i, leg in enumerate(s.legs):
        entry: dict = {
            "index": i,
            "action": leg.action.value,
            "instrument": leg.instrument_type.value,
            "qty": leg.qty,
        }
        if isinstance(leg, OptionLeg):
            entry["right"] = leg.right.value
            entry["strike"] = leg.strike
            if leg.expiry is not None:
                entry["expiry"] = leg.expiry.value
        legs.append(entry)

    return _ok({"strategy_id": strategy_id, "leg_count": len(legs), "legs": legs})


@mcp.tool()
def strategy_execute(
    strategy_id: str,
    leg_symbols: list[str],
    leg_prices: list[float],
    base_qty: int = 1,
) -> str:
    """執行多腿選擇權策略 / Execute a multi-leg option strategy.

    依照 strategy_info 回傳的腿部順序，逐腿呼叫對應的開倉工具。
    各腿實際口數 = 策略定義的 qty × base_qty。

    Args:
        strategy_id: 策略 ID，例如 'iron_condor'
        leg_symbols: 每腿合約代號，順序與 strategy_info 一致
        leg_prices:  每腿委託限價，順序與 strategy_info 一致
        base_qty:    基礎口數乘數（預設 1）
    """
    try:
        s = get_strategy(strategy_id)
    except KeyError as exc:
        return _ok({"error": str(exc)})

    if len(leg_symbols) != len(s.legs):
        return _ok({"error": f"leg_symbols 長度 {len(leg_symbols)} ≠ 策略腿數 {len(s.legs)}"})
    if len(leg_prices) != len(s.legs):
        return _ok({"error": f"leg_prices 長度 {len(leg_prices)} ≠ 策略腿數 {len(s.legs)}"})

    results = []
    for leg, symbol, price in zip(s.legs, leg_symbols, leg_prices):
        qty = leg.qty * base_qty
        if isinstance(leg, OptionLeg):
            if leg.action == Action.BUY:
                trade = _session.options().open_long(symbol, price, qty)
            else:
                trade = _session.options().open_short(symbol, price, qty)
        elif isinstance(leg, StockLeg):
            if leg.action == Action.BUY:
                trade = _session.stock().buy(symbol, price, qty)
            else:
                trade = _session.stock().sell(symbol, price, qty)
        else:  # FutureLeg
            if leg.action == Action.BUY:
                trade = _session.futures().open_long(symbol, price, qty)
            else:
                trade = _session.futures().open_short(symbol, price, qty)
        _session.record_trade(trade)
        results.append(_trade_dict(trade))

    return _ok({"strategy_id": strategy_id, "legs_executed": len(results), "trades": results})


# ── Grid Strategy tools ───────────────────────────────────────────────────────


@mcp.tool()
def grid_create(
    market_type: str,
    symbol: str,
    upper_price: float,
    lower_price: float,
    grid_count: int,
    grid_unit_qty: int,
    direction: str = "LONG",
    grid_mode: str = "arithmetic",
    total_capital: float = 1_000_000.0,
    max_capital_per_symbol: float = 500_000.0,
    max_position_value: float = 800_000.0,
    contract_multiplier: int = 200,
) -> str:
    """建立並初始化純網格策略 / Create and initialize a Grid strategy.

    建立後策略處於 idle 狀態，需再呼叫 grid_start 才開始運行。

    Args:
        market_type:            市場類型："STOCK" 或 "FUTURES"
        symbol:                 標的代碼
        upper_price:            網格上界
        lower_price:            網格下界
        grid_count:             網格數量（至少 2）
        grid_unit_qty:          每格固定口/張
        direction:              "LONG"（預設）/ "SHORT"（僅期貨）
        grid_mode:              "arithmetic"（等差）/ "geometric"（等比）
        total_capital:          帳戶總資金上限
        max_capital_per_symbol: 單一標的最大佔用資金
        max_position_value:     最大持倉市值
        contract_multiplier:    期貨契約乘數（僅 FUTURES）
    """
    try:
        client = _session._require_client()
        mtype = GmMarketType(market_type.upper())
        direc = GmDirection(direction.upper())
        gmode = GridMode(grid_mode.lower())

        grid_cfg = GridConfig(
            symbol=symbol,
            upper_price=upper_price,
            lower_price=lower_price,
            grid_count=grid_count,
            grid_mode=gmode,
            grid_unit_qty=grid_unit_qty,
        )
        risk_cfg = {
            "total_capital": total_capital,
            "max_capital_per_symbol": max_capital_per_symbol,
            "max_position_value": max_position_value,
        }

        strategy = build_grid_strategy(
            market_type=mtype,
            client=client,
            grid_cfg=grid_cfg,
            direction=direc,
            risk_cfg=risk_cfg,
            contract_multiplier=contract_multiplier,
        )
        strategy.initialize()
        sid = _session.grid_add(strategy)
        log.info("grid_create: %s symbol=%s", sid, symbol)

        return _ok({
            "strategy_id": sid,
            "strategy_type": "grid",
            "state": strategy.state.value,
            "symbol": symbol,
            "market_type": market_type,
            "direction": direction,
            "grid_count": grid_count,
            "levels": len(grid_cfg.levels),
            "message": f"網格策略 {sid} 已建立，呼叫 grid_start('{sid}') 開始運行",
        })
    except Exception as exc:
        return _ok({"error": str(exc)})


@mcp.tool()
def grid_start(strategy_id: str) -> str:
    """啟動網格策略（idle → running）。"""
    try:
        s = _session.grid_get(strategy_id)
        s.start()
        return _ok({"strategy_id": strategy_id, "state": s.state.value})
    except Exception as exc:
        return _ok({"error": str(exc)})


@mcp.tool()
def grid_stop(strategy_id: str) -> str:
    """停止網格策略行情訂閱（不改變持倉）。"""
    try:
        s = _session.grid_get(strategy_id)
        s.stop()
        return _ok({"strategy_id": strategy_id, "state": s.state.value})
    except Exception as exc:
        return _ok({"error": str(exc)})


@mcp.tool()
def grid_status(strategy_id: str) -> str:
    """查詢網格策略即時狀態。"""
    try:
        s = _session.grid_get(strategy_id)
        status = s.get_status()
        status["strategy_id"] = strategy_id
        return _ok(status)
    except Exception as exc:
        return _ok({"error": str(exc)})


@mcp.tool()
def grid_rebalance(strategy_id: str) -> str:
    """重新對齊網格格位（標的漂移後使用）。"""
    try:
        s = _session.grid_get(strategy_id)
        s.rebalance()
        return _ok({
            "strategy_id": strategy_id,
            "state": s.state.value,
            "levels": len(s.grid_cfg.levels),
            "message": "格位已重新對齊，觸發記錄已清除",
        })
    except Exception as exc:
        return _ok({"error": str(exc)})


@mcp.tool()
def grid_destroy(strategy_id: str) -> str:
    """完整停止網格策略並從記憶體移除（不自動平倉）。"""
    try:
        s = _session.grid_get(strategy_id)
        s.shutdown()
        _session.grid_remove(strategy_id)
        return _ok({"strategy_id": strategy_id, "state": "stopped"})
    except Exception as exc:
        return _ok({"error": str(exc)})


@mcp.tool()
def grid_list() -> str:
    """列出所有存活的網格策略。"""
    strategies = _session.grid_list_all()
    result = []
    for sid, s in strategies.items():
        try:
            st = s.get_status()
            st["strategy_id"] = sid
            result.append(st)
        except Exception as exc:
            result.append({"strategy_id": sid, "error": str(exc)})
    return _ok({"count": len(result), "strategies": result})


# ── Martingale Strategy tools ─────────────────────────────────────────────────


@mcp.tool()
def martingale_create(
    market_type: str,
    symbol: str,
    mart_multiplier: float,
    mart_trigger_pct: float,
    mart_max_times: int,
    mart_initial_qty: int,
    mart_take_profit_pct: float,
    direction: str = "LONG",
    qty_mode: str = "multiply",
    total_capital: float = 1_000_000.0,
    max_capital_per_symbol: float = 500_000.0,
    max_add_layers: int = 4,
    stop_loss_pct: float = -0.15,
    daily_loss_limit: float = -0.05,
    max_position_value: float = 800_000.0,
    contract_multiplier: int = 200,
    margin_per_lot: float = 0.0,
) -> str:
    """建立並初始化純馬丁格爾策略 / Create and initialize a Martingale strategy.

    建立後策略處於 idle 狀態，需再呼叫 martingale_start 才開始運行。

    Args:
        market_type:            "STOCK" 或 "FUTURES"
        symbol:                 標的代碼
        mart_multiplier:        加碼倍數（> 1.0）
        mart_trigger_pct:       觸發加碼虧損百分比（負數，如 -0.05）
        mart_max_times:         最大加碼層數
        mart_initial_qty:       首層口/張數
        mart_take_profit_pct:   止盈百分比（正數，如 0.03）
        direction:              "LONG" / "SHORT"（僅期貨）
        qty_mode:               "multiply" / "linear"
        total_capital:          帳戶總資金上限
        max_capital_per_symbol: 單一標的最大佔用資金
        max_add_layers:         最大加碼層數（達到觸發 freeze）
        stop_loss_pct:          總停損百分比（負數）
        daily_loss_limit:       單日虧損上限百分比
        max_position_value:     最大持倉市值
        contract_multiplier:    期貨契約乘數
        margin_per_lot:         每口初始保證金（0 = 自動估算）
    """
    try:
        client = _session._require_client()
        mtype = GmMarketType(market_type.upper())
        direc = GmDirection(direction.upper())
        qmode = QtyMode(qty_mode.lower())

        mart_cfg = MartingaleConfig(
            symbol=symbol,
            multiplier=mart_multiplier,
            add_trigger_pct=mart_trigger_pct,
            max_add_times=mart_max_times,
            mart_initial_qty=mart_initial_qty,
            take_profit_pct=mart_take_profit_pct,
            qty_mode=qmode,
        )
        risk_cfg = {
            "total_capital": total_capital,
            "max_capital_per_symbol": max_capital_per_symbol,
            "max_add_layers": max_add_layers,
            "stop_loss_pct": stop_loss_pct,
            "daily_loss_limit": daily_loss_limit,
            "max_position_value": max_position_value,
        }

        strategy = build_martingale_strategy(
            market_type=mtype,
            client=client,
            mart_cfg=mart_cfg,
            direction=direc,
            risk_cfg=risk_cfg,
            contract_multiplier=contract_multiplier,
            margin_per_lot=margin_per_lot,
        )
        strategy.initialize()
        sid = _session.mart_add(strategy)
        log.info("martingale_create: %s symbol=%s", sid, symbol)

        return _ok({
            "strategy_id": sid,
            "strategy_type": "martingale",
            "state": strategy.state.value,
            "symbol": symbol,
            "market_type": market_type,
            "direction": direction,
            "mart_max_times": mart_max_times,
            "message": f"馬丁策略 {sid} 已建立，呼叫 martingale_start('{sid}') 開始運行",
        })
    except Exception as exc:
        return _ok({"error": str(exc)})


@mcp.tool()
def martingale_start(strategy_id: str) -> str:
    """啟動馬丁策略（idle → running）。"""
    try:
        s = _session.mart_get(strategy_id)
        s.start()
        return _ok({"strategy_id": strategy_id, "state": s.state.value})
    except Exception as exc:
        return _ok({"error": str(exc)})


@mcp.tool()
def martingale_stop(strategy_id: str) -> str:
    """停止馬丁策略行情訂閱（不改變持倉）。"""
    try:
        s = _session.mart_get(strategy_id)
        s.stop()
        return _ok({"strategy_id": strategy_id, "state": s.state.value})
    except Exception as exc:
        return _ok({"error": str(exc)})


@mcp.tool()
def martingale_status(strategy_id: str) -> str:
    """查詢馬丁策略即時狀態。"""
    try:
        s = _session.mart_get(strategy_id)
        status = s.get_status()
        status["strategy_id"] = strategy_id
        return _ok(status)
    except Exception as exc:
        return _ok({"error": str(exc)})


@mcp.tool()
def martingale_destroy(strategy_id: str) -> str:
    """完整停止馬丁策略並從記憶體移除（不自動平倉）。"""
    try:
        s = _session.mart_get(strategy_id)
        s.shutdown()
        _session.mart_remove(strategy_id)
        return _ok({"strategy_id": strategy_id, "state": "stopped"})
    except Exception as exc:
        return _ok({"error": str(exc)})


@mcp.tool()
def martingale_list() -> str:
    """列出所有存活的馬丁策略。"""
    strategies = _session.mart_list_all()
    result = []
    for sid, s in strategies.items():
        try:
            st = s.get_status()
            st["strategy_id"] = sid
            result.append(st)
        except Exception as exc:
            result.append({"strategy_id": sid, "error": str(exc)})
    return _ok({"count": len(result), "strategies": result})


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
