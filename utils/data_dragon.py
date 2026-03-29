from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import requests
from utils.app_paths import resource_assets_root, user_cache_root


class DataDragon:
    def __init__(self):
        self.version: str = "14.4.1"
        # champion_id(int) -> {"name": str, "alias": str}
        self.champion_meta: Dict[int, Dict[str, str]] = {}
        # spell_id(int) -> spell_key(str), e.g. 4 -> "SummonerFlash"
        self.spell_keys: Dict[int, str] = {}
        self._loaded = False

        assets_dir = resource_assets_root()
        cache_dir = user_cache_root() / "dd"
        cache_dir.mkdir(parents=True, exist_ok=True)

        self._name_seed_path = assets_dir / "champion_zh_CN.json"
        self._meta_seed_path = assets_dir / "champion_meta_zh_CN.json"
        self._spell_seed_path = assets_dir / "summoner_spells_zh_CN.json"

        self._name_cache_path = cache_dir / "champion_zh_CN.json"
        self._meta_cache_path = cache_dir / "champion_meta_zh_CN.json"
        self._spell_cache_path = cache_dir / "summoner_spells_zh_CN.json"

    def _load_cache(self) -> bool:
        # 1) Prefer writable user cache.
        # Prefer meta cache (name + alias + version)
        try:
            if self._meta_cache_path.exists():
                data = json.loads(self._meta_cache_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    ver = data.get("version")
                    if isinstance(ver, str) and ver:
                        self.version = ver
                    champs = data.get("champions")
                    if isinstance(champs, dict):
                        out: Dict[int, Dict[str, str]] = {}
                        for k, v in champs.items():
                            try:
                                cid = int(k)
                            except Exception:
                                continue
                            if not isinstance(v, dict):
                                continue
                            name = str(v.get("name") or "")
                            alias = str(v.get("alias") or "")
                            if name:
                                out[cid] = {"name": name, "alias": alias}
                        if out:
                            self.champion_meta = out
                            return True
        except Exception:
            pass

        # 2) Fallback: bundled seed (read-only in exe).
        try:
            if self._meta_seed_path.exists():
                data = json.loads(self._meta_seed_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    ver = data.get("version")
                    if isinstance(ver, str) and ver:
                        self.version = ver
                    champs = data.get("champions")
                    if isinstance(champs, dict):
                        out: Dict[int, Dict[str, str]] = {}
                        for k, v in champs.items():
                            try:
                                cid = int(k)
                            except Exception:
                                continue
                            if not isinstance(v, dict):
                                continue
                            name = str(v.get("name") or "")
                            alias = str(v.get("alias") or "")
                            if name:
                                out[cid] = {"name": name, "alias": alias}
                        if out:
                            self.champion_meta = out
                            return True
        except Exception:
            pass

        # 3) Fallback: old name-only cache
        try:
            if self._name_cache_path.exists():
                data = json.loads(self._name_cache_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    out: Dict[int, Dict[str, str]] = {}
                    for k, v in data.items():
                        try:
                            cid = int(k)
                        except Exception:
                            continue
                        out[cid] = {"name": str(v), "alias": ""}
                    if out:
                        self.champion_meta = out
                        return True
        except Exception:
            pass

        # 4) Last fallback: bundled name-only seed.
        try:
            if self._name_seed_path.exists():
                data = json.loads(self._name_seed_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    out: Dict[int, Dict[str, str]] = {}
                    for k, v in data.items():
                        try:
                            cid = int(k)
                        except Exception:
                            continue
                        out[cid] = {"name": str(v), "alias": ""}
                    if out:
                        self.champion_meta = out
                        return True
        except Exception:
            pass

        return False

    def _save_cache(self) -> None:
        try:
            self._meta_cache_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "version": self.version,
                "champions": {str(k): v for k, v in self.champion_meta.items()},
            }
            self._meta_cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

        # Keep name-only cache for backwards compatibility.
        try:
            name_map = {str(k): v.get("name", "") for k, v in self.champion_meta.items()}
            self._name_cache_path.write_text(json.dumps(name_map, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def _load_spell_cache(self) -> bool:
        try:
            candidates = [self._spell_cache_path, self._spell_seed_path]
            for p in candidates:
                if not p.exists():
                    continue
                data = json.loads(p.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    continue
                ver = data.get("version")
                if isinstance(ver, str) and ver:
                    self.version = ver
                spells = data.get("spells")
                if not isinstance(spells, dict):
                    continue
                out: Dict[int, str] = {}
                for k, v in spells.items():
                    try:
                        sid = int(k)
                    except Exception:
                        continue
                    key = str(v or "")
                    if key:
                        out[sid] = key
                if out:
                    self.spell_keys = out
                    return True
        except Exception:
            return False
        return False

    def _save_spell_cache(self) -> None:
        try:
            self._spell_cache_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "version": self.version,
                "spells": {str(k): v for k, v in self.spell_keys.items()},
            }
            self._spell_cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def _get_latest_version(self) -> str:
        try:
            url = "https://ddragon.leagueoflegends.com/api/versions.json"
            v = requests.get(url, timeout=5).json()[0]
            return str(v)
        except Exception:
            return self.version

    def _fetch_champion_meta(self) -> Dict[int, Dict[str, str]]:
        url = f"https://ddragon.leagueoflegends.com/cdn/{self.version}/data/zh_CN/champion.json"
        try:
            response = requests.get(url, timeout=5).json()
            champion_list = response.get("data", {})
            if not isinstance(champion_list, dict):
                return {}

            out: Dict[int, Dict[str, str]] = {}
            for _name, info in champion_list.items():
                if not isinstance(info, dict):
                    continue
                key = info.get("key")
                alias = info.get("id")  # e.g. "Aatrox"
                name = info.get("name")
                try:
                    cid = int(key)
                except Exception:
                    continue
                out[cid] = {"name": str(name or ""), "alias": str(alias or "")}
            return out
        except Exception as e:
            print(f"英雄数据同步失败: {e}")
            return {}

    def _fetch_spell_keys(self) -> Dict[int, str]:
        url = f"https://ddragon.leagueoflegends.com/cdn/{self.version}/data/zh_CN/summoner.json"
        try:
            response = requests.get(url, timeout=5).json()
            data = response.get("data")
            if not isinstance(data, dict):
                return {}
            out: Dict[int, str] = {}
            for _k, info in data.items():
                if not isinstance(info, dict):
                    continue
                try:
                    sid = int(info.get("key"))
                except Exception:
                    continue
                spell_key = str(info.get("id") or "")
                if sid and spell_key:
                    out[sid] = spell_key
            return out
        except Exception:
            return {}

    def ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._loaded = True

        # Fast path: load local caches.
        self._load_cache()
        self._load_spell_cache()

        # Best effort: refresh from network if available.
        if not self.champion_meta or not self.spell_keys:
            self.version = self._get_latest_version()

            if not self.champion_meta:
                self.champion_meta = self._fetch_champion_meta()
                if self.champion_meta:
                    self._save_cache()

            if not self.spell_keys:
                self.spell_keys = self._fetch_spell_keys()
                if self.spell_keys:
                    self._save_spell_cache()

    def resolve_name(self, champion_id) -> str:
        try:
            cid = int(champion_id)
        except Exception:
            return "未知英雄"

        self.ensure_loaded()
        return self.champion_meta.get(cid, {}).get("name") or "未知英雄"

    def resolve_alias(self, champion_id) -> str:
        try:
            cid = int(champion_id)
        except Exception:
            return ""

        self.ensure_loaded()
        return self.champion_meta.get(cid, {}).get("alias") or ""

    def champion_icon_url(self, champion_id: int) -> str:
        alias = self.resolve_alias(champion_id)
        if not alias:
            return ""
        return f"https://ddragon.leagueoflegends.com/cdn/{self.version}/img/champion/{alias}.png"

    def item_icon_url(self, item_id: int) -> str:
        try:
            iid = int(item_id)
        except Exception:
            return ""
        if iid <= 0:
            return ""
        self.ensure_loaded()
        return f"https://ddragon.leagueoflegends.com/cdn/{self.version}/img/item/{iid}.png"

    def spell_icon_url(self, spell_id: int) -> str:
        try:
            sid = int(spell_id)
        except Exception:
            return ""
        if sid <= 0:
            return ""
        self.ensure_loaded()
        key = self.spell_keys.get(sid, "")
        if not key:
            return ""
        return f"https://ddragon.leagueoflegends.com/cdn/{self.version}/img/spell/{key}.png"


dd_helper = DataDragon()
