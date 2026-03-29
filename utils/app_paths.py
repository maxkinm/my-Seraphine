from __future__ import annotations

import os
import sys
from pathlib import Path


APP_NAME = "Seraphine"


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def resource_root() -> Path:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base)
    return project_root()


def user_data_root() -> Path:
    local = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if local:
        root = Path(local) / APP_NAME
    else:
        root = Path.home() / f".{APP_NAME.lower()}"
    root.mkdir(parents=True, exist_ok=True)
    return root


def user_config_path() -> Path:
    return user_data_root() / "config.yaml"


def user_cache_root() -> Path:
    root = user_data_root() / "cache"
    root.mkdir(parents=True, exist_ok=True)
    return root


def resource_assets_root() -> Path:
    return resource_root() / "assets"

