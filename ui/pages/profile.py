from __future__ import annotations

from typing import Any, Dict, List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ui.bus import ui_bus
from ui.components import MatchCard
from ui.image_utils import set_label_pixmap
from ui.pages.common import make_panel


class ProfilePage(QWidget):
    def __init__(self):
        super().__init__()
        self._me_puuid = ""
        self._me_summoner_id = 0
        self._matches: List[Dict[str, Any]] = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(14)

        box = make_panel()
        b = QVBoxLayout(box)
        b.setContentsMargins(18, 16, 18, 16)
        b.setSpacing(12)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(14)

        self.avatar = QLabel("")
        self.avatar.setFixedSize(72, 72)
        self.avatar.setStyleSheet("background: #eef3f7; border-radius: 14px;")
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(6)

        self.me_name = QLabel("未连接")
        self.me_name.setStyleSheet("font-size: 22px; font-weight: 900; color: #0f1720;")
        self.me_rank = QLabel("段位: -")
        self.me_rank.setStyleSheet("color: #5b6b76; font-size: 13px;")

        title_col.addWidget(self.me_name)
        title_col.addWidget(self.me_rank)

        header.addWidget(self.avatar)
        header.addLayout(title_col)
        header.addStretch()

        self.btn_refresh = QPushButton("刷新战绩")
        self.btn_refresh.setObjectName("PrimaryBtn")
        self.btn_refresh.clicked.connect(lambda: ui_bus.profile_refresh_request_signal.emit())
        header.addWidget(self.btn_refresh)

        self.me_wr = QLabel("近两月排位: -")
        self.me_wr.setStyleSheet("color: #5b6b76; font-size: 13px;")

        champs_title = QLabel("常用英雄")
        champs_title.setStyleSheet("color: #0f1720; font-weight: 700; font-size: 13px;")

        champ_row = QHBoxLayout()
        champ_row.setContentsMargins(0, 0, 0, 0)
        champ_row.setSpacing(8)
        self._champ_icons: List[QLabel] = []
        for _ in range(5):
            lab = QLabel("")
            lab.setFixedSize(28, 28)
            lab.setStyleSheet("background: #eef3f7; border-radius: 7px;")
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._champ_icons.append(lab)
            champ_row.addWidget(lab)
        champ_row.addStretch()

        matches_title = QLabel("近期对局（含大乱斗）")
        matches_title.setStyleSheet("color: #0f1720; font-weight: 900; font-size: 13px;")

        self.match_scroll = QScrollArea()
        self.match_scroll.setWidgetResizable(True)
        self.match_scroll.setStyleSheet("background: transparent; border: none;")
        self.match_inner = QWidget()
        self.match_lay = QVBoxLayout(self.match_inner)
        self.match_lay.setContentsMargins(0, 0, 0, 0)
        self.match_lay.setSpacing(10)
        self.match_scroll.setWidget(self.match_inner)

        self.matches_empty = QLabel("暂无可用对局（可能是客户端未加载完或接口返回空）")
        self.matches_empty.setStyleSheet("color: #8a9aa6; font-size: 12px; padding: 10px 2px;")
        self.matches_empty.setVisible(True)

        self._match_cards: List[MatchCard] = []

        b.addLayout(header)
        b.addWidget(self.me_wr)
        b.addWidget(champs_title)
        b.addLayout(champ_row)
        b.addWidget(matches_title)
        b.addWidget(self.match_scroll)
        b.addWidget(self.matches_empty)

        lay.addWidget(box)

    def _on_match_clicked(self, summary: Dict[str, Any]) -> None:
        try:
            gid = int(summary.get("game_id") or 0)
        except Exception:
            gid = 0
        if not gid:
            return

        ui_bus.open_match_detail_signal.emit(
            {
                "matches": self._matches,
                "selectedGameId": gid,
                "puuid": self._me_puuid,
                "summonerId": int(self._me_summoner_id or 0),
                "meName": self.me_name.text(),
            }
        )

    def update_profile(self, data: Dict[str, Any]) -> None:
        self._me_puuid = str(data.get("puuid") or "")
        try:
            self._me_summoner_id = int(data.get("summoner_id") or 0)
        except Exception:
            self._me_summoner_id = 0

        self.me_name.setText(str(data.get("name", "召唤师")))
        self.me_rank.setText(f"段位: {data.get('rank', '未知')}")
        self.me_wr.setText(
            f"近两月排位: {data.get('wins', 0)}胜/{data.get('losses', 0)}负  胜率 {data.get('wr', '0%')}"
        )

        set_label_pixmap(
            self.avatar,
            path=str(data.get("profile_icon_path") or ""),
            size=72,
            rounded=True,
            radius=36,
        )

        icons: List[str] = data.get("top_champion_icons") or []
        for i, lab in enumerate(self._champ_icons):
            set_label_pixmap(lab, path=icons[i] if i < len(icons) else "", size=28, rounded=True, radius=7)

        matches: List[Dict[str, Any]] = data.get("recent_matches") or []
        self._matches = matches
        self.matches_empty.setVisible(len(matches) == 0)

        while len(self._match_cards) < len(matches):
            card = MatchCard()
            card.clicked.connect(self._on_match_clicked)
            self._match_cards.append(card)
            self.match_lay.addWidget(card)

        for i, card in enumerate(self._match_cards):
            card.setVisible(i < len(matches))
            if i < len(matches):
                card.set_match(matches[i])

