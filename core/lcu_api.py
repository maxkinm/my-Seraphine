from __future__ import annotations

import time

from typing import Any, Iterable, Optional, Tuple

import aiohttp


class LCUApi:
    def __init__(self, connector):
        self.conn = connector
        self._last_err_ts = 0.0

    def _url(self, path: str) -> str:
        if not path.startswith("/"):
            path = "/" + path
        return f"https://127.0.0.1:{self.conn.port}{path}"

    async def get_json(
        self,
        session: aiohttp.ClientSession,
        path: str,
        *,
        timeout_s: float = 3.0,
    ) -> Tuple[int, Any]:
        return await self.request_json(session, "GET", path, timeout_s=timeout_s)

    async def request_json(
        self,
        session: aiohttp.ClientSession,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        timeout_s: float = 5.0,
    ) -> Tuple[int, Any]:
        url = self._url(path)
        try:
            kwargs = {
                "headers": self.conn.headers,
                "ssl": False,
                "timeout": aiohttp.ClientTimeout(total=timeout_s, connect=timeout_s, sock_connect=timeout_s, sock_read=timeout_s),
            }
            if json_body is not None:
                kwargs["json"] = json_body

            async with session.request(method.upper(), url, **kwargs) as resp:
                if resp.status == 204:
                    return resp.status, None
                try:
                    return resp.status, await resp.json()
                except Exception:
                    return resp.status, await resp.text()
        except Exception as e:
            try:
                now = time.time()
                if now - float(self._last_err_ts or 0.0) > 5:
                    self._last_err_ts = now
                    print(f"[lcu] request failed: {method.upper()} {path} ({url}) err_type={type(e).__name__} err={repr(e)}")
            except Exception:
                pass
            return 0, None

    async def get_bytes(
        self,
        session: aiohttp.ClientSession,
        path: str,
        *,
        timeout_s: float = 5.0,
    ) -> Tuple[int, bytes]:
        url = self._url(path)
        try:
            async with session.get(
                url,
                headers=self.conn.headers,
                ssl=False,
                timeout=aiohttp.ClientTimeout(total=timeout_s),
            ) as resp:
                return resp.status, await resp.read()
        except Exception:
            return 0, b""

    async def first_json(
        self,
        session: aiohttp.ClientSession,
        paths: Iterable[str],
        *,
        timeout_s: float = 3.0,
    ) -> Tuple[Optional[str], int, Any]:
        for p in paths:
            status, data = await self.get_json(session, p, timeout_s=timeout_s)
            if status and status < 400 and data is not None:
                return p, status, data
        return None, 0, None




