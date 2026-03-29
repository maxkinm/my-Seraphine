from __future__ import annotations

from typing import List, Optional

from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ui.image_utils import set_label_pixmap
from ui.theme import apply_shadow, surface_bg


class NavButton(QPushButton):
    def __init__(
        self,
        text: str,
        icon_text: str = "",
        parent: Optional[QWidget] = None,
        *,
        icon: Optional[QIcon] = None,
        icon_size: int = 20,
    ):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._icon_label = QLabel(icon_text)
        self._icon_label.setFixedSize(26, 26)
        self._icon_label.setScaledContents(True)
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label = QLabel(text)
        self._label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)

        self._lay = QHBoxLayout(self)
        self.setMinimumHeight(44)
        self._lay.setContentsMargins(10, 8, 10, 8)
        self._lay.setSpacing(10)
        self._lay.addWidget(self._icon_label)
        self._lay.addWidget(self._label)
        self._lay.addStretch()

        self.setStyleSheet(
            """
            QPushButton {
                border: 1px solid transparent;
                text-align: left;
                background: rgba(255, 255, 255, 0.08);
                border-radius: 12px;
            }
            QPushButton:hover {
                background: rgba(38, 149, 255, 0.11);
                border: 1px solid rgba(38, 149, 255, 0.20);
            }
            QPushButton:checked {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(38,149,255,0.19), stop:1 rgba(10,167,178,0.16));
                border: 1px solid rgba(38, 149, 255, 0.32);
            }
            QLabel { color: #163042; font-size: 13px; font-weight: 600; }
            """
        )

        if icon is not None:
            pm = icon.pixmap(QSize(self._icon_label.width(), self._icon_label.height()))
            if not pm.isNull():
                self._icon_label.setText("")
                self._icon_label.setPixmap(pm)

    def set_compact(self, compact: bool) -> None:
        self._label.setVisible(not compact)
        if compact:
            self._lay.setContentsMargins(0, 8, 0, 8)
            self._lay.setSpacing(0)
        else:
            self._lay.setContentsMargins(10, 8, 10, 8)
            self._lay.setSpacing(10)


class PlayerCard(QFrame):
    clicked = pyqtSignal(dict)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("PlayerCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_shadow(self, blur=26, dy=10, alpha=18)
        self.setStyleSheet(
            f"""
            QFrame#PlayerCard {{
                background: {surface_bg()};
                border: 1px solid rgba(15, 23, 32, 0.04);
                border-radius: 14px;
            }}
            QFrame#PlayerCard:hover {{
                border: 1px solid rgba(10, 167, 178, 0.20);
                background: {surface_bg(tint='rgba(10, 167, 178, 0.04)')};
            }}
            """
        )
        self.avatar = QLabel("")
        self.avatar.setFixedSize(44, 44)
        self.avatar.setStyleSheet("background: #eef3f7; border-radius: 22px;")
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._name = QLabel("等待玩家...")
        self._name.setStyleSheet("color: #0f1720; font-weight: 700; font-size: 14px;")
        self._rank = QLabel("段位: -")
        self._rank.setStyleSheet("color: #5b6b76; font-size: 12px;")
        self._wr = QLabel("近两月排位胜率: -")
        self._wr.setStyleSheet("color: #5b6b76; font-size: 12px;")

        left = QHBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(12)

        info = QVBoxLayout()
        info.setContentsMargins(0, 0, 0, 0)
        info.setSpacing(4)
        info.addWidget(self._name)
        info.addWidget(self._rank)
        info.addWidget(self._wr)

        left.addWidget(self.avatar)
        left.addLayout(info)
        left.addStretch()

        self._champ_row = QHBoxLayout()
        self._champ_row.setContentsMargins(0, 0, 0, 0)
        self._champ_row.setSpacing(6)
        self._champ_icons: List[QLabel] = []
        for _ in range(5):
            lab = QLabel("")
            lab.setFixedSize(24, 24)
            lab.setStyleSheet("background: #eef3f7; border-radius: 6px;")
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._champ_icons.append(lab)
            self._champ_row.addWidget(lab)
        self._champ_row.addStretch()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        lay.addLayout(left)
        lay.addLayout(self._champ_row)

        self.data = None

    def mousePressEvent(self, e):
        try:
            if e and e.button() == Qt.MouseButton.LeftButton and isinstance(self.data, dict):
                self.clicked.emit(self.data)
        except Exception:
            pass
        return super().mousePressEvent(e)

    def set_player(self, data: Optional[dict]) -> None:
        self.data = data
        if not data:
            self.avatar.setPixmap(QPixmap())
            self._name.setText("等待玩家...")
            self._rank.setText("段位: -")
            self._wr.setText("近两月排位胜率: -")
            for lab in self._champ_icons:
                lab.setPixmap(QPixmap())
            return

        self._name.setText(str(data.get("name", "召唤师")))
        self._rank.setText(f"段位: {data.get('rank', '未知')}")
        self._wr.setText(
            f"近两月排位胜率: {data.get('wr', '0%')} ({data.get('wins', 0)}胜/{data.get('losses', 0)}负)"
        )

        set_label_pixmap(
            self.avatar,
            path=str(data.get("profile_icon_path") or ""),
            size=44,
            rounded=True,
            radius=22,
        )

        icons: List[str] = data.get("top_champion_icons") or []
        for i, lab in enumerate(self._champ_icons):
            set_label_pixmap(
                lab,
                path=icons[i] if i < len(icons) else "",
                size=24,
                rounded=True,
                radius=6,
            )


class MatchCard(QFrame):
    clicked = pyqtSignal(dict)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("MatchCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.data = None

        apply_shadow(self, blur=26, dy=10, alpha=18)
        self.setStyleSheet(
            f"""
            QFrame#MatchCard {{
                background: {surface_bg()};
                border: 1px solid rgba(15, 23, 32, 0.04);
                border-radius: 14px;
            }}
            QFrame#MatchCard:hover {{
                border: 1px solid rgba(10, 167, 178, 0.22);
                background: {surface_bg(tint='rgba(10, 167, 178, 0.05)')};
            }}
            """
        )
        self.champ_icon = QLabel("")
        self.champ_icon.setFixedSize(42, 42)
        self.champ_icon.setStyleSheet("background: #eef3f7; border-radius: 10px;")
        self.champ_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.title = QLabel("-")
        self.title.setStyleSheet("color: #0f1720; font-weight: 700; font-size: 13px;")
        self.sub = QLabel("-")
        self.sub.setStyleSheet("color: #5b6b76; font-size: 12px;")

        self.kda = QLabel("-")
        self.kda.setStyleSheet("color: #5b6b76; font-size: 12px;")

        self.result = QLabel("-")
        self.result.setFixedWidth(44)
        self.result.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.result.setStyleSheet(
            "background: #eef3f7; border-radius: 10px; color: #0f1720; font-weight: 800;"
        )

        mid = QVBoxLayout()
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(3)
        mid.addWidget(self.title)
        mid.addWidget(self.sub)

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(12)
        row.addWidget(self.champ_icon)
        row.addLayout(mid)
        row.addStretch()
        row.addWidget(self.kda)
        row.addWidget(self.result)

    def mousePressEvent(self, e):
        try:
            if e and e.button() == Qt.MouseButton.LeftButton and isinstance(self.data, dict):
                self.clicked.emit(self.data)
        except Exception:
            pass
        return super().mousePressEvent(e)

    def set_match(self, data: Optional[dict]) -> None:
        self.data = data
        if not data:
            self.champ_icon.setPixmap(QPixmap())
            self.title.setText("-")
            self.sub.setText("-")
            self.kda.setText("-")
            self.result.setText("-")
            self.result.setStyleSheet(
                "background: #eef3f7; border-radius: 10px; color: #0f1720; font-weight: 800;"
            )
            return

        champ_name = str(data.get("champion_name") or "未知英雄")
        queue = str(data.get("queue") or "未知模式")
        when = str(data.get("time") or "")
        self.title.setText(champ_name)
        self.sub.setText(" ".join([x for x in (queue, when) if x]))
        self.kda.setText(str(data.get("kda") or "-"))

        win = bool(data.get("win"))
        self.result.setText("胜" if win else "负")
        self.result.setStyleSheet(
            (
                "background: rgba(52, 152, 219, 0.18); border-radius: 10px; color: #0f1720; font-weight: 900;"
                if win
                else "background: rgba(231, 76, 60, 0.16); border-radius: 10px; color: #0f1720; font-weight: 900;"
            )
        )

        set_label_pixmap(
            self.champ_icon,
            path=str(data.get("champion_icon_path") or ""),
            size=42,
            rounded=True,
            radius=10,
        )


