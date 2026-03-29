from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import aiohttp
from utils.app_paths import user_cache_root


def _safe_filename(s: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9._-]+", "_", s)
    return s.strip("_") or "x"


def cache_root() -> Path:
    return user_cache_root() / "icons"


async def _download(session: aiohttp.ClientSession, url: str) -> bytes:
    async with session.get(url, timeout=aiohttp.ClientTimeout(total=8.0)) as resp:
        if resp.status >= 400:
            return b""
        return await resp.read()


async def cache_http_icon(
    session: aiohttp.ClientSession,
    *,
    url: str,
    dest_name: str,
) -> str:
    if not url:
        return ""

    root = cache_root()
    root.mkdir(parents=True, exist_ok=True)
    path = root / _safe_filename(dest_name)

    if path.exists() and path.stat().st_size > 0:
        return str(path)

    try:
        data = await _download(session, url)
        if not data:
            return ""
        path.write_bytes(data)
        return str(path)
    except Exception:
        return ""


async def cache_lcu_profile_icon(
    session: aiohttp.ClientSession,
    *,
    lcu_api,
    profile_icon_id: int,
) -> str:
    if not profile_icon_id:
        return ""

    root = cache_root() / "profile"
    root.mkdir(parents=True, exist_ok=True)
    base = root / f"profile_{int(profile_icon_id)}"

    # Try common extensions.
    for ext in (".jpg", ".png"):
        out = Path(str(base) + ext)
        if out.exists() and out.stat().st_size > 0:
            return str(out)

    for ext in (".jpg", ".png"):
        status, data = await lcu_api.get_bytes(
            session,
            f"/lol-game-data/assets/v1/profile-icons/{int(profile_icon_id)}{ext}",
            timeout_s=5.0,
        )
        if status == 200 and data:
            out = Path(str(base) + ext)
            try:
                out.write_bytes(data)
                return str(out)
            except Exception:
                return ""

    return ""
