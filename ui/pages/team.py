from __future__ import annotations

from typing import Any, Dict, List, Tuple

from PyQt6.QtWidgets import QLabel, QScrollArea, QVBoxLayout, QWidget

from ui.bus import ui_bus
from ui.components import PlayerCard
from ui.pages.common import make_panel


def _section_title(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setStyleSheet("font-size: 14px; font-weight: 900; color: #0f1720;")
    return lab


def _section_desc(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setStyleSheet("color: #5b6b76; font-size: 12px;")
    lab.setWordWrap(True)
    return lab


class TeamPage(QWidget):
    def __init__(self):
        super().__init__()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(12)

        hint = QLabel(
            "选人阶段自动刷新我方信息（最近胜率 / 段位 / 常用英雄）。\n"
            "当前版本聚焦我方数据，优先保证稳定性和速度。"
        )
        hint.setStyleSheet("color: #5b6b76; font-size: 12px;")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        left_panel, self.cards_a = self._build_side(
            title="我方",
            desc="显示我方 5 人。",
        )
        self.cards_b: List[PlayerCard] = []
        lay.addWidget(left_panel, 1)

    def _build_side(self, *, title: str, desc: str) -> Tuple[QWidget, List[PlayerCard]]:
        panel = make_panel()
        p_lay = QVBoxLayout(panel)
        p_lay.setContentsMargins(14, 12, 14, 12)
        p_lay.setSpacing(10)

        p_lay.addWidget(_section_title(title))
        p_lay.addWidget(_section_desc(desc))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background: transparent; border: none;")

        inner = QWidget()
        inner_lay = QVBoxLayout(inner)
        inner_lay.setContentsMargins(0, 0, 0, 0)
        inner_lay.setSpacing(12)

        cards: List[PlayerCard] = []
        for _ in range(5):
            card = PlayerCard()
            card.clicked.connect(self._on_player_clicked)
            inner_lay.addWidget(card)
            cards.append(card)
        inner_lay.addStretch()

        scroll.setWidget(inner)
        p_lay.addWidget(scroll, 1)

        return panel, cards

    def update_team_stats(self, stats: List[Dict[str, Any]]) -> None:
        for i, card in enumerate(self.cards_a):
            card.set_player(stats[i] if i < len(stats) else None)

    def update_enemy_stats(self, stats: List[Dict[str, Any]]) -> None:
        # Enemy panel is intentionally disabled in current version.
        return

    def _on_player_clicked(self, payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            return
        matches = payload.get("recent_matches")
        if not isinstance(matches, list) or not matches:
            return

        selected_gid = 0
        for m in matches:
            if not isinstance(m, dict):
                continue
            try:
                selected_gid = int(m.get("game_id") or 0)
            except Exception:
                selected_gid = 0
            if selected_gid:
                break
        if not selected_gid:
            return

        try:
            sid = int(payload.get("summoner_id") or 0)
        except Exception:
            sid = 0
        puuid = str(payload.get("puuid") or "")
        if not puuid or not sid:
            return

        ui_bus.open_match_detail_signal.emit(
            {
                "matches": matches,
                "selectedGameId": selected_gid,
                "puuid": puuid,
                "summonerId": sid,
                "meName": str(payload.get("name") or "召唤师"),
            }
        )
