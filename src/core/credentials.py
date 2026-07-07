"""
credentials.py
--------------
從設定檔載入 API 金鑰與 CA 憑證資訊。
支援 .json 與 .txt (key=value) 兩種格式，依副檔名自動判斷。

CA 欄位（ca_path / ca_password / person_id）為選填，
模擬模式不需要；真實下單時三個欄位必須同時填寫。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

REQUIRED_FIELDS = ("api_key", "secret_key")
CA_FIELDS = ("ca_path", "ca_password", "person_id")


@dataclass(frozen=True)
class Credentials:
    api_key: str
    secret_key: str
    ca_path: Optional[str] = field(default=None)
    ca_password: Optional[str] = field(default=None)
    person_id: Optional[str] = field(default=None)

    @property
    def has_ca(self) -> bool:
        return all(
            getattr(self, f) for f in CA_FIELDS
        )


class CredentialsLoader:
    """從檔案載入並驗證 API 金鑰。"""

    def load_first_valid(self, *paths: str | Path) -> Credentials:
        """依序嘗試多個路徑，回傳第一個成功載入的憑證。"""
        last_exc: Exception = FileNotFoundError("未提供任何憑證路徑")
        for p in paths:
            try:
                return self.load(p)
            except (ValueError, KeyError, FileNotFoundError):
                last_exc = last_exc  # 繼續嘗試下一個
                continue
        raise last_exc

    def load(self, path: str | Path) -> Credentials:
        filepath = Path(path)
        suffix = filepath.suffix.lower()

        if suffix == ".json":
            raw = self._load_json(filepath)
        elif suffix == ".txt":
            raw = self._load_txt(filepath)
        else:
            raise ValueError(
                f"不支援的憑證格式：{suffix}，僅接受 .json 或 .txt"
            )

        self._validate(raw)
        ca_path = raw.get("ca_path") or None
        if ca_path:
            resolved = (filepath.parent / ca_path).resolve()
            ca_path = str(resolved)
        return Credentials(
            api_key=raw["api_key"],
            secret_key=raw["secret_key"],
            ca_path=ca_path,
            ca_password=raw.get("ca_password") or None,
            person_id=raw.get("person_id") or None,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _load_json(self, path: Path) -> dict[str, str]:
        with path.open(encoding="utf-8") as f:
            return json.load(f)

    def _load_txt(self, path: Path) -> dict[str, str]:
        result: dict[str, str] = {}
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                raise ValueError(
                    f"credentials.txt 第 {lineno} 行格式錯誤（缺少 '='）：{line!r}"
                )
            key, _, value = line.partition("=")
            result[key.strip()] = value.strip()
        return result

    def _validate(self, raw: dict[str, str]) -> None:
        for f in REQUIRED_FIELDS:
            if f not in raw:
                raise KeyError(
                    f"憑證檔案缺少必要欄位：'{f}'，"
                    f"請確認檔案包含以下欄位：{REQUIRED_FIELDS}"
                )
            if not raw[f] or raw[f].startswith("YOUR_"):
                raise ValueError(
                    f"欄位 '{f}' 尚未填入真實值，請替換 credentials 檔案中的佔位符。"
                )
