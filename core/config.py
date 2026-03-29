from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

import yaml
from utils.app_paths import user_config_path


DEFAULT_CONFIG: Dict[str, Any] = {
    "settings": {
        "auto_accept": True,
        "auto_accept_delay": 1,
        "minimize_to_tray": False,
    },
    "stats_analysis": {
        "max_matches": 20,
        "top_champions": 3,
    },
    "client": {
        "paths": [],
        "selected": "",
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


@dataclass
class AppConfig:
    raw: Dict[str, Any] = field(default_factory=lambda: dict(DEFAULT_CONFIG))
    path: Path = field(default_factory=user_config_path)

    @property
    def auto_accept(self) -> bool:
        return bool(self.raw.get("settings", {}).get("auto_accept", True))

    @auto_accept.setter
    def auto_accept(self, value: bool) -> None:
        self.raw.setdefault("settings", {})["auto_accept"] = bool(value)

    @property
    def auto_accept_delay(self) -> int:
        v = self.raw.get("settings", {}).get("auto_accept_delay", 1)
        try:
            return max(0, int(v))
        except Exception:
            return 1

    @property
    def max_matches(self) -> int:
        v = self.raw.get("stats_analysis", {}).get("max_matches", 20)
        try:
            return max(1, min(50, int(v)))
        except Exception:
            return 20

    @property
    def top_champions(self) -> int:
        v = self.raw.get("stats_analysis", {}).get("top_champions", 3)
        try:
            return max(0, min(10, int(v)))
        except Exception:
            return 3

    @property
    def client_paths(self) -> List[str]:
        paths = self.raw.get("client", {}).get("paths", [])
        if isinstance(paths, list):
            return [str(p) for p in paths if p]
        return []

    @property
    def selected_client_path(self) -> str:
        return str(self.raw.get("client", {}).get("selected", "") or "")

    def set_selected_client_path(self, value: str) -> None:
        self.raw.setdefault("client", {})["selected"] = str(value or "")

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as f:
            yaml.safe_dump(self.raw, f, allow_unicode=True, sort_keys=False)


_CONFIG: AppConfig | None = None


def get_config() -> AppConfig:
    global _CONFIG
    if _CONFIG is None:
        _CONFIG = load_config()
    return _CONFIG


def load_config(path: str | Path | None = None) -> AppConfig:
    cfg_path = Path(path) if path else user_config_path()
    raw: Dict[str, Any] = {}
    if cfg_path.exists():
        try:
            raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        except Exception:
            raw = {}
    merged = _deep_merge(DEFAULT_CONFIG, raw if isinstance(raw, dict) else {})
    return AppConfig(raw=merged, path=cfg_path)
