"""
risk/futures_risk.py
--------------------
FuturesRisk：保證金風控 + 維持保證金監控。
逼近追繳線時主動 freeze，不等券商強制平倉。
"""
from __future__ import annotations

import logging
import time

from src.grid_martingale_strategy.adapters._base import MarketAdapter
from src.grid_martingale_strategy.risk._base import RiskControllerBase

_logger = logging.getLogger(__name__)

# risk_indicator 達此值時觸發 freeze（80% = 接近追繳）
_MARGIN_FREEZE_THRESHOLD = 0.80
# 估算保證金不足時，以名目價值的此比例估算初始保證金
_FALLBACK_MARGIN_RATIO = 0.07
# 保證金查詢節流間隔（秒）；避免每個 tick 都對 broker 發出帳務查詢
_MARGIN_CHECK_INTERVAL = 1.0


class FuturesRisk(RiskControllerBase):
    """
    期貨保證金風控子類別。

    追加：
        check_margin_call — 監控維持保證金維持率，逼近追繳線時 freeze
        estimate_worst_case — 以維持保證金反推最深加碼資金需求
    """

    def __init__(
        self,
        *args: object,
        contract_multiplier: int = 200,
        margin_per_lot: float = 0.0,
        **kwargs: object,
    ) -> None:
        super().__init__(*args, **kwargs)  # type: ignore[arg-type]
        self._contract_multiplier = contract_multiplier
        self._margin_per_lot = margin_per_lot  # 每口初始保證金（0 = 自動估算）
        self._last_margin_check_ts = 0.0

    def check_margin_call(self, adapter: MarketAdapter) -> None:
        """
        監控維持保證金維持率（risk_indicator）。
        risk_indicator >= 80% 時主動 freeze，不等強制平倉。
        每 _MARGIN_CHECK_INTERVAL 秒才實際查詢一次 broker，避免每個 tick
        都觸發帳務 API 呼叫。

        Args:
            adapter: 需為 FuturesAdapter，其他類型直接返回
        """
        from src.grid_martingale_strategy.adapters.futures_adapter import FuturesAdapter

        if not isinstance(adapter, FuturesAdapter):
            return

        now = time.monotonic()
        if now - self._last_margin_check_ts < _MARGIN_CHECK_INTERVAL:
            return
        self._last_margin_check_ts = now

        try:
            info = adapter.get_margin_info()
            risk_indicator = float(info.get("risk_indicator", 0.0))
            if risk_indicator >= _MARGIN_FREEZE_THRESHOLD and not self._frozen:
                _logger.warning(
                    "FuturesRisk: 維持保證金維持率 %.1f%% >= %.1f%%，執行 freeze 避免強制平倉",
                    risk_indicator * 100,
                    _MARGIN_FREEZE_THRESHOLD * 100,
                )
                self.log_breach(
                    f"margin approaching call: risk_indicator={risk_indicator:.2%}"
                )
                self.freeze()
        except Exception as exc:
            _logger.error("FuturesRisk.check_margin_call 失敗：%s", exc)

    def estimate_worst_case(self, mart_config: object, price: float) -> float:
        """
        以維持保證金反推最深層所需資金。

        計算邏輯：
            若 margin_per_lot > 0：worst = total_qty × margin_per_lot
            否則：以名目價值的 7% 估算每口保證金
                  worst = total_qty × (price × contract_multiplier × 0.07)

        Args:
            mart_config: MartingaleConfig 實例
            price:       期貨指數報價（點）

        Returns:
            預估最深加碼所需保證金（元）
        """
        total_qty = mart_config.estimate_max_qty()  # type: ignore[attr-defined]
        if self._margin_per_lot > 0:
            return total_qty * self._margin_per_lot
        estimated_margin_per_lot = price * self._contract_multiplier * _FALLBACK_MARGIN_RATIO
        return total_qty * estimated_margin_per_lot
