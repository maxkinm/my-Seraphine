from __future__ import annotations

from typing import Any, Dict, List, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ui.bus import ui_bus
from ui.image_utils import set_label_pixmap
from ui.pages.common import make_panel
from ui.theme import apply_shadow, card_frame_qss, surface_bg


def _fmt_dur(seconds: int) -> str:
    try:
        s = int(seconds)
    except Exception:
        s = 0
    if s <= 0:
        return "-"
    return f"{s//60:02d}:{s%60:02d}"


class _MatchNavCard(QFrame):
    clicked = pyqtSignal(object)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._game_id = 0
        self._selected = False
        self._win = False

        self.icon = QLabel("")
        self.icon.setFixedSize(44, 44)
        self.icon.setStyleSheet("background: rgba(255,255,255,0.55); border-radius: 10px; border: none;")
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.title = QLabel("-")
        self.title.setStyleSheet(
            "color: #0f1720; font-weight: 900; font-size: 14px; background: transparent; border: none;"
        )
        self.sub = QLabel("-")
        self.sub.setStyleSheet(
            "color: #4f6572; font-size: 12px; background: transparent; border: none;"
        )

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)
        col.addWidget(self.title)
        col.addWidget(self.sub)

        row = QHBoxLayout(self)
        row.setContentsMargins(8, 8, 8, 8)
        row.setSpacing(10)
        row.addWidget(self.icon)
        row.addLayout(col, 1)

        apply_shadow(self, blur=18, dy=6, alpha=14)
        self._apply_style()

    def set_selected(self, selected: bool) -> None:
        self._selected = bool(selected)
        self._apply_style()

    def _apply_style(self) -> None:
        if self._win:
            bg = (
                "qlineargradient(x1:0,y1:0,x2:1,y2:1,"
                "stop:0 rgba(232,244,255,0.96),stop:1 rgba(205,229,255,0.90))"
            )
            if self._selected:
                bg = (
                    "qlineargradient(x1:0,y1:0,x2:1,y2:1,"
                    "stop:0 rgba(219,238,255,0.98),stop:1 rgba(183,217,255,0.94))"
                )
            hover_bg = (
                "qlineargradient(x1:0,y1:0,x2:1,y2:1,"
                "stop:0 rgba(222,239,255,0.98),stop:1 rgba(190,221,255,0.92))"
            )
            border = "rgba(64, 145, 255, 0.48)" if self._selected else "rgba(64, 145, 255, 0.30)"
            hover_border = "rgba(64, 145, 255, 0.44)"
        else:
            bg = (
                "qlineargradient(x1:0,y1:0,x2:1,y2:1,"
                "stop:0 rgba(255,238,236,0.96),stop:1 rgba(255,219,215,0.90))"
            )
            if self._selected:
                bg = (
                    "qlineargradient(x1:0,y1:0,x2:1,y2:1,"
                    "stop:0 rgba(255,230,227,0.98),stop:1 rgba(255,207,201,0.94))"
                )
            hover_bg = (
                "qlineargradient(x1:0,y1:0,x2:1,y2:1,"
                "stop:0 rgba(255,233,230,0.98),stop:1 rgba(255,210,204,0.92))"
            )
            border = "rgba(235, 92, 76, 0.44)" if self._selected else "rgba(235, 92, 76, 0.28)"
            hover_border = "rgba(235, 92, 76, 0.42)"

        self.setStyleSheet(
            "QFrame {"
            f" background: {bg};"
            f" border: 1px solid {border};"
            " border-radius: 10px;"
            " }"
            "QFrame:hover {"
            f" background: {hover_bg};"
            f" border: 1px solid {hover_border};"
            " }"
            "QLabel { background: transparent; border: none; }"
        )

    def set_match(self, summary: Dict[str, Any]) -> None:
        try:
            self._game_id = int(summary.get("game_id") or 0)
        except Exception:
            self._game_id = 0
        self._win = bool(summary.get("win"))

        queue = str(summary.get("queue") or "未知模式")
        when = str(summary.get("time") or "")
        kda = str(summary.get("kda") or "-")

        self.title.setText(queue)
        self.sub.setText(" ".join([x for x in (when, kda) if x]))

        set_label_pixmap(
            self.icon,
            path=str(summary.get("champion_icon_path") or ""),
            size=44,
            rounded=True,
            radius=12,
        )

        self._apply_style()

    def mousePressEvent(self, e) -> None:
        try:
            if e and e.button() == Qt.MouseButton.LeftButton and self._game_id:
                self.clicked.emit(self._game_id)
        except Exception:
            pass
        return super().mousePressEvent(e)


class _ParticipantRow(QFrame):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("ParticipantRow")
        self._highlight = False
        self._is_ally = False
        self._is_me = False
        apply_shadow(self, blur=10, dy=4, alpha=8)
        self.champ = QLabel("")
        self.champ.setFixedSize(38, 38)
        self.champ.setStyleSheet("background: #eef3f7; border-radius: 10px;")
        self.champ.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.sp1 = QLabel("")
        self.sp1.setFixedSize(18, 18)
        self.sp1.setStyleSheet("background: rgba(15,23,32,0.06); border-radius: 4px;")
        self.sp1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sp2 = QLabel("")
        self.sp2.setFixedSize(18, 18)
        self.sp2.setStyleSheet("background: rgba(15,23,32,0.06); border-radius: 4px;")
        self.sp2.setAlignment(Qt.AlignmentFlag.AlignCenter)

        spells = QVBoxLayout()
        spells.setContentsMargins(0, 0, 0, 0)
        spells.setSpacing(2)
        spells.addWidget(self.sp1)
        spells.addWidget(self.sp2)

        self.level = QLabel("-")
        self.level.setFixedWidth(26)
        self.level.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.level.setStyleSheet("color: #5b6b76; font-size: 12px;")

        self.name = QLabel("-")
        self.name.setStyleSheet("color: #0f1720; font-weight: 800; font-size: 13px;")
        self.side_tag = QLabel("")
        self.side_tag.setFixedWidth(42)
        self.side_tag.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.side_tag.setStyleSheet(
            "background: rgba(15,23,32,0.06);"
            "border: 1px solid rgba(15,23,32,0.08);"
            "border-radius: 6px;"
            "font-size: 11px;"
            "font-weight: 900;"
            "color: #31424e;"
        )

        self.items: List[QLabel] = []
        items_row = QHBoxLayout()
        items_row.setContentsMargins(0, 0, 0, 0)
        items_row.setSpacing(3)
        for _ in range(7):
            it = QLabel("")
            it.setFixedSize(22, 22)
            it.setStyleSheet("background: rgba(15,23,32,0.06); border-radius: 7px;")
            it.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.items.append(it)
            items_row.addWidget(it)

        left = QHBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(8)
        left.addWidget(self.champ)
        left.addLayout(spells)
        left.addWidget(self.level)
        left.addWidget(self.side_tag)
        left.addWidget(self.name, 1)
        left.addLayout(items_row)

        def _mk_num(w: int) -> QLabel:
            lab = QLabel("-")
            lab.setFixedWidth(w)
            lab.setFixedHeight(28)
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lab.setStyleSheet(
                "QLabel {"
                " background: transparent;"
                " border: none;"
                " border-radius: 0px;"
                " color: #172c3a;"
                " font-size: 11px;"
                " font-weight: 800;"
                " }"
            )
            return lab

        self.kda = _mk_num(90)
        self.cs = _mk_num(58)
        self.gold = _mk_num(74)
        self.dmg = _mk_num(74)

        row = QHBoxLayout(self)
        row.setContentsMargins(10, 4, 10, 4)
        row.setSpacing(10)
        row.addLayout(left, 1)
        row.addWidget(self.kda)
        row.addWidget(self.cs)
        row.addWidget(self.gold)
        row.addWidget(self.dmg)
        self._apply_style()
    def _apply_style(self) -> None:
        if self._is_me:
            bg = "rgba(0, 166, 186, 0.12)"
            border = "rgba(0, 166, 186, 0.28)"
            name_color = "#0f1720"
        elif self._is_ally or self._highlight:
            bg = "rgba(44, 145, 255, 0.08)"
            border = "rgba(44, 145, 255, 0.20)"
            name_color = "#10324a"
        else:
            bg = "rgba(235, 92, 76, 0.06)"
            border = "rgba(235, 92, 76, 0.16)"
            name_color = "#3e2a2a"

        hover_bg = "rgba(15, 23, 32, 0.03)"
        self.setStyleSheet(
            "QFrame#ParticipantRow {"
            f" background: {bg};"
            f" border: 1px solid {border};"
            " border-radius: 8px;"
            " }"
            "QFrame#ParticipantRow:hover {"
            f" background: {hover_bg};"
            " }"
        )
        if hasattr(self, "name"):
            self.name.setStyleSheet(f"color: {name_color}; font-weight: 900; font-size: 13px;")

    def set_highlight(self, on: bool) -> None:
        self._highlight = bool(on)
        self._apply_style()

    def set_context(self, *, is_me: bool, is_ally: bool) -> None:
        self._is_me = bool(is_me)
        self._is_ally = bool(is_ally)
        if self._is_me:
            self.side_tag.setText("我")
            self.side_tag.setStyleSheet(
                "background: rgba(0,166,186,0.18);"
                "border: 1px solid rgba(0,166,186,0.40);"
                "border-radius: 6px;"
                "font-size: 11px;"
                "font-weight: 900;"
                "color: #0f5d68;"
            )
        elif self._is_ally:
            self.side_tag.setText("我方")
            self.side_tag.setStyleSheet(
                "background: rgba(44,145,255,0.16);"
                "border: 1px solid rgba(44,145,255,0.30);"
                "border-radius: 6px;"
                "font-size: 11px;"
                "font-weight: 900;"
                "color: #1b5e86;"
            )
        else:
            self.side_tag.setText("敌方")
            self.side_tag.setStyleSheet(
                "background: rgba(235,92,76,0.14);"
                "border: 1px solid rgba(235,92,76,0.28);"
                "border-radius: 6px;"
                "font-size: 11px;"
                "font-weight: 900;"
                "color: #8d3427;"
            )
        self._apply_style()

    def set_participant(self, p: Dict[str, Any]) -> None:
        set_label_pixmap(
            self.champ,
            path=str(p.get("champion_icon_path") or ""),
            size=38,
            rounded=True,
            radius=10,
        )

        sp_paths = p.get("spell_icon_paths") if isinstance(p.get("spell_icon_paths"), list) else []
        set_label_pixmap(self.sp1, path=str(sp_paths[0]) if len(sp_paths) > 0 else "", size=18, rounded=True, radius=4)
        set_label_pixmap(self.sp2, path=str(sp_paths[1]) if len(sp_paths) > 1 else "", size=18, rounded=True, radius=4)

        self.level.setText(str(int(p.get("champ_level") or 0) or "-"))
        self.name.setText(str(p.get("summoner_name") or "召唤师"))

        self.kda.setText(str(p.get("kda") or "-"))
        self.cs.setText(str(int(p.get("cs") or 0)))
        self.gold.setText(str(int(p.get("gold") or 0)))
        self.dmg.setText(str(int(p.get("dmg") or 0)))

        it_paths = p.get("item_icon_paths") if isinstance(p.get("item_icon_paths"), list) else []
        for i, lab in enumerate(self.items):
            set_label_pixmap(
                lab,
                path=str(it_paths[i]) if i < len(it_paths) else "",
                size=22,
                rounded=True,
                radius=6,
            )


class MatchDetailPage(QWidget):
    def __init__(self):
        super().__init__()

        self._matches: List[Dict[str, Any]] = []
        self._selected_game_id = 0
        self._puuid = ""
        self._summoner_id = 0
        self._me_name = ""

        page = QVBoxLayout(self)
        page.setContentsMargins(6, 6, 6, 6)
        page.setSpacing(10)

        topbar = make_panel(radius=12, shadow=False)
        top_lay = QHBoxLayout(topbar)
        top_lay.setContentsMargins(10, 8, 10, 8)
        top_lay.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("按召唤师名称筛选（仅界面占位）")
        self.search_input.setMinimumHeight(30)
        self.search_input.setStyleSheet(
            "QLineEdit { background: rgba(255,255,255,0.9); border: 1px solid rgba(15,23,32,0.12);"
            "border-radius: 8px; padding: 6px 10px; color: #0f1720; }"
        )
        self.scope_combo = QComboBox()
        self.scope_combo.addItems(["生涯"])
        self.queue_combo = QComboBox()
        self.queue_combo.addItems(["全部"])
        for cb in (self.scope_combo, self.queue_combo):
            cb.setMinimumHeight(30)
            cb.setStyleSheet(
                "QComboBox { background: rgba(255,255,255,0.9); border: 1px solid rgba(15,23,32,0.12);"
                "border-radius: 8px; padding: 4px 10px; color: #0f1720; }"
            )

        top_lay.addWidget(self.search_input, 1)
        top_lay.addWidget(self.scope_combo)
        top_lay.addWidget(self.queue_combo)
        page.addWidget(topbar)

        root = QHBoxLayout()
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        left = make_panel(radius=12, shadow=True)

        left.setFixedWidth(250)
        l_lay = QVBoxLayout(left)
        l_lay.setContentsMargins(12, 12, 12, 12)
        l_lay.setSpacing(10)

        t = QLabel("对局")
        t.setStyleSheet("font-size: 14px; font-weight: 900; color: #0f1720;")
        l_lay.addWidget(t)

        self.left_scroll = QScrollArea()
        self.left_scroll.setWidgetResizable(True)
        self.left_scroll.setStyleSheet("background: transparent; border: none;")

        self.left_inner = QWidget()
        self.left_lay = QVBoxLayout(self.left_inner)
        self.left_lay.setContentsMargins(0, 0, 0, 0)
        self.left_lay.setSpacing(8)
        self.left_scroll.setWidget(self.left_inner)

        l_lay.addWidget(self.left_scroll, 1)

        btns = QHBoxLayout()
        self.btn_prev = QPushButton("←")
        self.btn_next = QPushButton("→")
        for b in (self.btn_prev, self.btn_next):
            b.setFixedSize(36, 32)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(
                "QPushButton { border: none; background: rgba(15,23,32,0.04); border-radius: 12px; }"
                "QPushButton:hover { background: rgba(15,23,32,0.07); }"
            )
        btns.addWidget(self.btn_prev)
        btns.addWidget(self.btn_next)
        btns.addStretch()
        l_lay.addLayout(btns)

        right = QWidget()
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lay.setSpacing(10)

        self.header = make_panel(radius=12, shadow=True)

        h_lay = QHBoxLayout(self.header)
        h_lay.setContentsMargins(16, 14, 16, 14)
        h_lay.setSpacing(12)

        self.h_icon = QLabel("")
        self.h_icon.setFixedSize(54, 54)
        self.h_icon.setStyleSheet("background: #eef3f7; border-radius: 14px;")
        self.h_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.h_title = QLabel("对局详情")
        self.h_title.setStyleSheet("font-size: 22px; font-weight: 900; color: #0f1720; background: transparent; border: none;")
        self.h_sub = QLabel("从战绩点击进入")
        self.h_sub.setStyleSheet("color: #5b6b76; font-size: 12px; background: transparent; border: none;")

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        col.addWidget(self.h_title)
        col.addWidget(self.h_sub)

        h_lay.addWidget(self.h_icon)
        h_lay.addLayout(col, 1)

        self.detail_scroll = QScrollArea()
        self.detail_scroll.setWidgetResizable(True)
        self.detail_scroll.setStyleSheet("background: transparent; border: none;")

        self.detail_inner = QWidget()
        self.detail_lay = QVBoxLayout(self.detail_inner)
        self.detail_lay.setContentsMargins(0, 0, 0, 0)
        self.detail_lay.setSpacing(12)
        self.detail_scroll.setWidget(self.detail_inner)

        r_lay.addWidget(self.header)
        r_lay.addWidget(self.detail_scroll, 1)

        root.addWidget(left)
        root.addWidget(right, 1)
        page.addLayout(root, 1)

        self.btn_prev.clicked.connect(lambda: self._shift(-1))
        self.btn_next.clicked.connect(lambda: self._shift(1))

        self._cards: List[_MatchNavCard] = []
        self._game_to_idx: Dict[int, int] = {}

        ui_bus.match_detail_result_signal.connect(self.on_result)

        self._clear_detail("从左侧选择一局查看")

    def open_context(
        self,
        *,
        matches: List[Dict[str, Any]],
        selected_game_id: int,
        puuid: str,
        summoner_id: int,
        me_name: str,
    ) -> None:
        self._matches = matches or []
        self._puuid = str(puuid or "")
        self._summoner_id = int(summoner_id or 0)
        self._me_name = str(me_name or "")

        self._build_left()
        self._select_by_game_id(int(selected_game_id or 0))

    def _build_left(self) -> None:
        # Clear layout items to avoid accumulating stretches on repeated opens.
        while self.left_lay.count():
            it = self.left_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)

        self._cards = []
        self._game_to_idx = {}
        if not self._matches:
            lab = QLabel("暂无对局列表")
            lab.setStyleSheet("color: #8a9aa6; font-size: 12px; padding: 8px 2px;")
            self.left_lay.addWidget(lab)
            self.left_lay.addStretch()
            return

        for i, m in enumerate(self._matches):
            card = _MatchNavCard()
            card.set_match(m)
            card.clicked.connect(self._select_by_game_id)
            self._cards.append(card)
            self._game_to_idx[int(m.get("game_id") or 0)] = i
            self.left_lay.addWidget(card)

        self.left_lay.addStretch()

    def _shift(self, delta: int) -> None:
        if not self._matches:
            return
        idx = self._game_to_idx.get(int(self._selected_game_id or 0), 0)
        idx2 = max(0, min(len(self._matches) - 1, idx + int(delta)))
        gid = int(self._matches[idx2].get("game_id") or 0)
        if gid:
            self._select_by_game_id(gid)

    def _select_by_game_id(self, game_id: int) -> None:
        try:
            gid = int(game_id)
        except Exception:
            gid = 0
        if not gid:
            return

        self._selected_game_id = gid

        for c in self._cards:
            c.set_selected(False)
        idx = self._game_to_idx.get(gid, -1)
        if 0 <= idx < len(self._cards):
            self._cards[idx].set_selected(True)

        summary = None
        for m in self._matches:
            try:
                if int(m.get("game_id") or 0) == gid:
                    summary = m
                    break
            except Exception:
                continue

        if not isinstance(summary, dict):
            summary = {"game_id": gid}

        self._render_summary(summary)
        self._clear_detail("正在加载对局详情...")
        ui_bus.match_detail_action_signal.emit({"gameId": int(gid), "puuid": self._puuid, "summonerId": self._summoner_id})

    def _render_summary(self, s: Dict[str, Any]) -> None:
        res = "胜利" if s.get("win") else "失败"
        queue = str(s.get("queue") or "未知模式")
        when = str(s.get("time") or "")
        gid = int(s.get("game_id") or 0)
        champ = str(s.get("champion_name") or "")

        self.h_title.setText(res)
        self.h_sub.setText(f"{queue}  {when}  {champ}  游戏ID: {gid}")

        set_label_pixmap(
            self.h_icon,
            path=str(s.get("champion_icon_path") or ""),
            size=54,
            rounded=True,
            radius=14,
        )

        if s.get("win"):
            self.header.setStyleSheet(
                card_frame_qss(radius=12, bg=surface_bg(tint="rgba(64, 145, 255, 0.22)"), border_alpha=0.08)
            )
        else:
            self.header.setStyleSheet(
                card_frame_qss(radius=12, bg=surface_bg(tint="rgba(235, 92, 76, 0.18)"), border_alpha=0.08)
            )

    def _clear_detail(self, tip: str) -> None:
        while self.detail_lay.count():
            it = self.detail_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)

        lab = QLabel(tip)
        lab.setStyleSheet("color: #5b6b76; font-size: 12px; padding: 8px 2px;")
        self.detail_lay.addWidget(lab)
        self.detail_lay.addStretch()

    def _render_team_block(
        self,
        *,
        title: str,
        tint: str,
        parts: List[Dict[str, Any]],
        totals: Dict[str, Any],
        me_team_id: int,
    ) -> None:
        panel = make_panel(radius=10, tint=tint, shadow=True)

        lay = QVBoxLayout(panel)
        lay.setContentsMargins(0, 0, 0, 10)
        lay.setSpacing(8)

        header_wrap = QFrame()
        header_wrap.setStyleSheet(
            "QFrame {"
            f"background: {surface_bg(tint=tint)};"
            "border-top-left-radius: 10px;"
            "border-top-right-radius: 10px;"
            "border-bottom-left-radius: 0px;"
            "border-bottom-right-radius: 0px;"
            "}"
        )
        header = QHBoxLayout(header_wrap)
        header.setContentsMargins(12, 8, 12, 8)
        header.setSpacing(10)

        ttl = QLabel(title)
        ttl_color = "#1e7dc5" if "蓝方" in title else "#c32116"
        ttl.setStyleSheet(f"font-size: 16px; font-weight: 900; color: {ttl_color};")
        header.addWidget(ttl)

        try:
            k = int(totals.get("kills") or 0)
            d = int(totals.get("deaths") or 0)
            a = int(totals.get("assists") or 0)
            g = int(totals.get("gold") or 0)
            dm = int(totals.get("dmg") or 0)
            s = f"{k}/{d}/{a}  金币 {g}  伤害 {dm}"
        except Exception:
            s = ""

        sub = QLabel(s)
        sub.setStyleSheet("color: #394b58; font-size: 11px; font-weight: 700;")
        header.addStretch()
        header.addWidget(sub)

        cols = QHBoxLayout()
        cols.setContentsMargins(0, 0, 0, 0)
        cols.setSpacing(10)

        def _col(text: str, w: int) -> QLabel:
            lab = QLabel(text)
            lab.setFixedWidth(w)
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lab.setStyleSheet("color: rgba(15,23,32,0.44); font-size: 10px; font-weight: 900; letter-spacing: 0.7px;")
            return lab

        cols.addSpacing(516)
        cols.addWidget(_col("KDA", 90))
        cols.addWidget(_col("CS", 58))
        cols.addWidget(_col("GOLD", 74))
        cols.addWidget(_col("DMG", 74))

        lay.addWidget(header_wrap)
        body = QWidget()
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(10, 0, 10, 0)
        body_lay.setSpacing(6)

        body_lay.addLayout(cols)
        lay.addWidget(body)

        me_key = self._me_name.strip().lower()
        me_base = me_key.split("#")[0] if me_key else ""

        for pp in parts:
            row = _ParticipantRow()
            row.set_participant(pp)
            name = str(pp.get("summoner_name") or "").strip().lower()
            name_base = name.split("#")[0] if name else ""
            is_me = (me_key and name == me_key) or (me_base and name_base == me_base)
            try:
                tid = int(pp.get("team_id") or 0)
            except Exception:
                tid = 0
            is_ally = bool(me_team_id and tid == me_team_id)
            row.set_context(is_me=bool(is_me), is_ally=is_ally)
            if is_me:
                row.set_highlight(True)
            body_lay.addWidget(row)

        self.detail_lay.addWidget(panel)

    def on_result(self, payload: Dict[str, Any]) -> None:
        try:
            gid = int(payload.get("gameId") or 0)
        except Exception:
            gid = 0
        if gid != int(self._selected_game_id or 0):
            return

        ok = bool(payload.get("ok"))
        msg = str(payload.get("message") or "")
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}

        while self.detail_lay.count():
            it = self.detail_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)

        if not ok:
            lab = QLabel(f"获取失败: {msg}")
            lab.setStyleSheet("color: #c0392b; font-size: 12px; padding: 8px 2px;")
            self.detail_lay.addWidget(lab)
            self.detail_lay.addStretch()
            return

        parts = data.get("participants") if isinstance(data.get("participants"), list) else []
        teams = data.get("teams") if isinstance(data.get("teams"), dict) else {}

        win_team_id = int(data.get("win_team_id") or 0)
        me_team_id = int(data.get("me_team_id") or 0)
        if not win_team_id:
            for pp in parts:
                if isinstance(pp, dict) and pp.get("win"):
                    try:
                        win_team_id = int(pp.get("team_id") or 0)
                    except Exception:
                        win_team_id = 0
                    if win_team_id:
                        break

        def _t_tot(tid: int) -> Dict[str, Any]:
            t = teams.get(tid)
            if isinstance(t, dict):
                return t
            t2 = teams.get(str(tid))
            if isinstance(t2, dict):
                return t2
            return {}

        blue_parts: List[Dict[str, Any]] = []
        red_parts: List[Dict[str, Any]] = []
        for pp in parts:
            if not isinstance(pp, dict):
                continue
            try:
                tid = int(pp.get("team_id") or 0)
            except Exception:
                tid = 0
            if tid == 100:
                blue_parts.append(pp)
            elif tid == 200:
                red_parts.append(pp)
            else:
                # Unknown team id fallback: keep it with red block to avoid dropping rows.
                red_parts.append(pp)

        try:
            blue_parts.sort(key=lambda x: int(x.get("dmg") or 0), reverse=True)
            red_parts.sort(key=lambda x: int(x.get("dmg") or 0), reverse=True)
        except Exception:
            pass

        dur = _fmt_dur(int(data.get("duration_s") or 0))
        q = str(data.get("queue") or "未知模式")
        tm = str(data.get("time") or "")
        self.h_sub.setText(f"{q}  {tm}  时长 {dur}  游戏ID: {gid}")

        blue_is_win = bool(win_team_id == 100)
        red_is_win = bool(win_team_id == 200)

        if me_team_id == 100:
            title_blue = "蓝方（我方）"
            title_red = "红方（敌方）"
        elif me_team_id == 200:
            title_blue = "蓝方（敌方）"
            title_red = "红方（我方）"
        else:
            title_blue = "蓝方"
            title_red = "红方"

        if blue_is_win:
            title_blue += " · 胜"
            title_red += " · 负"
        elif red_is_win:
            title_blue += " · 负"
            title_red += " · 胜"

        self._render_team_block(
            title=title_blue,
            tint="rgba(52, 152, 219, 0.18)",
            parts=blue_parts,
            totals=_t_tot(100),
            me_team_id=me_team_id,
        )
        self._render_team_block(
            title=title_red,
            tint="rgba(231, 76, 60, 0.14)",
            parts=red_parts,
            totals=_t_tot(200),
            me_team_id=me_team_id,
        )

        self.detail_lay.addStretch()



















