from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Dict, List

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from core.config import get_config
from ui.bus import ui_bus
from ui.components import NavButton
from ui.pages.home import HomePage
from ui.pages.profile import ProfilePage
from ui.pages.team import TeamPage
from ui.pages.match_detail import MatchDetailPage
from ui.pages.cosmetics import CosmeticsPage
from ui.pages.settings import SettingsPage


class SeraphineMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Seraphine")
        self.resize(1200, 760)

        self.setStyleSheet(
            """
            QMainWindow {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #f6fbff, stop:0.48 #eef6fb, stop:1 #e8f1f7);
            }
            QLabel { color: #1b2a33; font-family: "Microsoft YaHei"; }
            QFrame#Sidebar {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 rgba(247, 252, 255, 0.96),
                    stop:1 rgba(231, 242, 250, 0.92));
                border-right: 1px solid rgba(21, 58, 84, 0.10);
            }
            QFrame#Topbar {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(255,255,255,0.64),
                    stop:1 rgba(241,249,255,0.50));
                border: 1px solid rgba(21, 58, 84, 0.07);
                border-radius: 14px;
            }
            QStackedWidget {
                background: rgba(255, 255, 255, 0.10);
                border-radius: 12px;
            }
            QPushButton#PrimaryBtn {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #2896ff, stop:1 #0aa7b2);
                color: white;
                border: none;
                padding: 10px 14px;
                border-radius: 12px;
                font-weight: 700;
            }
            QPushButton#PrimaryBtn:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #177fe0, stop:1 #078f99);
            }
            QPushButton {
                background: rgba(255, 255, 255, 0.64);
                border: 1px solid rgba(15, 23, 32, 0.09);
                border-radius: 10px;
                padding: 7px 10px;
                color: #143040;
            }
            QPushButton:hover {
                border: 1px solid rgba(38, 149, 255, 0.25);
                background: rgba(238, 248, 255, 0.94);
            }
            QLineEdit, QComboBox, QTextEdit {
                background: rgba(255, 255, 255, 0.80);
                border: 1px solid rgba(15, 23, 32, 0.10);
                border-radius: 10px;
                padding: 7px 10px;
                color: #173245;
                selection-background-color: rgba(38, 149, 255, 0.24);
            }
            QLineEdit:focus, QComboBox:focus, QTextEdit:focus {
                border: 1px solid rgba(38, 149, 255, 0.40);
                background: rgba(255, 255, 255, 0.94);
            }
            QCheckBox { color: #143040; font-weight: 600; }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border: 1px solid rgba(15, 23, 32, 0.22);
                border-radius: 5px;
                background: rgba(255, 255, 255, 0.86);
            }
            QCheckBox::indicator:checked {
                border: 1px solid rgba(20, 124, 214, 0.50);
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 rgba(45, 146, 255, 0.95),
                    stop:1 rgba(12, 170, 186, 0.95));
            }

            /* Subtle, modern scrollbars (notably right-side scroll areas). */
            QScrollBar:vertical {
                background: transparent;
                width: 10px;
                margin: 6px 2px 6px 2px;
            }
            QScrollBar::handle:vertical {
                background: rgba(25, 74, 108, 0.26);
                border-radius: 5px;
                min-height: 34px;
            }
            QScrollBar::handle:vertical:hover { background: rgba(25, 74, 108, 0.40); }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

            QScrollBar:horizontal {
                background: transparent;
                height: 10px;
                margin: 2px 6px 2px 6px;
            }
            QScrollBar::handle:horizontal {
                background: rgba(25, 74, 108, 0.26);
                border-radius: 5px;
                min-width: 34px;
            }
            QScrollBar::handle:horizontal:hover { background: rgba(25, 74, 108, 0.40); }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }
            """
        )

        root = QWidget()
        self.setCentralWidget(root)
        root_lay = QHBoxLayout(root)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self._sidebar_width_expanded = 210
        self._sidebar_width_compact = 80
        self._sidebar_compact = True
        self.sidebar.setFixedWidth(self._sidebar_width_compact)

        sb_lay = QVBoxLayout(self.sidebar)
        sb_lay.setContentsMargins(10, 10, 10, 10)
        sb_lay.setSpacing(8)

        brand = QHBoxLayout()
        self.btn_toggle = QPushButton("≡")
        self.btn_toggle.setFixedSize(32, 32)
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.setStyleSheet(
            "QPushButton {"
            " border: 1px solid rgba(16, 63, 92, 0.14);"
            " border-radius: 9px;"
            " color: #173245;"
            " background: rgba(255,255,255,0.74);"
            " font-weight: 700;"
            "}"
            "QPushButton:hover { background: rgba(236,247,255,0.95); border: 1px solid rgba(38,149,255,0.28); }"
        )
        brand.addWidget(self.btn_toggle)

        brand_icon = QLabel("🎵")
        brand_icon.setFixedSize(24, 24)
        brand_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._brand_title = QLabel("Seraphine")
        self._brand_title.setStyleSheet("font-weight: 800; font-size: 15px; color: #0f1720;")
        brand.addWidget(brand_icon)
        brand.addWidget(self._brand_title)
        brand.addStretch()
        sb_lay.addLayout(brand)

        icons_dir = Path(__file__).resolve().parent.parent / "assets" / "icons"
        test_svg = icons_dir / "home.svg"
        self._svg_icon_supported = False
        if test_svg.exists():
            try:
                ico = QIcon(str(test_svg))
                self._svg_icon_supported = (not ico.isNull()) and (not ico.pixmap(18, 18).isNull())
            except Exception:
                self._svg_icon_supported = False

        def _icon(filename: str, fallback: QStyle.StandardPixmap) -> QIcon:
            p = icons_dir / filename
            if p.exists():
                ico = QIcon(str(p))
                if not ico.isNull() and not ico.pixmap(18, 18).isNull():
                    return ico
            return self.style().standardIcon(fallback)

        self.btn_home = NavButton("首页", "⌂", icon=_icon("home.svg", QStyle.StandardPixmap.SP_DirHomeIcon))
        self.btn_profile = NavButton("我的信息", "👤", icon=_icon("user.svg", QStyle.StandardPixmap.SP_FileIcon))
        self.btn_team = NavButton("选人队友", "🧠", icon=_icon("team.svg", QStyle.StandardPixmap.SP_ComputerIcon))
        self.btn_match_detail = NavButton("对局详情", "📊", icon=_icon("match.svg", QStyle.StandardPixmap.SP_FileDialogInfoView))
        self.btn_cosmetics = NavButton(
            "装扮",
            "✨",
            icon=_icon("cosmetics.svg", QStyle.StandardPixmap.SP_FileDialogContentsView),
        )
        self.btn_settings = NavButton(
            "设置",
            "⚙",
            icon=_icon("settings.svg", QStyle.StandardPixmap.SP_FileDialogDetailedView),
        )
        self._nav_buttons = (
            self.btn_home,
            self.btn_profile,
            self.btn_match_detail,
            self.btn_team,
            self.btn_cosmetics,
            self.btn_settings,
        )
        for b in self._nav_buttons:
            sb_lay.addWidget(b)

        sb_lay.addStretch()
        self._conn_dot = QLabel("●")
        self._conn_dot.setStyleSheet("color: #ff4d4d; font-size: 14px;")
        self._conn_txt = QLabel("等待客户端连接")
        self._conn_txt.setStyleSheet("color: #4a6372; font-size: 12px; font-weight: 600;")
        sb_lay.addWidget(self._conn_dot)
        sb_lay.addWidget(self._conn_txt)

        right = QWidget()
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(18, 14, 18, 18)
        right_lay.setSpacing(12)

        self.topbar = QFrame()
        self.topbar.setObjectName("Topbar")
        top_lay = QHBoxLayout(self.topbar)
        top_lay.setContentsMargins(6, 6, 6, 6)
        top_lay.setSpacing(10)

        self.btn_back = QPushButton("← 返回")
        self.btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_back.setStyleSheet(
            "QPushButton {"
            " padding: 6px 10px;"
            " border-radius: 10px;"
            " font-weight: 700;"
            " color: #163345;"
            " background: rgba(255,255,255,0.72);"
            " border: 1px solid rgba(15,23,32,0.10);"
            "}"
            "QPushButton:hover {"
            " background: rgba(236,247,255,0.95);"
            " border: 1px solid rgba(38,149,255,0.30);"
            "}"
        )
        self.btn_back.setVisible(False)
        top_lay.addWidget(self.btn_back)

        self.page_title = QLabel("首页")
        self.page_title.setStyleSheet("font-size: 22px; font-weight: 900; color: #102838;")
        top_lay.addWidget(self.page_title)
        top_lay.addStretch()

        self.cb_accept = QCheckBox("自动接受对局")
        self.cb_accept.setChecked(get_config().auto_accept)
        self.cb_accept.stateChanged.connect(self._on_auto_accept_changed)
        top_lay.addWidget(self.cb_accept)

        right_lay.addWidget(self.topbar)

        self.stack = QStackedWidget()
        right_lay.addWidget(self.stack)

        self.page_home = HomePage(
            on_launch_client=self.launch_client,
            on_client_path_changed=self._on_client_path_changed,
            svg_icon_supported=self._svg_icon_supported,
        )
        self.page_profile = ProfilePage()
        self.page_match_detail = MatchDetailPage()
        self.page_team = TeamPage()
        self.page_cosmetics = CosmeticsPage()
        self.page_settings = SettingsPage(
            auto_accept_checked=get_config().auto_accept,
            on_auto_accept_changed=self._on_auto_accept_changed,
        )
        self.settings_auto_accept = self.page_settings.cb_auto_accept

        for p in (
            self.page_home,
            self.page_profile,
            self.page_match_detail,
            self.page_team,
            self.page_cosmetics,
            self.page_settings,
        ):
            self.stack.addWidget(p)

        root_lay.addWidget(self.sidebar)
        root_lay.addWidget(right)

        self.btn_toggle.clicked.connect(self.toggle_sidebar)
        self.btn_home.clicked.connect(lambda: self._nav_to(0, "首页"))
        self.btn_profile.clicked.connect(lambda: self._nav_to(1, "我"))
        self.btn_match_detail.clicked.connect(lambda: self._nav_to(2, "对局详情"))
        self.btn_team.clicked.connect(lambda: self._nav_to(3, "对局"))
        self.btn_cosmetics.clicked.connect(lambda: self._nav_to(4, "装扮"))
        self.btn_settings.clicked.connect(lambda: self._nav_to(5, "设置"))
        self.btn_back.clicked.connect(self.go_back)
        self.btn_home.setChecked(True)

        ui_bus.status_signal.connect(self.set_online)
        ui_bus.teammate_data_signal.connect(self.update_team_stats)
        ui_bus.enemy_data_signal.connect(self.update_enemy_stats)
        ui_bus.profile_data_signal.connect(self.update_profile)
        ui_bus.open_match_detail_signal.connect(self.open_match_detail)

        self._apply_sidebar_mode()
        self._nav_history: List[int] = []
        self._is_back_nav = False
        self._update_back_button()

    def toggle_sidebar(self) -> None:
        self._sidebar_compact = not self._sidebar_compact
        self._apply_sidebar_mode()

    def _apply_sidebar_mode(self) -> None:
        compact = self._sidebar_compact
        self.sidebar.setFixedWidth(
            self._sidebar_width_compact if compact else self._sidebar_width_expanded
        )
        for b in self._nav_buttons:
            b.set_compact(compact)
        self._brand_title.setVisible(not compact)
        self._conn_txt.setVisible(not compact)

    def _nav_to(self, idx: int, title: str) -> None:
        current = int(self.stack.currentIndex())
        if (not self._is_back_nav) and current != int(idx):
            self._nav_history.append(current)
            if len(self._nav_history) > 32:
                self._nav_history = self._nav_history[-32:]

        self.stack.setCurrentIndex(idx)
        self.page_title.setText(title)
        for b in self._nav_buttons:
            b.setChecked(False)
        self._nav_buttons[idx].setChecked(True)
        self._update_back_button()

    def _page_title_for_index(self, idx: int) -> str:
        m = {
            0: "首页",
            1: "我",
            2: "对局详情",
            3: "对局",
            4: "装扮",
            5: "设置",
        }
        return m.get(int(idx), "首页")

    def _update_back_button(self) -> None:
        self.btn_back.setVisible(bool(self._nav_history))

    def go_back(self) -> None:
        if not self._nav_history:
            return
        target = int(self._nav_history.pop())
        self._is_back_nav = True
        try:
            self._nav_to(target, self._page_title_for_index(target))
        finally:
            self._is_back_nav = False
        self._update_back_button()

    def _on_auto_accept_changed(self, _state: int) -> None:
        sender = self.sender()
        if sender is self.settings_auto_accept:
            val = bool(self.settings_auto_accept.isChecked())
        else:
            val = bool(self.cb_accept.isChecked())

        cfg = get_config()
        cfg.auto_accept = val

        try:
            self.cb_accept.blockSignals(True)
            self.settings_auto_accept.blockSignals(True)
            self.cb_accept.setChecked(val)
            self.settings_auto_accept.setChecked(val)
        finally:
            self.cb_accept.blockSignals(False)
            self.settings_auto_accept.blockSignals(False)

        cfg.save()

    def _on_client_path_changed(self, text: str) -> None:
        cfg = get_config()
        cfg.set_selected_client_path(text)
        cfg.save()

    def launch_client(self, path: str) -> None:
        path = (path or "").strip()
        if not path:
            return
        try:
            subprocess.Popen([path], shell=False)
        except Exception:
            pass

    def is_auto_accept_enabled(self) -> bool:
        return self.cb_accept.isChecked()

    def update_team_stats(self, stats: List[Dict[str, Any]]) -> None:
        self.page_team.update_team_stats(stats)

    def update_enemy_stats(self, stats: List[Dict[str, Any]]) -> None:
        self.page_team.update_enemy_stats(stats)

    def update_profile(self, data: Dict[str, Any]) -> None:
        self.page_profile.update_profile(data)

    def open_match_detail(self, payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            return
        matches = payload.get("matches") if isinstance(payload.get("matches"), list) else []
        try:
            gid = int(payload.get("selectedGameId") or 0)
        except Exception:
            gid = 0
        puuid = str(payload.get("puuid") or "")
        try:
            sid = int(payload.get("summonerId") or 0)
        except Exception:
            sid = 0
        me_name = str(payload.get("meName") or "")

        try:
            self.page_match_detail.open_context(
                matches=matches,
                selected_game_id=gid,
                puuid=puuid,
                summoner_id=sid,
                me_name=me_name,
            )
        except Exception:
            pass

        self._nav_to(2, "对局详情")

    def set_online(self, is_on: bool) -> None:
        self._conn_dot.setStyleSheet(
            f"color: {'#00b894' if is_on else '#ff4d4d'}; font-size: 14px;"
        )
        self._conn_txt.setText("已连接客户端" if is_on else "等待客户端连接")
        self.page_home.set_connected(is_on)









