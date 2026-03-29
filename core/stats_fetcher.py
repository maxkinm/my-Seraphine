import asyncio
import copy
import time
from collections import Counter
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import aiohttp
import urllib3

from core.config import get_config
from core.lcu_api import LCUApi
from utils.data_dragon import dd_helper
from utils.icon_cache import cache_http_icon, cache_lcu_profile_icon

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


TIER_ZH = {
    "IRON": "黑铁",
    "BRONZE": "青铜",
    "SILVER": "白银",
    "GOLD": "黄金",
    "PLATINUM": "铂金",
    "EMERALD": "翡翠",
    "DIAMOND": "钻石",
    "MASTER": "大师",
    "GRANDMASTER": "宗师",
    "CHALLENGER": "王者",
    "UNRANKED": "未定级",
    "NONE": "未定级",
}
DIV_ZH = {
    "I": "I",
    "II": "II",
    "III": "III",
    "IV": "IV",
}

QUEUE_ZH = {
    420: "排位单排",
    440: "排位灵活",
    450: "极地大乱斗",
    400: "匹配",
    430: "匹配",
    490: "快速",
    1700: "斗魂竞技场",
}

RANKED_QUEUE_IDS = {420, 440}


def _format_time_ms(ms: Any) -> str:
    try:
        ts = int(ms) / 1000.0
        return datetime.fromtimestamp(ts).strftime("%m-%d %H:%M")
    except Exception:
        return ""


def _extract_created_ms(game: Dict[str, Any]) -> Optional[int]:
    keys = (
        "gameCreation",
        "gameCreationDate",
        "gameStartTime",
        "gameStartTimestamp",
        "gameStartTimeMillis",
        "gameStartMillis",
        "gameEndTimestamp",
        "gameEndTime",
    )

    raw: Any = None
    for k in keys:
        if k in game and game.get(k) is not None:
            raw = game.get(k)
            break

    if raw is None:
        return None

    try:
        if isinstance(raw, str):
            s = raw.strip()
            if not s:
                return None
            # ISO time e.g. 2026-03-14T13:26:00Z
            try:
                s2 = s.replace("Z", "+00:00")
                dt = datetime.fromisoformat(s2)
                return int(dt.timestamp() * 1000)
            except Exception:
                raw = int(float(s))

        v = int(raw)
        # Heuristic: seconds vs milliseconds.
        if v < 10_000_000_000:
            return v * 1000
        return v
    except Exception:
        return None


def _extract_games_list(hist_data: Any) -> List[Dict[str, Any]]:
    def _from_container(obj: Any, depth: int = 0) -> List[Dict[str, Any]]:
        if depth > 4:
            return []
        if isinstance(obj, list):
            return [g for g in obj if isinstance(g, dict)]
        if not isinstance(obj, dict):
            return []

        for key in ("games", "gameList", "matches"):
            v = obj.get(key)
            if isinstance(v, list):
                return [g for g in v if isinstance(g, dict)]
            if isinstance(v, dict):
                nested = _from_container(v, depth + 1)
                if nested:
                    return nested
        return []

    if isinstance(hist_data, list):
        return [g for g in hist_data if isinstance(g, dict)]

    if not isinstance(hist_data, dict):
        return []

    return _from_container(hist_data)

def _as_int_id(v: Any) -> Optional[int]:
    try:
        if isinstance(v, bool) or v is None:
            return None
        if isinstance(v, int):
            return int(v)
        if isinstance(v, float):
            return int(v)
        if isinstance(v, str):
            s = v.strip()
            if not s:
                return None
            return int(float(s))
    except Exception:
        return None
    return None


def _participant_summoner_id(p: Dict[str, Any]) -> Optional[int]:
    sid = _as_int_id(p.get("summonerId"))
    if sid is not None:
        return sid

    ident = p.get("identity")
    if isinstance(ident, dict):
        sid2 = _as_int_id(ident.get("summonerId"))
        if sid2 is not None:
            return sid2

    player = p.get("player")
    if isinstance(player, dict):
        sid3 = _as_int_id(player.get("summonerId"))
        if sid3 is not None:
            return sid3

    return None


def _participant_puuid(p: Dict[str, Any]) -> str:
    puuid = p.get("puuid")
    if isinstance(puuid, str) and puuid:
        return puuid

    ident = p.get("identity")
    if isinstance(ident, dict):
        puuid2 = ident.get("puuid")
        if isinstance(puuid2, str) and puuid2:
            return puuid2

    player = p.get("player")
    if isinstance(player, dict):
        puuid3 = player.get("puuid")
        if isinstance(puuid3, str) and puuid3:
            return puuid3

    return ""


def _member_puuid(member: Dict[str, Any]) -> str:
    if not isinstance(member, dict):
        return ""
    for key in ("puuid", "summonerPuuid", "playerPuuid", "subject"):
        v = member.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _member_name_hint(member: Dict[str, Any]) -> str:
    if not isinstance(member, dict):
        return ""
    name = member.get("summonerName") or member.get("gameName") or member.get("riotIdGameName")
    if isinstance(name, str) and name.strip():
        n = name.strip()
        tag = member.get("tagLine") or member.get("riotIdTagline")
        if isinstance(tag, str) and tag.strip():
            return f"{n}#{tag.strip()}"
        return n
    return ""


def _find_participant(
    game: Dict[str, Any], *, puuid: str, summoner_id: Optional[int]
) -> Optional[Dict[str, Any]]:
    participants = game.get("participants")
    if isinstance(participants, list):
        for p in participants:
            if not isinstance(p, dict):
                continue
            if puuid and _participant_puuid(p) == puuid:
                return p
            sid = _participant_summoner_id(p)
            if summoner_id is not None and sid is not None and int(sid) == int(summoner_id):
                return p

        # Classic shape: participantIdentities -> participantId mapping
        identities = game.get("participantIdentities")
        if isinstance(identities, list) and summoner_id is not None:
            target_pid = None
            for ident in identities:
                if not isinstance(ident, dict):
                    continue
                pid = ident.get("participantId")
                player = ident.get("player")
                sid_player = _as_int_id(player.get("summonerId")) if isinstance(player, dict) else None
                if summoner_id is not None and sid_player is not None and int(sid_player) == int(summoner_id):
                    target_pid = pid
                    break
            if target_pid is not None:
                for p in participants:
                    if isinstance(p, dict) and p.get("participantId") == target_pid:
                        return p

    return None


class TeamAnalyzer:
    def __init__(self, connector):
        self.conn = connector
        self.api = LCUApi(connector)
        self._last_mh_debug_ts = 0.0
        self._last_rank_debug_ts = 0.0
        self._queue_name_cache: Dict[int, str] = {}
        self._queue_name_cache_ts = 0.0
        self._player_cache: Dict[str, Dict[str, Any]] = {}
        self._player_cache_ttl_s = 45.0

    def _debug_mh(self, msg: str) -> None:
        now = time.time()
        if now - self._last_mh_debug_ts < 30:
            return
        self._last_mh_debug_ts = now
        print(msg)

    def _debug_rank(self, msg: str) -> None:
        now = time.time()
        if now - self._last_rank_debug_ts < 30:
            return
        self._last_rank_debug_ts = now
        print(msg)

    def _player_cache_key(
        self,
        *,
        puuid: str,
        summoner_id: int,
        light: bool,
        quick: bool,
    ) -> str:
        if puuid:
            base = f"puuid:{puuid}"
        else:
            base = f"sid:{int(summoner_id or 0)}"
        return f"{base}|light:{1 if light else 0}|quick:{1 if quick else 0}"

    def _cache_get(
        self,
        *,
        puuid: str,
        summoner_id: int,
        light: bool,
        quick: bool,
    ) -> Optional[Dict[str, Any]]:
        key = self._player_cache_key(
            puuid=puuid,
            summoner_id=summoner_id,
            light=light,
            quick=quick,
        )
        entry = self._player_cache.get(key)
        if not isinstance(entry, dict):
            return None

        ts = float(entry.get("ts") or 0.0)
        if (time.time() - ts) > float(self._player_cache_ttl_s or 0.0):
            self._player_cache.pop(key, None)
            return None

        data = entry.get("data")
        if not isinstance(data, dict):
            return None
        return copy.deepcopy(data)

    def _cache_put(
        self,
        *,
        puuid: str,
        summoner_id: int,
        light: bool,
        quick: bool,
        data: Dict[str, Any],
    ) -> None:
        key = self._player_cache_key(
            puuid=puuid,
            summoner_id=summoner_id,
            light=light,
            quick=quick,
        )
        self._player_cache[key] = {
            "ts": time.time(),
            "data": copy.deepcopy(data),
        }

        # Prevent unbounded growth.
        if len(self._player_cache) > 256:
            try:
                oldest = sorted(
                    self._player_cache.items(),
                    key=lambda kv: float((kv[1] or {}).get("ts") or 0.0),
                )[:32]
                for k, _ in oldest:
                    self._player_cache.pop(k, None)
            except Exception:
                pass

    async def _get_queue_name_map(self, session: aiohttp.ClientSession) -> Dict[int, str]:
        now = time.time()
        if self._queue_name_cache and (now - float(self._queue_name_cache_ts or 0.0)) < 600:
            return self._queue_name_cache

        status, data = await self.api.get_json(session, "/lol-game-queues/v1/queues", timeout_s=3.0)
        if status != 200 or not isinstance(data, list):
            return self._queue_name_cache

        out: Dict[int, str] = {}
        for q in data:
            if not isinstance(q, dict):
                continue
            qid = q.get("id") or q.get("queueId")
            try:
                qid_i = int(qid) if qid is not None else 0
            except Exception:
                qid_i = 0
            if not qid_i:
                continue
            name = q.get("name") or q.get("description") or q.get("shortName")
            if isinstance(name, str) and name.strip():
                out[int(qid_i)] = name.strip()

        if out:
            self._queue_name_cache = out
            self._queue_name_cache_ts = now
        return self._queue_name_cache
    def _extract_name_from_lcu(self, u_data: Dict[str, Any]) -> str:
        game_name = u_data.get("gameName")
        tag = u_data.get("tagLine")
        if game_name and tag:
            return f"{game_name}#{tag}"
        return (
            u_data.get("displayName")
            or u_data.get("summonerName")
            or u_data.get("name")
            or u_data.get("gameName")
            or "召唤师"
        )

    def _extract_champion_id(self, participant: Dict[str, Any]) -> Optional[int]:
        for k in ("championId", "champion_id", "champion"):
            v = participant.get(k)
            if isinstance(v, int) and v > 0:
                return v
        champ = participant.get("champion")
        if isinstance(champ, dict):
            v2 = champ.get("id") or champ.get("championId")
            if isinstance(v2, int) and v2 > 0:
                return v2
        return None

    async def _cache_champion_icons(
        self,
        session: aiohttp.ClientSession,
        champion_ids: List[int],
        *,
        prefix: str,
    ) -> List[str]:
        out: List[str] = []
        for cid in champion_ids:
            url = dd_helper.champion_icon_url(int(cid))
            if not url:
                out.append("")
                continue
            p = await cache_http_icon(session, url=url, dest_name=f"{prefix}_{int(cid)}.png")
            out.append(p)
        return out

    def _rank_to_zh(self, tier: Any, division: Any) -> Tuple[str, str]:
        t = str(tier or "").upper()
        d = str(division or "").upper()
        return TIER_ZH.get(t, t or "未知"), DIV_ZH.get(d, d)

    def _pick_queue(self, queues: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        # Prefer a queue that has an actual rank first, then solo > flex, then more games.
        pri = {"RANKED_SOLO_5x5": 0, "RANKED_FLEX_SR": 1, "RANKED_FLEX_TT": 2}

        best: Optional[Dict[str, Any]] = None
        best_key = (9, 99, -1)

        for q in queues:
            if not isinstance(q, dict):
                continue

            qt = str(q.get("queueType") or q.get("queue") or "")

            tier = (
                q.get("tier")
                or q.get("rankedTier")
                or q.get("rankedTierName")
                or q.get("leagueTier")
                or q.get("ratedTier")
            )
            t = str(tier or "").upper()
            has_rank = bool(t and t not in ("UNRANKED", "NONE"))

            wins = q.get("wins") or q.get("numberOfWins") or 0
            losses = q.get("losses") or q.get("numberOfLosses") or 0
            try:
                games = int(wins) + int(losses)
            except Exception:
                games = 0

            key = (0 if has_rank else 1, pri.get(qt, 50), -games)
            if key < best_key:
                best_key = key
                best = q

        return best

    def _parse_rank_summary(self, payload: Any) -> str:
        """Best-effort rank parsing across different LCU payload shapes."""
        queues: List[Dict[str, Any]] = []

        # Shape A: list of queue dicts
        if isinstance(payload, list):
            queues = [x for x in payload if isinstance(x, dict)]
        # Shape B/C: dict wrapping queues or being a single queue
        elif isinstance(payload, dict):
            q0 = payload.get("queues")
            if isinstance(q0, list):
                queues = [x for x in q0 if isinstance(x, dict)]
            elif isinstance(payload.get("queueType"), str):
                queues = [payload]
            else:
                # Some builds return a mapping (queueMap / rankedQueueMap)
                for key in ("queueMap", "rankedQueueMap", "rankedQueues", "queueStats"):
                    m = payload.get(key)
                    if isinstance(m, dict):
                        vals = list(m.values())
                        queues = [x for x in vals if isinstance(x, dict)]
                        if queues:
                            break

        q = self._pick_queue([x for x in queues if isinstance(x, dict)])
        if not q:
            return "未知"

        tier = (
            q.get("tier")
            or q.get("rankedTier")
            or q.get("rankedTierName")
            or q.get("leagueTier")
            or q.get("ratedTier")
        )
        division = (
            q.get("division")
            or q.get("rank")
            or q.get("rankedDivision")
            or q.get("ratedRank")
        )
        lp = q.get("leaguePoints") or q.get("lp") or q.get("points") or q.get("rankedLeaguePoints") or 0
        wins = q.get("wins") or q.get("numberOfWins") or 0
        losses = q.get("losses") or q.get("numberOfLosses") or 0

        tier_zh, div = self._rank_to_zh(tier, division)
        try:
            lp_i = int(lp)
        except Exception:
            lp_i = 0
        try:
            w_i = int(wins)
        except Exception:
            w_i = 0
        try:
            l_i = int(losses)
        except Exception:
            l_i = 0

        if tier_zh in ("未知", ""):
            return "未知"

        # Some payloads report UNRANKED/NONE; show a friendly label.
        if tier_zh == "未定级":
            return "未定级"

        if div:
            return f"{tier_zh} {div} {lp_i}LP ({w_i}胜-{l_i}负)"
        return f"{tier_zh} {lp_i}LP ({w_i}胜-{l_i}负)"
    async def _fetch_rank_summary(
        self,
        session: aiohttp.ClientSession,
        *,
        summoner_id: Optional[int],
        puuid: str,
        allow_current_fallback: bool = False,
    ) -> str:
        # NOTE: /lol-ranked/v1/current-ranked-stats is for the *current* summoner.
        # Never use it for teammates/opponents; only allow it when explicitly asked.
        paths: List[str] = []

        if summoner_id is not None:
            paths += [
                f"/lol-ranked/v1/ranked-stats/by-summoner/{int(summoner_id)}",
                f"/lol-ranked/v1/ranked-stats/{int(summoner_id)}",
            ]

        if puuid:
            paths += [
                f"/lol-ranked/v1/ranked-stats/by-puuid/{puuid}",
            ]

        paths += [
            "/lol-ranked/v1/ranked-stats",
        ]

        if allow_current_fallback:
            paths += [
                "/lol-ranked/v1/current-ranked-stats",
            ]

        attempts: List[Tuple[str, int, str]] = []
        for path in paths:
            status, data = await self.api.get_json(session, path, timeout_s=3.5)
            dtype = type(data).__name__
            attempts.append((path, int(status or 0), dtype))

            if status != 200 or data is None:
                continue

            res = self._parse_rank_summary(data)
            if res != "未知":
                return res

        try:
            self._debug_rank(
                "[ranked] unresolved: "
                + "; ".join([f"{p}={st}({dt})" for p, st, dt in attempts[:4]])
            )
        except Exception:
            pass

        return "未知"

    async def _extract_recent_matches(
        self,
        session: aiohttp.ClientSession,
        *,
        puuid: str,
        summoner_id: Optional[int],
        max_matches: int,
        since_ms: Optional[int] = None,
        queue_ids: Optional[set[int]] = None,
        cache_icons: bool = True,
    ) -> List[Dict[str, Any]]:
        if not puuid:
            return []

        def _is_ranked_hint(game: Dict[str, Any]) -> bool:
            try:
                qn = str(game.get("queueName") or "")
                qt = str(game.get("queueType") or game.get("queue") or "")
                gm = str(game.get("gameMode") or game.get("gameType") or "")
                if "排位" in qn:
                    return True
                blob = (qn + " " + qt + " " + gm).upper()
                return "RANKED" in blob
            except Exception:
                return False

        def _is_custom_hint(game: Dict[str, Any]) -> bool:
            try:
                gt = str(game.get("gameType") or "")
                qn = str(game.get("queueName") or "")
                blob = (gt + " " + qn).upper()
                return ("CUSTOM" in blob) or ("自定义" in qn)
            except Exception:
                return False

        step = 50
        beg = 0
        stop_by_time = False

        path_templates = [
            "/lol-match-history/v1/products/lol/{puuid}/matches?begIndex={beg}&endIndex={end}",
            "/lol-match-history/v1/products/lol/{puuid}/matches?beginIndex={beg}&endIndex={end}",
            "/lol-match-history/v1/products/lol/current-summoner/matches?begIndex={beg}&endIndex={end}",
            "/lol-match-history/v1/products/lol/current-summoner/matches?beginIndex={beg}&endIndex={end}",
        ]

        chosen_tpl: Optional[str] = None
        items: List[Dict[str, Any]] = []
        champ_ids: List[int] = []
        seen_game_ids: set[int] = set()
        queue_name_map: Optional[Dict[int, str]] = None
        last_created_ms_seen: Optional[int] = None
        while beg < max_matches and not stop_by_time:
            end_idx = beg + step

            used_path = ""
            h_status = 0
            hist_data: Any = None

            if chosen_tpl is None:
                attempts: List[Tuple[str, int]] = []
                for tpl in path_templates:
                    used_path = tpl.format(puuid=puuid, beg=beg, end=end_idx)
                    st, data = await self.api.get_json(session, used_path, timeout_s=25.0)
                    if st == 0:
                        st, data = await self.api.get_json(session, used_path, timeout_s=25.0)

                    attempts.append((used_path, int(st or 0)))
                    if st == 200 and data is not None:
                        games_probe = _extract_games_list(data)
                        # On first page, keep probing endpoints until we find a non-empty list.
                        # Some builds return 200 + empty payload on one path but valid data on another.
                        if beg == 0 and not games_probe:
                            continue
                        h_status, hist_data = st, data
                        chosen_tpl = tpl
                        break

                if hist_data is None:
                    h_status = next((st for _p, st in attempts if st), 0)
                    if beg == 0:
                        self._debug_mh(
                            "[match-history] recent failed: "
                            + "; ".join([f"{p}={st}" for p, st in attempts[:3]])
                        )
            else:
                used_path = chosen_tpl.format(puuid=puuid, beg=beg, end=end_idx)
                h_status, hist_data = await self.api.get_json(session, used_path, timeout_s=25.0)

            if h_status != 200:
                if beg == 0:
                    self._debug_mh(f"[match-history] recent failed: {used_path} status={h_status}")
                break

            games = _extract_games_list(hist_data)
            if beg == 0:
                try:
                    created_vals = [c for c in (_extract_created_ms(g) for g in games) if isinstance(c, int) and c > 0]
                    if created_vals:
                        self._debug_mh(
                            f"[match-history] page0: games={len(games)} latest={_format_time_ms(max(created_vals))} oldest={_format_time_ms(min(created_vals))}"
                        )
                    else:
                        g_container = hist_data.get("games") if isinstance(hist_data, dict) else None
                        g_type = type(g_container).__name__
                        g_keys = list(g_container.keys()) if isinstance(g_container, dict) else []
                        self._debug_mh(
                            f"[match-history] page0 empty-shape: games_type={g_type} games_keys={g_keys}"
                        )
                except Exception:
                    pass

            if not games:
                if beg == 0:
                    keys = list(hist_data.keys()) if isinstance(hist_data, dict) else type(hist_data)
                    self._debug_mh(f"[match-history] recent empty: {used_path} keys={keys}")
                break

            for game in games:
                if not isinstance(game, dict):
                    continue

                qid = game.get("queueId")
                try:
                    qid_int = int(qid) if qid is not None else None
                except Exception:
                    qid_int = None

                if queue_ids is not None:
                    if isinstance(qid_int, int) and qid_int in queue_ids:
                        pass
                    elif (420 in queue_ids or 440 in queue_ids) and _is_ranked_hint(game):
                        pass
                    else:
                        continue

                created_ms = _extract_created_ms(game)
                if since_ms is not None and isinstance(created_ms, int) and created_ms < since_ms:
                    stop_by_time = True
                    break

                when = _format_time_ms(created_ms) if isinstance(created_ms, int) else ""

                try:
                    game_id = int(game.get("gameId") or game.get("id") or 0)
                except Exception:
                    game_id = 0
                if not game_id or game_id in seen_game_ids:
                    continue

                part = _find_participant(game, puuid=puuid, summoner_id=summoner_id)
                if not part:
                    continue

                stats = part.get("stats", {}) if isinstance(part.get("stats"), dict) else {}
                win_flag = bool(stats.get("win"))
                kills = int(stats.get("kills") or 0)
                deaths = int(stats.get("deaths") or 0)
                assists = int(stats.get("assists") or 0)

                cid = self._extract_champion_id(part) or 0
                if cid:
                    champ_ids.append(int(cid))

                queue_name = ""
                if isinstance(qid_int, int) and qid_int:
                    queue_name = QUEUE_ZH.get(qid_int, "")

                if not queue_name:
                    qn = game.get("queueName")
                    if isinstance(qn, str) and qn.strip():
                        queue_name = qn.strip()

                if (not queue_name) and isinstance(qid_int, int) and qid_int:
                    if queue_name_map is None and qid_int not in QUEUE_ZH:
                        try:
                            queue_name_map = await self._get_queue_name_map(session)
                        except Exception:
                            queue_name_map = {}
                    if queue_name_map:
                        queue_name = queue_name_map.get(int(qid_int), "")

                if not queue_name and _is_custom_hint(game):
                    queue_name = "自定义"

                if not queue_name:
                    queue_name = str(game.get("gameMode") or game.get("gameType") or "").strip()
                if not queue_name:
                    queue_name = "未知模式"

                items.append(
                    {
                        "win": win_flag,
                        "result": "胜" if win_flag else "负",
                        "queue": queue_name,
                        "time": when,
                        "created_ms": int(created_ms) if isinstance(created_ms, int) else 0,
                        "champion_id": int(cid),
                        "champion_name": dd_helper.resolve_name(int(cid)) if cid else "未知英雄",
                        "kda": f"{kills}/{deaths}/{assists}",
                        "game_id": int(game_id),
                        "queue_id": int(qid_int) if isinstance(qid_int, int) else 0,
                    }
                )
                seen_game_ids.add(int(game_id))

                if len(items) >= max_matches:
                    break

            if len(items) >= max_matches:
                break

            beg += step

        if not items:
            return []

        try:
            items.sort(key=lambda x: int(x.get("created_ms") or 0), reverse=True)
        except Exception:
            pass

        if not cache_icons:
            return items

        uniq: List[int] = []
        seen = set()
        for cid in champ_ids:
            if cid and cid not in seen:
                seen.add(cid)
                uniq.append(cid)

        icon_paths = await self._cache_champion_icons(session, uniq, prefix="recent")
        icon_map = {cid: icon_paths[i] for i, cid in enumerate(uniq)}

        for it in items:
            cid = int(it.get("champion_id") or 0)
            it["champion_icon_path"] = icon_map.get(cid, "")

        return items

    async def fetch_player_stats(
        self,
        session: aiohttp.ClientSession,
        summoner_id: int,
        *,
        puuid_hint: str = "",
        name_hint: str = "",
        light: bool = False,
        quick: bool = False,
    ) -> Dict[str, Any]:
        sid_int = _as_int_id(summoner_id) or 0
        puuid_hint_norm = str(puuid_hint or "")

        # Repeated champ-select events can request the same players rapidly.
        cached = self._cache_get(
            puuid=puuid_hint_norm,
            summoner_id=int(sid_int or 0),
            light=light,
            quick=quick,
        )
        if isinstance(cached, dict):
            return cached

        status, u_data = (0, None)
        if sid_int > 0:
            status, u_data = await self.api.get_json(
                session,
                f"/lol-summoner/v1/summoners/{int(sid_int)}",
                timeout_s=3.0,
            )

        name = str(name_hint or "召唤师")
        puuid = puuid_hint_norm
        profile_icon_id = 0
        if status == 200 and isinstance(u_data, dict):
            name = self._extract_name_from_lcu(u_data)
            puuid = str(u_data.get("puuid") or "")
            try:
                profile_icon_id = int(u_data.get("profileIconId") or 0)
            except Exception:
                profile_icon_id = 0

        # Try cache again with authoritative puuid.
        cached2 = self._cache_get(
            puuid=puuid,
            summoner_id=int(sid_int or 0),
            light=light,
            quick=quick,
        )
        if isinstance(cached2, dict):
            return cached2

        if not puuid:
            out = {
                "name": name,
                "puuid": "",
                "summoner_id": int(sid_int or 0),
                "tag": "查询受限",
                "wr": "0%",
                "wins": 0,
                "losses": 0,
                "total": 0,
                "rank": "未知",
                "top_champions": [],
                "top_champion_icons": [],
                "recent_matches": [],
                "profile_icon_path": "",
                "color": "#95a5a6",
            }
            self._cache_put(
                puuid="",
                summoner_id=int(sid_int or 0),
                light=light,
                quick=quick,
                data=out,
            )
            return out

        if quick:
            rank_task = self._fetch_rank_summary(
                session,
                summoner_id=(sid_int if sid_int > 0 else None),
                puuid=puuid,
                allow_current_fallback=False,
            )
            profile_icon_task = cache_lcu_profile_icon(
                session,
                lcu_api=self.api,
                profile_icon_id=profile_icon_id,
            )
            rank, profile_icon_path = await asyncio.gather(rank_task, profile_icon_task)
            out = {
                "name": name,
                "puuid": puuid,
                "summoner_id": int(sid_int or 0),
                "wr": "-",
                "wins": 0,
                "losses": 0,
                "total": 0,
                "tag": "快速加载",
                "rank": rank,
                "profile_icon_path": profile_icon_path,
                "top_champions": [],
                "top_champion_icons": [],
                "recent_matches": [],
                "color": "#95a5a6",
            }
            self._cache_put(
                puuid=puuid,
                summoner_id=int(sid_int or 0),
                light=light,
                quick=True,
                data=out,
            )
            return out

        cfg = get_config()
        cutoff_ms = int(time.time() * 1000) - (60 * 24 * 60 * 60 * 1000)

        max_matches = 40 if light else 200
        ranked_matches = await self._extract_recent_matches(
            session,
            puuid=puuid,
            summoner_id=sid_int if sid_int > 0 else None,
            max_matches=max_matches,
            since_ms=cutoff_ms,
            queue_ids=RANKED_QUEUE_IDS,
            cache_icons=False,
        )
        # Some LCU builds omit/shift queue markers for third-party players.
        # Fallback to recent matches without queue filter to avoid all-zero cards.
        if not ranked_matches:
            ranked_matches = await self._extract_recent_matches(
                session,
                puuid=puuid,
                summoner_id=sid_int if sid_int > 0 else None,
                max_matches=min(max_matches, 40),
                since_ms=cutoff_ms,
                queue_ids=None,
                cache_icons=False,
            )

        wins = sum(1 for m in ranked_matches if m.get("win"))
        total = len(ranked_matches)
        wr_val = (wins / total * 100) if total > 0 else 0.0

        tag, color = "排位数据不足", "#bdc3c7"
        if total >= 3:
            if wr_val >= 60:
                tag, color = "近期战神", "#e74c3c"
            elif wr_val >= 50:
                tag, color = "手感尚可", "#2ecc71"
            else:
                tag, color = "状态波动", "#f1c40f"

        top_n = int(cfg.top_champions or 0)
        if light:
            top_n = min(top_n, 3)

        picks = [int(m.get("champion_id") or 0) for m in ranked_matches]
        picks = [x for x in picks if x > 0]
        top_ids = [cid for cid, _cnt in Counter(picks).most_common(top_n)] if top_n > 0 else []
        recent_matches = ranked_matches[:10]

        rank_task = self._fetch_rank_summary(
            session,
            summoner_id=(sid_int if sid_int > 0 else None),
            puuid=puuid,
            allow_current_fallback=False,
        )
        profile_icon_task = cache_lcu_profile_icon(
            session,
            lcu_api=self.api,
            profile_icon_id=profile_icon_id,
        )

        rank, profile_icon_path = await asyncio.gather(rank_task, profile_icon_task)

        top_names = [dd_helper.resolve_name(cid) for cid in top_ids]
        if light:
            top_icon_paths: List[str] = []
        else:
            top_icon_paths = await self._cache_champion_icons(session, top_ids, prefix="top")

        try:
            uniq_recent_ids: List[int] = []
            seen_recent = set()
            for m in recent_matches:
                try:
                    cid = int(m.get("champion_id") or 0)
                except Exception:
                    cid = 0
                if cid > 0 and cid not in seen_recent:
                    seen_recent.add(cid)
                    uniq_recent_ids.append(cid)
            if uniq_recent_ids:
                recent_icon_paths = await self._cache_champion_icons(session, uniq_recent_ids, prefix="recent")
                recent_icon_map = {cid: recent_icon_paths[i] for i, cid in enumerate(uniq_recent_ids)}
                for m in recent_matches:
                    try:
                        cid = int(m.get("champion_id") or 0)
                    except Exception:
                        cid = 0
                    m["champion_icon_path"] = recent_icon_map.get(cid, "")
        except Exception:
            pass

        out = {
            "name": name,
            "puuid": puuid,
            "summoner_id": int(sid_int or 0),
            "wr": f"{wr_val:.1f}%",
            "wins": wins,
            "losses": total - wins,
            "total": total,
            "tag": tag,
            "rank": rank,
            "profile_icon_path": profile_icon_path,
            "top_champions": top_names,
            "top_champion_icons": top_icon_paths,
            "recent_matches": recent_matches,
            "color": color,
        }
        self._cache_put(
            puuid=puuid,
            summoner_id=int(sid_int or 0),
            light=light,
            quick=False,
            data=out,
        )
        return out
    async def analyze_team(
        self,
        team_data: List[Dict[str, Any]],
        *,
        light: bool = False,
    ) -> List[Dict[str, Any]]:
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
            tasks = []
            for p in team_data:
                if not isinstance(p, dict):
                    continue
                sid = _as_int_id(p.get("summonerId"))
                puuid_hint = _member_puuid(p)
                if (sid is None or sid <= 0) and not puuid_hint:
                    continue
                tasks.append(
                    self.fetch_player_stats(
                        session,
                        int(sid or 0),
                        puuid_hint=puuid_hint,
                        name_hint=_member_name_hint(p),
                        light=light,
                    )
                )
            return await asyncio.gather(*tasks)
    async def analyze_self(self) -> Dict[str, Any]:
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
            return await self.analyze_self_with_session(session)

    async def analyze_self_with_session(self, session: aiohttp.ClientSession) -> Dict[str, Any]:
        status, me = await self.api.get_json(session, "/lol-summoner/v1/current-summoner", timeout_s=3.0)
        if status != 200 or not isinstance(me, dict):
            if status in (0, 401, 403):
                try:
                    self.conn.is_connected = False
                    self.conn.port = None
                    self.conn.auth_token = None
                    self.conn.headers = None
                except Exception:
                    pass
            return {
                "name": "未连接",
                "rank": "未知",
                "wr": "0%",
                "wins": 0,
                "losses": 0,
                "total": 0,
                "profile_icon_path": "",
                "top_champions": [],
                "top_champion_icons": [],
                "recent_matches": [],
            }

        name = self._extract_name_from_lcu(me)
        puuid = str(me.get("puuid") or "")
        sid = me.get("summonerId") or me.get("id")
        profile_icon_id = int(me.get("profileIconId") or 0)
        try:
            sid_int = int(sid) if sid is not None else None
        except Exception:
            sid_int = None

        cfg = get_config()
        cutoff_ms = int(time.time() * 1000) - (60 * 24 * 60 * 60 * 1000)

        ranked_matches_task = self._extract_recent_matches(
            session,
            puuid=puuid,
            summoner_id=sid_int,
            max_matches=120,
            since_ms=cutoff_ms,
            queue_ids=RANKED_QUEUE_IDS,
            cache_icons=False,
        )

        all_matches_task = self._extract_recent_matches(
            session,
            puuid=puuid,
            summoner_id=sid_int,
            max_matches=60,
            since_ms=None,
            queue_ids=None,
            cache_icons=False,
        )

        rank_task = self._fetch_rank_summary(session, summoner_id=sid_int, puuid=puuid, allow_current_fallback=True)
        profile_icon_task = cache_lcu_profile_icon(session, lcu_api=self.api, profile_icon_id=profile_icon_id)

        ranked_matches, all_matches, rank, profile_icon_path = await asyncio.gather(
            ranked_matches_task,
            all_matches_task,
            rank_task,
            profile_icon_task,
        )

        ranked_matches = ranked_matches or []
        all_matches = all_matches or []
        recent_matches = (all_matches[:10] if all_matches else ranked_matches[:10])
        wins = sum(1 for m in ranked_matches if m.get("win"))
        total = len(ranked_matches)
        wr_val = (wins / total * 100) if total > 0 else 0.0

        # Top champions from ranked_matches list
        picks = [int(m.get("champion_id") or 0) for m in ranked_matches]
        picks = [x for x in picks if x > 0]
        top_n = int(cfg.top_champions or 0)
        top_ids = [cid for cid, _cnt in Counter(picks).most_common(top_n)] if top_n > 0 else []

        # Cache icons only for visible recent matches.
        try:
            uniq: List[int] = []
            seen = set()
            for m in recent_matches:
                cid = int(m.get("champion_id") or 0)
                if cid and cid not in seen:
                    seen.add(cid)
                    uniq.append(cid)
            if uniq:
                icon_paths = await self._cache_champion_icons(session, uniq, prefix="recent")
                icon_map = {cid: icon_paths[i] for i, cid in enumerate(uniq)}
                for m in recent_matches:
                    cid = int(m.get("champion_id") or 0)
                    m["champion_icon_path"] = icon_map.get(cid, "")
        except Exception:
            pass

        top_names = [dd_helper.resolve_name(cid) for cid in top_ids]
        top_icon_paths = await self._cache_champion_icons(session, top_ids, prefix="top")

        return {
            "name": name,
            "puuid": puuid,
            "summoner_id": int(sid_int) if sid_int is not None else 0,
            "rank": rank,
            "wr": f"{wr_val:.1f}%",
            "wins": wins,
            "losses": total - wins,
            "total": total,
            "profile_icon_path": profile_icon_path,
            "top_champions": top_names,
            "top_champion_icons": top_icon_paths,
            "recent_matches": recent_matches,
        }
    async def fetch_match_detail_with_session(
        self,
        session: aiohttp.ClientSession,
        *,
        game_id: int,
        puuid: str,
        summoner_id: int,
    ) -> Dict[str, Any]:
        """Fetch a single match detail (10 players) for rendering a scoreboard UI (best-effort)."""
        try:
            gid = int(game_id)
        except Exception:
            gid = 0
        if not gid:
            return {"game_id": 0, "ok": False, "message": "无效 gameId"}

        paths = [
            f"/lol-match-history/v1/games/{gid}",
            f"/lol-match-history/v1/game/{gid}",
            f"/lol-match-history/v2/games/{gid}",
            f"/lol-match-history/v2/game/{gid}",
            f"/lol-match-history/v1/games/{gid}/details",
        ]
        _used, status, data = await self.api.first_json(session, paths, timeout_s=6.0)
        if status != 200 or not isinstance(data, dict):
            return {"game_id": gid, "ok": False, "message": f"对局详情获取失败 status={status}"}

        # Some shapes wrap the game under "game".
        game = data.get("game") if isinstance(data.get("game"), dict) else data

        qid = game.get("queueId")
        try:
            qid_int = int(qid) if qid is not None else 0
        except Exception:
            qid_int = 0

        queue_name = ""
        if qid_int:
            try:
                queue_name = QUEUE_ZH.get(int(qid_int), "")
            except Exception:
                queue_name = ""

        if not queue_name:
            qn = game.get("queueName")
            if isinstance(qn, str) and qn.strip():
                queue_name = qn.strip()

        if (not queue_name) and qid_int:
            try:
                qmap = await self._get_queue_name_map(session)
                queue_name = str(qmap.get(int(qid_int), "") or "").strip()
            except Exception:
                pass

        if not queue_name:
            try:
                gt = str(game.get("gameType") or "")
                if "CUSTOM" in gt.upper():
                    queue_name = "自定义"
            except Exception:
                pass

        if not queue_name:
            queue_name = "未知模式"

        created_ms = _extract_created_ms(game)
        dur = game.get("gameDuration") or game.get("gameDurationSeconds")
        try:
            dur_s = int(dur) if dur is not None else 0
        except Exception:
            dur_s = 0

        participants_raw = game.get("participants")
        if not isinstance(participants_raw, list) or not participants_raw:
            return {
                "game_id": gid,
                "ok": False,
                "message": "对局详情缺少 participants",
                "queue_id": qid_int,
                "queue": queue_name,
                "time": _format_time_ms(created_ms) if isinstance(created_ms, int) else "",
                "duration_s": dur_s,
                "participants": [],
            }

        pid_name_map: Dict[int, str] = {}
        identities = game.get("participantIdentities")
        if isinstance(identities, list):
            for ident in identities:
                if not isinstance(ident, dict):
                    continue
                pid = ident.get("participantId")
                try:
                    pid_i = int(pid) if pid is not None else None
                except Exception:
                    pid_i = None
                if pid_i is None:
                    continue
                player = ident.get("player") if isinstance(ident.get("player"), dict) else {}
                gn = (
                    player.get("gameName")
                    or player.get("riotIdGameName")
                    or player.get("summonerName")
                    or player.get("name")
                )
                tg = player.get("tagLine") or player.get("riotIdTagline")
                if isinstance(gn, str) and gn:
                    if isinstance(tg, str) and tg:
                        pid_name_map[int(pid_i)] = f"{gn}#{tg}"
                    else:
                        pid_name_map[int(pid_i)] = gn

        def _p_name(p: Dict[str, Any]) -> str:
            for a, b in (("riotIdGameName", "riotIdTagline"), ("gameName", "tagLine")):
                gn = p.get(a)
                tg = p.get(b)
                if isinstance(gn, str) and gn:
                    if isinstance(tg, str) and tg:
                        return f"{gn}#{tg}"
                    return gn

            for k in ("summonerName", "name", "displayName"):
                v = p.get(k)
                if isinstance(v, str) and v:
                    return v

            pid = p.get("participantId")
            try:
                pid_i = int(pid) if pid is not None else None
            except Exception:
                pid_i = None
            if isinstance(pid_i, int) and pid_i in pid_name_map:
                return pid_name_map.get(pid_i) or "召唤师"

            ident = p.get("identity")
            if isinstance(ident, dict):
                player = ident.get("player")
                if isinstance(player, dict):
                    v2 = player.get("summonerName") or player.get("gameName") or player.get("riotIdGameName")
                    if isinstance(v2, str) and v2:
                        tag = player.get("tagLine") or player.get("riotIdTagline")
                        if tag:
                            return f"{v2}#{tag}"
                        return v2

            player = p.get("player")
            if isinstance(player, dict):
                v3 = player.get("summonerName") or player.get("gameName") or player.get("riotIdGameName")
                if isinstance(v3, str) and v3:
                    tag = player.get("tagLine") or player.get("riotIdTagline")
                    if tag:
                        return f"{v3}#{tag}"
                    return v3

            return "召唤师"

        def _p_team_id(p: Dict[str, Any], stats: Dict[str, Any]) -> int:
            for k in ("teamId", "team_id"):
                v = p.get(k)
                if isinstance(v, int) and v:
                    return v
            v2 = stats.get("teamId")
            if isinstance(v2, int) and v2:
                return v2
            return 0

        out_parts: List[Dict[str, Any]] = []
        champ_ids: List[int] = []
        item_ids: List[int] = []
        spell_ids: List[int] = []

        for p in participants_raw:
            if not isinstance(p, dict):
                continue
            stats = p.get("stats") if isinstance(p.get("stats"), dict) else {}
            tid = _p_team_id(p, stats)

            cid = self._extract_champion_id(p) or 0
            try:
                cid_i = int(cid) if cid else 0
            except Exception:
                cid_i = 0

            win_flag = bool(stats.get("win"))
            kills = int(stats.get("kills") or 0)
            deaths = int(stats.get("deaths") or 0)
            assists = int(stats.get("assists") or 0)
            cs = int(stats.get("totalMinionsKilled") or 0) + int(stats.get("neutralMinionsKilled") or 0)
            vision = int(stats.get("visionScore") or 0)
            gold = int(stats.get("goldEarned") or 0)
            dmg = int(stats.get("totalDamageDealtToChampions") or 0)
            lvl = int(stats.get("champLevel") or 0)

            # spells
            sp1 = p.get("summoner1Id")
            sp2 = p.get("summoner2Id")
            try:
                sp1_i = int(sp1) if sp1 is not None else int(stats.get("summoner1Id") or 0)
            except Exception:
                sp1_i = 0
            try:
                sp2_i = int(sp2) if sp2 is not None else int(stats.get("summoner2Id") or 0)
            except Exception:
                sp2_i = 0

            items: List[int] = []
            for k in ("item0", "item1", "item2", "item3", "item4", "item5", "item6"):
                try:
                    items.append(int(stats.get(k) or 0))
                except Exception:
                    items.append(0)

            part = {
                "team_id": tid,
                "win": win_flag,
                "summoner_name": _p_name(p),
                "champion_id": cid_i,
                "champion_name": dd_helper.resolve_name(cid_i) if cid_i else "未知英雄",
                "champ_level": lvl,
                "kills": kills,
                "deaths": deaths,
                "assists": assists,
                "kda": f"{kills}/{deaths}/{assists}",
                "cs": cs,
                "vision": vision,
                "gold": gold,
                "dmg": dmg,
                "items": items,
                "spells": [sp1_i, sp2_i],
                "champion_icon_path": "",
                "item_icon_paths": ["" for _ in range(7)],
                "spell_icon_paths": ["", ""],
            }
            out_parts.append(part)

            if cid_i:
                champ_ids.append(cid_i)
            for iid in items:
                if iid:
                    item_ids.append(int(iid))
            if sp1_i:
                spell_ids.append(sp1_i)
            if sp2_i:
                spell_ids.append(sp2_i)

        # Cache icons (best-effort). Use parallel downloads to keep UI snappy.
        async def _cache_map(ids: List[int], *, url_fn, prefix: str) -> Dict[int, str]:
            uniq: List[int] = []
            seen = set()
            for x in ids:
                if not x:
                    continue
                if x in seen:
                    continue
                seen.add(x)
                uniq.append(int(x))

            if not uniq:
                return {}

            tasks = []
            for x in uniq:
                url = url_fn(int(x))
                if not url:
                    tasks.append(asyncio.sleep(0, result=""))
                else:
                    tasks.append(cache_http_icon(session, url=url, dest_name=f"{prefix}_{int(x)}.png"))

            paths = await asyncio.gather(*tasks, return_exceptions=True)
            out = {}
            for i, x in enumerate(uniq):
                v = paths[i]
                if isinstance(v, str) and v:
                    out[int(x)] = v
            return out

        champ_map = await _cache_map(champ_ids, url_fn=dd_helper.champion_icon_url, prefix=f"md_champ_{gid}")
        item_map = await _cache_map(item_ids, url_fn=dd_helper.item_icon_url, prefix=f"md_item_{gid}")
        spell_map = await _cache_map(spell_ids, url_fn=dd_helper.spell_icon_url, prefix=f"md_spell_{gid}")

        for pp in out_parts:
            cid = int(pp.get("champion_id") or 0)
            if cid and cid in champ_map:
                pp["champion_icon_path"] = champ_map.get(cid, "")

            it_list = pp.get("items") if isinstance(pp.get("items"), list) else []
            it_paths: List[str] = []
            for iid in it_list[:7]:
                try:
                    ii = int(iid)
                except Exception:
                    ii = 0
                it_paths.append(item_map.get(ii, "") if ii else "")
            while len(it_paths) < 7:
                it_paths.append("")
            pp["item_icon_paths"] = it_paths

            sp_list = pp.get("spells") if isinstance(pp.get("spells"), list) else []
            sp_paths: List[str] = []
            for sid in sp_list[:2]:
                try:
                    ss = int(sid)
                except Exception:
                    ss = 0
                sp_paths.append(spell_map.get(ss, "") if ss else "")
            while len(sp_paths) < 2:
                sp_paths.append("")
            pp["spell_icon_paths"] = sp_paths

        # Determine winning team.
        win_team_id = 0
        for pp in out_parts:
            if pp.get("win"):
                try:
                    win_team_id = int(pp.get("team_id") or 0)
                except Exception:
                    win_team_id = 0
                if win_team_id:
                    break

        # Identify current player (for highlighting in UI).
        me_part = _find_participant(game, puuid=str(puuid or ""), summoner_id=int(summoner_id) if summoner_id else None)
        me_team_id = 0
        if isinstance(me_part, dict):
            stats = me_part.get("stats") if isinstance(me_part.get("stats"), dict) else {}
            me_team_id = _p_team_id(me_part, stats)

        teams: Dict[int, Dict[str, int]] = {}
        for pp in out_parts:
            try:
                tid = int(pp.get("team_id") or 0)
            except Exception:
                tid = 0
            if tid not in teams:
                teams[tid] = {"kills": 0, "deaths": 0, "assists": 0, "gold": 0, "dmg": 0}
            teams[tid]["kills"] += int(pp.get("kills") or 0)
            teams[tid]["deaths"] += int(pp.get("deaths") or 0)
            teams[tid]["assists"] += int(pp.get("assists") or 0)
            teams[tid]["gold"] += int(pp.get("gold") or 0)
            teams[tid]["dmg"] += int(pp.get("dmg") or 0)

        return {
            "game_id": gid,
            "ok": True,
            "message": "ok",
            "queue_id": qid_int,
            "queue": queue_name,
            "time": _format_time_ms(created_ms) if isinstance(created_ms, int) else "",
            "duration_s": dur_s,
            "win_team_id": int(win_team_id or 0),
            "me_team_id": int(me_team_id or 0),
            "participants": out_parts,
            "teams": teams,
        }

    async def fetch_match_detail(self, *, game_id: int, puuid: str, summoner_id: int) -> Dict[str, Any]:
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
            return await self.fetch_match_detail_with_session(
                session,
                game_id=game_id,
                puuid=puuid,
                summoner_id=summoner_id,
            )













































