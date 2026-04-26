import sys
import asyncio
import threading
import time

import aiohttp
import requests
import urllib3
from PyQt6.QtWidgets import QApplication

from core.config import get_config
from core.connector import lcu_conn
from core.listener import lcu_listener
from core.stats_fetcher import TeamAnalyzer
from core.cosmetics import fetch_current, fetch_options, apply_cosmetics
from ui.main_window import SeraphineMainWindow
from ui.bus import ui_bus

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

analyzer = TeamAnalyzer(lcu_conn)
main_win = None
_team_refresh_token = 0
_last_team_signature = ""
_last_team_refresh_ts = 0.0


def _safe_sid(v):
    try:
        sid = int(v)
        return sid if sid > 0 else 0
    except Exception:
        return 0


def _safe_puuid(v):
    if isinstance(v, str):
        s = v.strip()
        if s:
            return s
    return ""


def _member_puuid(member):
    if not isinstance(member, dict):
        return ""
    for key in ("puuid", "summonerPuuid", "playerPuuid", "subject"):
        puuid = _safe_puuid(member.get(key))
        if puuid:
            return puuid
    return ""


def _member_name_hint(member):
    if not isinstance(member, dict):
        return "召唤师"
    name = member.get("summonerName") or member.get("gameName") or member.get("riotIdGameName")
    if isinstance(name, str) and name.strip():
        n = name.strip()
        tag = member.get("tagLine") or member.get("riotIdTagline")
        if isinstance(tag, str) and tag.strip():
            return f"{n}#{tag.strip()}"
        return n
    return "召唤师"


def _seed_player_data(member):
    sid = _safe_sid(member.get("summonerId") if isinstance(member, dict) else 0)
    puuid = _member_puuid(member)
    return {
        "name": _member_name_hint(member),
        "puuid": puuid,
        "summoner_id": sid,
        "wr": "-",
        "wins": 0,
        "losses": 0,
        "total": 0,
        "rank": "加载中",
        "top_champions": [],
        "top_champion_icons": [],
        "recent_matches": [],
        "profile_icon_path": "",
        "color": "#95a5a6",
    }


def _team_signature(team_valid):
    rows = []
    for member in (team_valid or []):
        if not isinstance(member, dict):
            continue
        sid = _safe_sid(member.get("summonerId"))
        puuid = _member_puuid(member)
        champ = member.get("championId") or member.get("championPickIntent")
        try:
            champ_i = int(champ) if champ is not None else 0
        except Exception:
            champ_i = 0
        rows.append(f"{sid}:{puuid}:{champ_i}")
    rows.sort()
    return "|".join(rows)


async def _analyze_team_progressive(team_valid):
    global _team_refresh_token
    if not isinstance(team_valid, list) or not team_valid:
        return []

    _team_refresh_token += 1
    my_token = int(_team_refresh_token)

    results = [_seed_player_data(member) for member in team_valid]
    if my_token == _team_refresh_token:
        ui_bus.teammate_data_signal.emit(list(results))

    async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
        async def _run_pass(*, quick, light, concurrency):
            sem = asyncio.Semaphore(max(1, int(concurrency or 1)))

            async def _one(idx, member):
                sid = _safe_sid(member.get("summonerId"))
                puuid_hint = _member_puuid(member)
                name_hint = _member_name_hint(member)
                async with sem:
                    data = await analyzer.fetch_player_stats(
                        session,
                        sid,
                        puuid_hint=puuid_hint,
                        name_hint=name_hint,
                        light=light,
                        quick=quick,
                    )
                return idx, data

            tasks = [asyncio.create_task(_one(i, member)) for i, member in enumerate(team_valid)]
            for fut in asyncio.as_completed(tasks):
                if my_token != _team_refresh_token:
                    for t in tasks:
                        if not t.done():
                            t.cancel()
                    return False
                try:
                    idx, data = await fut
                    if 0 <= idx < len(results) and isinstance(data, dict):
                        results[idx] = data
                        if my_token == _team_refresh_token:
                            ui_bus.teammate_data_signal.emit(list(results))
                except Exception:
                    pass
            return True

        # Stage A: quick cards (name/头像/段位) first.
        ok = await _run_pass(quick=True, light=True, concurrency=5)
        if not ok:
            return []

        # Stage B: full stats fill-in (WR/常用英雄/近期对局).
        ok = await _run_pass(quick=False, light=False, concurrency=3)
        if not ok:
            return []

    return results


def _filter_team_by_valid_sid(team):
    out = []
    if not isinstance(team, list):
        return out
    for p in team:
        if not isinstance(p, dict):
            continue
        sid = _safe_sid(p.get("summonerId"))
        puuid = _member_puuid(p)
        if sid <= 0 and not puuid:
            continue
        row = dict(p)
        row["summonerId"] = sid
        if puuid:
            row["puuid"] = puuid
        out.append(row)
    return out


async def force_sync_current_session():
    """重启时的强力抓取逻辑"""
    for _ in range(10):
        try:
            url = f"https://127.0.0.1:{lcu_conn.port}/lol-champ-select/v1/session"
            resp = requests.get(url, headers=lcu_conn.headers, verify=False, timeout=2)
            if resp.status_code == 200:
                data = resp.json()
                my_team = data.get("myTeam", [])

                my_team_valid = _filter_team_by_valid_sid(my_team)

                if my_team_valid:
                    my_stats = await _analyze_team_progressive(my_team_valid)
                    ui_bus.teammate_data_signal.emit(my_stats)
                    ui_bus.enemy_data_signal.emit([])
                    break
        except Exception:
            pass
        await asyncio.sleep(1)


def accept_match():
    if not (main_win and main_win.is_auto_accept_enabled()):
        return

    cfg = get_config()
    delay = cfg.auto_accept_delay

    def _do():
        if delay:
            time.sleep(delay)
        try:
            requests.post(
                f"https://127.0.0.1:{lcu_conn.port}/lol-matchmaking/v1/ready-check/accept",
                headers=lcu_conn.headers,
                verify=False,
                timeout=2,
            )
        except Exception:
            pass

    threading.Thread(target=_do, daemon=True).start()


async def on_champ_select_event(data):
    """WebSocket 正常监听到选人事件"""
    global _last_team_signature, _last_team_refresh_ts
    my_team = data.get("myTeam", []) if isinstance(data, dict) else []

    my_team_valid = _filter_team_by_valid_sid(my_team)

    if my_team_valid:
        sig = _team_signature(my_team_valid)
        now = time.time()
        if sig and sig == _last_team_signature and (now - float(_last_team_refresh_ts or 0.0)) < 1.5:
            return
        _last_team_signature = sig
        _last_team_refresh_ts = now

        my_stats = await _analyze_team_progressive(my_team_valid)
        ui_bus.teammate_data_signal.emit(my_stats)
        ui_bus.enemy_data_signal.emit([])


async def refresh_profile_loop():
    """周期性刷新个人信息（连接成功后）。"""
    async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
        while True:
            try:
                if lcu_conn.is_connected:
                    data = await analyzer.analyze_self_with_session(session)
                    ui_bus.profile_data_signal.emit(data)

                # Keep UI in sync with actual API health.
                ui_bus.status_signal.emit(bool(lcu_conn.is_connected))
            except Exception as e:
                try:
                    print(f"[profile] refresh failed: {e}")
                except Exception:
                    pass
                ui_bus.status_signal.emit(False)
            await asyncio.sleep(8)


async def handle_cosmetics_action(payload: dict) -> None:
    """Handle cosmetics page actions on the background asyncio loop."""
    if not isinstance(payload, dict):
        return

    action = (payload.get("action") or "").strip().lower()
    if not lcu_conn.is_connected:
        ui_bus.cosmetics_result_signal.emit(
            {
                "ok": False,
                "message": "未连接到客户端（LCU），请先启动英雄联盟客户端。",
                "details": [],
                "probes": [],
            }
        )
        return

    try:
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
            if action == "refresh":
                state = await fetch_current(analyzer.api, session)

                options = {}
                probes = []
                try:
                    if payload.get("withOptions") and isinstance(state, dict):
                        sid = state.get("summonerId") or 0
                        sid_int = int(sid) if sid else 0
                        if sid_int:
                            options, probes = await fetch_options(analyzer.api, session, summoner_id=sid_int)
                except Exception:
                    options, probes = {}, []

                msg = "已刷新当前装扮状态。"
                try:
                    msg += (
                        f" 下拉: 头像{len(options.get('icons') or [])}"
                        f" 旗帜{len(options.get('banners') or [])}"
                        f" 徽章{len(options.get('crests') or [])}"
                        f" 称号{len(options.get('titles') or [])}"
                        f" 背景{len(options.get('backgrounds') or [])}"
                    )
                except Exception:
                    pass

                ui_bus.cosmetics_result_signal.emit(
                    {
                        "ok": True,
                        "message": msg,
                        "details": [],
                        "state": state,
                        "options": options,
                        "probes": probes,
                    }
                )
                return

            if action == "apply":
                profile_icon_id = int(payload.get("profileIconId") or 0)

                regalia_payload = {
                    "bannerId": int(payload.get("bannerId") or 0),
                    "crestId": int(payload.get("crestId") or 0),
                    "titleId": int(payload.get("titleId") or 0),
                }

                background_id = int(payload.get("backgroundId") or 0)
                background_payload = {"backgroundId": background_id} if background_id else None

                ok, msg, details = await apply_cosmetics(
                    analyzer.api,
                    session,
                    profile_icon_id=profile_icon_id,
                    regalia_payload=regalia_payload,
                    background_payload=background_payload,
                )
                state = await fetch_current(analyzer.api, session)

                ui_bus.cosmetics_result_signal.emit(
                    {
                        "ok": ok,
                        "message": msg,
                        "details": details,
                        "state": state,
                        "probes": [],
                    }
                )
                return

            ui_bus.cosmetics_result_signal.emit(
                {
                    "ok": False,
                    "message": f"未知操作: {action}",
                    "details": [],
                    "probes": [],
                }
            )
    except Exception as e:
        ui_bus.cosmetics_result_signal.emit(
            {
                "ok": False,
                "message": f"装扮操作异常: {e}",
                "details": [],
                "probes": [],
            }
        )



async def handle_match_detail_action(payload: dict) -> None:
    if not isinstance(payload, dict):
        return

    if not lcu_conn.is_connected:
        ui_bus.match_detail_result_signal.emit(
            {
                "ok": False,
                "gameId": int(payload.get("gameId") or 0),
                "message": "未连接到客户端（LCU）",
                "data": {},
            }
        )
        return

    try:
        game_id = int(payload.get("gameId") or 0)
    except Exception:
        game_id = 0
    puuid = str(payload.get("puuid") or "")
    try:
        summoner_id = int(payload.get("summonerId") or 0)
    except Exception:
        summoner_id = 0

    try:
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
            data = await analyzer.fetch_match_detail_with_session(
                session,
                game_id=game_id,
                puuid=puuid,
                summoner_id=summoner_id,
            )
        ui_bus.match_detail_result_signal.emit(
            {
                "ok": bool(data.get("ok")),
                "gameId": int(data.get("game_id") or game_id),
                "message": str(data.get("message") or ""),
                "data": data,
            }
        )
    except Exception as e:
        ui_bus.match_detail_result_signal.emit(
            {
                "ok": False,
                "gameId": int(game_id),
                "message": f"对局详情异常: {e}",
                "data": {},
            }
        )

async def handle_profile_refresh_action() -> None:
    if not lcu_conn.is_connected:
        return
    try:
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
            data = await analyzer.analyze_self_with_session(session)
        ui_bus.profile_data_signal.emit(data)
        ui_bus.status_signal.emit(bool(lcu_conn.is_connected))
    except Exception as e:
        try:
            print(f"[profile] manual refresh failed: {e}")
        except Exception:
            pass

async def background_loop():
    lcu_listener.register_handler(
        "/lol-matchmaking/v1/ready-check",
        lambda d: accept_match() if isinstance(d, dict) and d.get("state") == "InProgress" else None,
    )
    lcu_listener.register_handler(
        "/lol-gameflow/v1/session",
        lambda d: accept_match() if d == "ReadyCheck" else None,
    )
    lcu_listener.register_handler("/lol-champ-select/v1/session", on_champ_select_event)

    lcu_conn.start_detecting()
    asyncio.create_task(refresh_profile_loop())

    while True:
        if lcu_conn.is_connected:
            ui_bus.status_signal.emit(True)
            await force_sync_current_session()
            try:
                await lcu_listener.start(lcu_conn.port, lcu_conn.auth_token)
            except Exception:
                lcu_conn.is_connected = False
                ui_bus.status_signal.emit(False)
        await asyncio.sleep(2)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    main_win = SeraphineMainWindow()
    main_win.show()

    loop = asyncio.new_event_loop()

    def _on_cosmetics_action(p: dict) -> None:
        try:
            fut = asyncio.run_coroutine_threadsafe(handle_cosmetics_action(p), loop)

            def _done(_f):
                try:
                    _f.result()
                except Exception:
                    pass

            fut.add_done_callback(_done)
        except Exception:
            pass

    ui_bus.cosmetics_action_signal.connect(_on_cosmetics_action)

    def _on_match_detail_action(p: dict) -> None:
        try:
            fut = asyncio.run_coroutine_threadsafe(handle_match_detail_action(p), loop)

            def _done(_f):
                try:
                    _f.result()
                except Exception:
                    pass

            fut.add_done_callback(_done)
        except Exception:
            pass

    ui_bus.match_detail_action_signal.connect(_on_match_detail_action)

    def _on_profile_refresh_request() -> None:
        try:
            fut = asyncio.run_coroutine_threadsafe(handle_profile_refresh_action(), loop)

            def _done(_f):
                try:
                    _f.result()
                except Exception:
                    pass

            fut.add_done_callback(_done)
        except Exception:
            pass

    ui_bus.profile_refresh_request_signal.connect(_on_profile_refresh_request)


    threading.Thread(
        target=lambda: (asyncio.set_event_loop(loop), loop.run_until_complete(background_loop())),
        daemon=True,
    ).start()

    sys.exit(app.exec())




