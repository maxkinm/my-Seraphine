# core/connector.py
from __future__ import annotations

import base64
import re
import threading
import time
from pathlib import Path
from typing import Optional, Tuple

import psutil


class LCUConnector:
    def __init__(self):
        self.port: Optional[int] = None
        self.auth_token: Optional[str] = None
        self.headers: Optional[dict] = None
        self.is_connected = False
        self._stop_event = threading.Event()

    def get_auth_headers(self) -> dict:
        if not self.auth_token:
            return {}
        user_pass = f"riot:{self.auth_token}"
        encoded = base64.b64encode(user_pass.encode("utf-8")).decode("utf-8")
        return {
            "Authorization": f"Basic {encoded}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _parse_lockfile(self, lockfile: Path) -> Optional[Tuple[int, str]]:
        """Parse Riot/LCU lockfile: name:pid:port:password:protocol"""
        try:
            raw = lockfile.read_text(encoding="utf-8", errors="ignore").strip()
            parts = raw.split(":")
            if len(parts) < 5:
                return None
            port = int(parts[2])
            token = str(parts[3])
            if port and token:
                return port, token
        except Exception:
            return None
        return None

    def _find_lockfile_near(self, exe_path: str) -> Optional[Tuple[int, str]]:
        try:
            p = Path(exe_path)
        except Exception:
            return None

        # Common locations: same directory as LeagueClientUx.exe or its parent.
        candidates = [p.parent / "lockfile", p.parent.parent / "lockfile"]
        for lf in candidates:
            if lf.exists() and lf.is_file():
                parsed = self._parse_lockfile(lf)
                if parsed:
                    return parsed
        return None

    def _find_process(self) -> bool:
        """Scan LeagueClientUx.exe and extract port/token from cmdline or lockfile."""
        for proc in psutil.process_iter(["name", "cmdline", "exe"]):
            try:
                if proc.info.get("name") != "LeagueClientUx.exe":
                    continue

                cmdline = " ".join(proc.info.get("cmdline") or [])
                port_match = re.search(r"--app-port=(\d+)", cmdline)
                token_match = re.search(r"--remoting-auth-token=([\w-]+)", cmdline)

                if port_match and token_match:
                    self.port = int(port_match.group(1))
                    self.auth_token = token_match.group(1)
                    self.headers = self.get_auth_headers()
                    self.is_connected = True
                    return True

                exe_path = proc.info.get("exe")
                if isinstance(exe_path, str) and exe_path:
                    parsed = self._find_lockfile_near(exe_path)
                    if parsed:
                        self.port, self.auth_token = parsed
                        self.headers = self.get_auth_headers()
                        self.is_connected = True
                        return True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            except Exception:
                continue

        return False

    def start_detecting(self, callback=None) -> None:
        """Start background detection thread."""

        def run():
            print("正在等待英雄联盟客户端启动...")
            while not self._stop_event.is_set():
                if not self.is_connected:
                    if self._find_process():
                        print(f"已连接到 LCU! 端口: {self.port}")
                        if callback:
                            callback(self.port, self.headers)
                else:
                    # If LeagueClientUx.exe is gone, reset.
                    alive = False
                    for p in psutil.process_iter(["name"]):
                        try:
                            if p.info.get("name") == "LeagueClientUx.exe":
                                alive = True
                                break
                        except Exception:
                            continue
                    if not alive:
                        print("游戏已关闭，重新进入等待模式...")
                        self.is_connected = False
                        self.port = None
                        self.auth_token = None
                        self.headers = None

                time.sleep(3)

        threading.Thread(target=run, daemon=True).start()

    def stop(self) -> None:
        self._stop_event.set()


lcu_conn = LCUConnector()
