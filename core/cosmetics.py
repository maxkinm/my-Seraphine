from __future__ import annotations

import time
from typing import Any, Dict, List, Tuple

import aiohttp

from core.lcu_api import LCUApi

# Remote fallback (CommunityDragon). Used when LCU doesn't expose inventories (Tencent builds often 404).
_CDRAGON_PROFILE_ICONS_URL = (
    "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default/v1/profile-icons.json"
)
_CDRAGON_REGALIA_URL = (
    "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default/v1/regalia.json"
)

_REMOTE_CACHE: Dict[str, Tuple[float, Any]] = {}


def _as_int(v: Any) -> int:
    try:
        return int(v)
    except Exception:
        return 0


def _summarize_payload(data: Any) -> str:
    try:
        if isinstance(data, list):
            if data and isinstance(data[0], dict):
                keys = list(data[0].keys())[:8]
                return f"list(len={len(data)}, first_keys={keys})"
            return f"list(len={len(data)})"
        if isinstance(data, dict):
            keys = list(data.keys())
            keys = keys[:8]
            return f"dict(keys={keys})"
        if data is None:
            return "null"
        return type(data).__name__
    except Exception:
        return "?"


def _extract_list(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]

    if not isinstance(payload, dict):
        return []

    for k in (
        "items",
        "itemList",
        "data",
        "entries",
        "summonerIcons",
        "summonerIconList",
        "icons",
        "banners",
        "crests",
        "titles",
        "backgrounds",
    ):
        v = payload.get(k)
        if isinstance(v, list):
            return [x for x in v if isinstance(x, dict)]

    inv = payload.get("inventory")
    if isinstance(inv, dict):
        v = inv.get("items")
        if isinstance(v, list):
            return [x for x in v if isinstance(x, dict)]

    return []


def _extract_id_list(payload: Any, keys: Tuple[str, ...]) -> List[int]:
    out: List[int] = []

    if isinstance(payload, list):
        for x in payload:
            v = _as_int(x)
            if v > 0:
                out.append(v)
        return out

    if not isinstance(payload, dict):
        return []

    for k in keys:
        v = payload.get(k)
        if isinstance(v, list):
            for x in v:
                iid = _as_int(x)
                if iid > 0:
                    out.append(iid)
            if out:
                return out

    inv = payload.get("inventory")
    if isinstance(inv, dict):
        for k in keys:
            v = inv.get(k)
            if isinstance(v, list):
                for x in v:
                    iid = _as_int(x)
                    if iid > 0:
                        out.append(iid)
                if out:
                    return out

    return out


def _normalize_options(
    items: List[Dict[str, Any]], *, id_keys: Tuple[str, ...], name_keys: Tuple[str, ...], prefix: str = ""
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    seen: set[int] = set()

    for it in items:
        if not isinstance(it, dict):
            continue

        iid = 0
        for k in id_keys:
            if k in it:
                iid = _as_int(it.get(k))
                if iid:
                    break

        if not iid or iid in seen:
            continue
        seen.add(iid)

        name = ""
        for k in name_keys:
            v = it.get(k)
            if isinstance(v, str) and v.strip():
                name = v.strip()
                break

        if not name:
            name = f"{prefix}{iid}" if prefix else str(iid)

        out.append({"id": iid, "name": name})

    out.sort(key=lambda x: (str(x.get("name") or ""), int(x.get("id") or 0)))
    return out


def _ids_to_options(ids: List[int], *, prefix: str) -> List[Dict[str, Any]]:
    seen: set[int] = set()
    out: List[Dict[str, Any]] = []
    for iid in ids:
        if iid <= 0 or iid in seen:
            continue
        seen.add(iid)
        out.append({"id": iid, "name": f"{prefix} {iid}"})
    out.sort(key=lambda x: int(x["id"]))
    return out


async def fetch_current(api: LCUApi, session: aiohttp.ClientSession) -> Dict[str, Any]:
    out: Dict[str, Any] = {}

    status, me = await api.get_json(session, "/lol-summoner/v1/current-summoner", timeout_s=3.0)
    if status == 200 and isinstance(me, dict):
        out["profileIconId"] = me.get("profileIconId")
        out["summonerId"] = me.get("summonerId") or me.get("id")

    status, reg = await api.get_json(session, "/lol-regalia/v2/current-summoner/regalia", timeout_s=3.0)
    if status == 200 and isinstance(reg, dict):
        out["regalia"] = reg

    return out


async def fetch_options(
    api: LCUApi, session: aiohttp.ClientSession, *, summoner_id: int
) -> Tuple[Dict[str, List[Dict[str, Any]]], List[Dict[str, Any]]]:
    """Fetch cosmetics lists for dropdowns (best-effort).

    Tencent builds often don't expose inventory endpoints (404). In that case we fall back to
    CommunityDragon catalogs (not "owned" lists).

    Returns (options, probes).
    options: {icons,banners,crests,titles,backgrounds} as [{id,name}]
    probes:  [{method,path,status,shape,note?}]
    """

    opts: Dict[str, List[Dict[str, Any]]] = {
        "icons": [],
        "banners": [],
        "crests": [],
        "titles": [],
        "backgrounds": [],
    }
    probes: List[Dict[str, Any]] = []

    async def _probe(path: str) -> Tuple[int, Any]:
        status, data = await api.get_json(session, path, timeout_s=6.0)
        probes.append(
            {
                "method": "GET",
                "path": path,
                "status": status,
                "shape": _summarize_payload(data),
            }
        )
        return status, data

    async def _remote_json(url: str, *, ttl_s: float = 24 * 3600) -> Tuple[int, Any]:
        now = time.time()
        cached = _REMOTE_CACHE.get(url)
        if cached and (now - cached[0]) < ttl_s:
            probes.append({"method": "GET", "path": url, "status": 200, "shape": _summarize_payload(cached[1]), "note": "cache"})
            return 200, cached[1]

        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10), ssl=False) as resp:
                status = int(resp.status)
                data = None
                try:
                    data = await resp.json(content_type=None)
                except Exception:
                    data = await resp.text()
                probes.append(
                    {
                        "method": "GET",
                        "path": url,
                        "status": status,
                        "shape": _summarize_payload(data),
                        "note": "remote",
                    }
                )
                if 200 <= status < 300:
                    _REMOTE_CACHE[url] = (now, data)
                return status, data
        except Exception as e:
            probes.append(
                {
                    "method": "GET",
                    "path": url,
                    "status": 0,
                    "shape": f"error({type(e).__name__})",
                    "note": "remote",
                }
            )
            return 0, None

    # 1) Profile icons
    icon_paths = [
        "/lol-game-data/assets/v1/profile-icons.json",
        f"/lol-collections/v1/inventories/{summoner_id}/summoner-icons",
        f"/lol-collections/v1/inventories/{summoner_id}/summonerIcon",
        f"/lol-collections/v2/inventories/{summoner_id}/summoner-icons",
        f"/lol-collections/v2/inventories/{summoner_id}/summonerIcon",
        "/lol-summoner/v1/summoner-icons",
        "/lol-summoner/v1/summonerIcons",
    ]
    for path in icon_paths:
        status, data = await _probe(path)
        if status != 200:
            continue

        items = _extract_list(data)
        if items:
            opts["icons"] = _normalize_options(
                items,
                id_keys=("profileIconId", "iconId", "id"),
                name_keys=("name", "title", "displayName"),
                prefix="头像 ",
            )
            break

        ids = _extract_id_list(data, ("ownedIconIds", "summonerIconIds", "ownedIds", "ids"))
        if ids:
            opts["icons"] = _ids_to_options(ids, prefix="头像")
            break

    # 2) Regalia
    regalia_paths = [
        "/lol-game-data/assets/v1/regalia.json",
        "/lol-regalia/v2/regalia",
        "/lol-regalia/v1/regalia",
        "/lol-regalia/v2/inventory",
        "/lol-regalia/v1/inventory",
        "/lol-regalia/v2/owned-regalia",
        "/lol-regalia/v1/owned-regalia",
        "/lol-regalia/v2/regalia/banners",
        "/lol-regalia/v2/regalia/crests",
        "/lol-regalia/v2/regalia/titles",
        "/lol-regalia/v1/regalia/banners",
        "/lol-regalia/v1/regalia/crests",
        "/lol-regalia/v1/regalia/titles",
    ]

    regalia_payload = None
    for path in regalia_paths:
        status, data = await _probe(path)
        if status == 200 and data is not None:
            regalia_payload = data
            # do not break: different paths may fill different categories
            # but we keep first non-empty and still allow remote fallback later.
            break

    def _fill_regalia_from_payload(payload: Any) -> None:
        if not isinstance(payload, (dict, list)):
            return

        if isinstance(payload, dict):
            for key, out_key, id_keys, name_keys, prefix in (
                ("banners", "banners", ("bannerId", "id"), ("name", "title", "displayName"), "旗帜 "),
                ("crests", "crests", ("crestId", "id"), ("name", "title", "displayName"), "徽章 "),
                ("titles", "titles", ("titleId", "id"), ("name", "title", "displayName"), "称号 "),
            ):
                v = payload.get(key)
                if isinstance(v, list) and v:
                    opts[out_key] = _normalize_options(v, id_keys=id_keys, name_keys=name_keys, prefix=prefix)

            if not opts["banners"]:
                ids = _extract_id_list(payload, ("ownedBannerIds", "bannerIds", "bannersIds"))
                if ids:
                    opts["banners"] = _ids_to_options(ids, prefix="旗帜")
            if not opts["crests"]:
                ids = _extract_id_list(payload, ("ownedCrestIds", "crestIds", "crestsIds"))
                if ids:
                    opts["crests"] = _ids_to_options(ids, prefix="徽章")
            if not opts["titles"]:
                ids = _extract_id_list(payload, ("ownedTitleIds", "titleIds", "titlesIds"))
                if ids:
                    opts["titles"] = _ids_to_options(ids, prefix="称号")

        if isinstance(payload, list):
            banners: List[Dict[str, Any]] = []
            crests: List[Dict[str, Any]] = []
            titles: List[Dict[str, Any]] = []

            for it in payload:
                if not isinstance(it, dict):
                    continue

                parts: List[str] = []
                for k in (
                    "regaliaType",
                    "type",
                    "category",
                    "slot",
                    "subType",
                    "subtype",
                    "regaliaCategory",
                    "regaliaSlot",
                ):
                    v = it.get(k)
                    if isinstance(v, str) and v.strip():
                        parts.append(v.strip().lower())

                reg = it.get("regalia")
                if isinstance(reg, dict):
                    for k in ("regaliaType", "type", "category"):
                        v = reg.get(k)
                        if isinstance(v, str) and v.strip():
                            parts.append(v.strip().lower())

                kind = " ".join(parts)

                # CN builds often use regaliaType="BANNER"/"CREST"/"TITLE" in regalia.json
                if "banner" in kind or "flag" in kind:
                    banners.append(it)
                elif "crest" in kind or "badge" in kind:
                    crests.append(it)
                elif "title" in kind:
                    titles.append(it)
                else:
                    if "bannerId" in it:
                        banners.append(it)
                    elif "crestId" in it:
                        crests.append(it)
                    elif "titleId" in it:
                        titles.append(it)

            if banners and not opts["banners"]:
                opts["banners"] = _normalize_options(
                    banners,
                    id_keys=("bannerId", "id"),
                    name_keys=("name", "title", "displayName", "localizedName", "shortName"),
                    prefix="旗帜 ",
                )
            if crests and not opts["crests"]:
                opts["crests"] = _normalize_options(
                    crests,
                    id_keys=("crestId", "id"),
                    name_keys=("name", "title", "displayName", "localizedName", "shortName"),
                    prefix="徽章 ",
                )
            if titles and not opts["titles"]:
                opts["titles"] = _normalize_options(
                    titles,
                    id_keys=("titleId", "id"),
                    name_keys=("name", "title", "displayName", "localizedName", "shortName"),
                    prefix="称号 ",
                )

    if regalia_payload is not None:
        _fill_regalia_from_payload(regalia_payload)

    # 3) Profile backgrounds
    bg_paths = [
        "/lol-game-data/assets/v1/summoner-profile-backgrounds.json",
        "/lol-game-data/assets/v1/summoner-profile-backgrounds.json?locale=zh_CN",
        "/lol-game-data/assets/v1/summoner-profile-backgrounds",
        "/lol-game-data/assets/v1/summoner-profile-backgrounds?locale=zh_CN",
        f"/lol-collections/v1/inventories/{summoner_id}/summoner-profile-backgrounds",
        f"/lol-collections/v1/inventories/{summoner_id}/summonerProfileBackgrounds",
        f"/lol-collections/v2/inventories/{summoner_id}/summoner-profile-backgrounds",
        f"/lol-collections/v2/inventories/{summoner_id}/summonerProfileBackgrounds",
        "/lol-summoner/v1/summoner-profile/backgrounds",
        "/lol-summoner/v1/summoner-profile-backgrounds",
    ]
    for path in bg_paths:
        status, data = await _probe(path)
        if status != 200:
            continue

        items = _extract_list(data)
        if items:
            opts["backgrounds"] = _normalize_options(
                items,
                id_keys=("backgroundId", "id"),
                name_keys=("name", "title", "displayName"),
                prefix="背景 ",
            )
            break

        ids = _extract_id_list(data, ("ownedBackgroundIds", "backgroundIds", "ownedIds", "ids"))
        if ids:
            opts["backgrounds"] = _ids_to_options(ids, prefix="背景")
            break

    # Remote fallback: fill missing categories with public catalogs.
    if not opts["icons"]:
        status, data = await _remote_json(_CDRAGON_PROFILE_ICONS_URL)
        if 200 <= status < 300:
            items = _extract_list(data)
            if items:
                opts["icons"] = _normalize_options(
                    items,
                    id_keys=("id", "profileIconId", "iconId"),
                    name_keys=("name", "title", "displayName"),
                    prefix="头像 ",
                )

    if not (opts["banners"] or opts["crests"] or opts["titles"]):
        status, data = await _remote_json(_CDRAGON_REGALIA_URL)
        if 200 <= status < 300 and data is not None:
            _fill_regalia_from_payload(data)

    # Limit sizes to keep UI responsive.
    opts["icons"] = (opts["icons"] or [])[:2000]
    opts["banners"] = (opts["banners"] or [])[:1600]
    opts["crests"] = (opts["crests"] or [])[:1600]
    opts["titles"] = (opts["titles"] or [])[:1600]
    opts["backgrounds"] = (opts["backgrounds"] or [])[:1200]

    return opts, probes


async def apply_cosmetics(
    api: LCUApi,
    session: aiohttp.ClientSession,
    *,
    profile_icon_id: int = 0,
    regalia_payload: Dict[str, Any] | None = None,
    background_payload: Dict[str, Any] | None = None,
) -> Tuple[bool, str, List[Dict[str, Any]]]:
    """Best-effort apply. Returns (ok, message, details).

    CN builds often accept the request but may immediately roll back if not owned or
    if the endpoint isn't authoritative. We verify by reading back (immediate + delayed).
    """

    import asyncio

    details: List[Dict[str, Any]] = []

    async def _read_current_icon() -> int:
        st, me = await api.get_json(session, "/lol-summoner/v1/current-summoner", timeout_s=3.0)
        if st == 200 and isinstance(me, dict):
            try:
                return int(me.get("profileIconId") or 0)
            except Exception:
                return 0
        return 0

    async def _read_current_regalia() -> Dict[str, Any]:
        for path in ("/lol-regalia/v2/current-summoner/regalia", "/lol-regalia/v1/current-summoner/regalia"):
            st, reg = await api.get_json(session, path, timeout_s=3.0)
            if st == 200 and isinstance(reg, dict):
                return reg
        return {}

    def _wanted_regalia(body: Dict[str, Any]) -> Dict[str, Any]:
        return {k: v for k, v in body.items() if v not in (None, "", 0)}

    attempted_icon = bool(profile_icon_id)
    attempted_regalia = bool(regalia_payload and _wanted_regalia(regalia_payload))
    attempted_bg = bool(background_payload)

    ok_any = False
    verified_icon = False
    verified_regalia = False

    # 1) Profile icon
    if attempted_icon:
        body = {"profileIconId": int(profile_icon_id)}
        before = await _read_current_icon()

        for method, path in (
            ("PUT", "/lol-summoner/v1/current-summoner/icon"),
            ("PATCH", "/lol-summoner/v1/current-summoner"),
            ("PUT", "/lol-summoner/v1/current-summoner"),
        ):
            status, resp = await api.request_json(session, method, path, json_body=body, timeout_s=4.0)
            details.append({"method": method, "path": path, "status": status, "body": body, "resp": resp})
            if status and 200 <= status < 300:
                ok_any = True
                after = await _read_current_icon()
                if after == int(profile_icon_id):
                    verified_icon = True
                    break

        after = await _read_current_icon()
        details.append(
            {
                "method": "VERIFY",
                "path": "/lol-summoner/v1/current-summoner",
                "status": 200,
                "body": {"before": before, "after": after, "wanted": int(profile_icon_id)},
            }
        )

        # Delayed rollback check
        if verified_icon:
            await asyncio.sleep(1.5)
            late = await _read_current_icon()
            details.append(
                {
                    "method": "VERIFY_LATE",
                    "path": "/lol-summoner/v1/current-summoner",
                    "status": 200,
                    "body": {"after": after, "late": late, "wanted": int(profile_icon_id)},
                }
            )
            if late != int(profile_icon_id):
                verified_icon = False

    # 2) Regalia (banner/crest/title)
    if attempted_regalia:
        body = _wanted_regalia(regalia_payload or {})
        before = await _read_current_regalia()

        # Your client: PATCH v2 -> 405, so we probe multiple.
        for method, path in (
            ("PATCH", "/lol-regalia/v2/current-summoner/regalia"),
            ("PUT", "/lol-regalia/v2/current-summoner/regalia"),
            ("PATCH", "/lol-regalia/v1/current-summoner/regalia"),
            ("PUT", "/lol-regalia/v1/current-summoner/regalia"),
        ):
            status, resp = await api.request_json(session, method, path, json_body=body, timeout_s=4.0)
            details.append({"method": method, "path": path, "status": status, "body": body, "resp": resp})
            if status and 200 <= status < 300:
                ok_any = True
                after = await _read_current_regalia()
                if any(after.get(k) == v for k, v in body.items()):
                    verified_regalia = True
                    break

        after = await _read_current_regalia()
        details.append(
            {
                "method": "VERIFY",
                "path": "/lol-regalia/*/current-summoner/regalia",
                "status": 200,
                "body": {"before": before, "after": after, "wanted": body},
            }
        )

    # 3) Background (still best-effort)
    if attempted_bg:
        body = {k: v for k, v in (background_payload or {}).items() if v not in (None, "", 0)}
        if body:
            for method, path in (
                ("PATCH", "/lol-summoner/v1/current-summoner"),
                ("PATCH", "/lol-summoner/v1/current-summoner/summoner-profile"),
                ("PUT", "/lol-summoner/v1/current-summoner/summoner-profile"),
            ):
                status, resp = await api.request_json(session, method, path, json_body=body, timeout_s=4.0)
                details.append({"method": method, "path": path, "status": status, "body": body, "resp": resp})
                if status and 200 <= status < 300:
                    ok_any = True
                    break

    # Message
    parts: List[str] = []
    if attempted_icon:
        parts.append("头像: 成功" if verified_icon else "头像: 未生效/回滚")
    if attempted_regalia:
        parts.append("旗帜/徽章/称号: 成功" if verified_regalia else "旗帜/徽章/称号: 客户端不支持或无权限")
    if attempted_bg:
        parts.append("背景: 已尝试")

    msg = "；".join(parts) if parts else "未提交任何修改。"

    if verified_icon or verified_regalia:
        return True, msg, details

    if ok_any:
        return True, msg + "（请求返回2xx，但校验未通过）", details

    return False, msg + "（所有接口均失败）", details
