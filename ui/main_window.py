from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Dict, List

from PyQt6.QtCore import QEvent, QPoint, Qt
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
from core.version import APP_NAME, APP_VERSION
from ui.bus import ui_bus
from ui.components import NavButton
from ui.pages.home import HomePage
from ui.pages.profile import ProfilePage
from ui.pages.team import TeamPage
from ui.pages.match_detail import MatchDetailPage
from ui.pages.cosmetics import CosmeticsPage
from ui.pages.settings import SettingsPage
from ui.theme import LOLPalette, build_app_qss


class WindowTitleBar(QFrame):
    def __init__(self, owner: "SeraphineMainWindow"):
        super().__init__(owner)
        self._owner = owner
        self._drag_pos: QPoint | None = None
        self.setObjectName("WindowTitleBar")
        self.setFixedHeight(38)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 4, 4, 4)
        lay.setSpacing(6)

        self._icon = QLabel("🎵")
        self._icon.setFixedSize(20, 20)
        self._icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        try:
            icons_dir = Path(__file__).resolve().parent.parent / "assets" / "icons"
            avatar_path = icons_dir / "seraphine_round_256.png"
            if avatar_path.exists():
                pm = QIcon(str(avatar_path)).pixmap(20, 20)
                if not pm.isNull():
                    self._icon.setText("")
                    self._icon.setPixmap(pm)
        except Exception:
            pass
        lay.addWidget(self._icon)

        self._title = QLabel(f"{APP_NAME} v{APP_VERSION}")
        self._title.setObjectName("WindowTitleText")
        lay.addWidget(self._title)
        lay.addStretch()

        self.btn_min = QPushButton("—")
        self.btn_min.setObjectName("WinCtlButton")
        self.btn_min.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_min.clicked.connect(self._owner.showMinimized)
        lay.addWidget(self.btn_min)

        self.btn_max = QPushButton("□")
        self.btn_max.setObjectName("WinCtlButton")
        self.btn_max.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_max.clicked.connect(self._toggle_max_restore)
        lay.addWidget(self.btn_max)

        self.btn_close = QPushButton("✕")
        self.btn_close.setObjectName("WinCloseButton")
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.clicked.connect(self._owner.close)
        lay.addWidget(self.btn_close)

    def _toggle_max_restore(self) -> None:
        if self._owner.isMaximized():
            self._owner.showNormal()
            self.btn_max.setText("□")
        else:
            self._owner.showMaximized()
            self.btn_max.setText("❐")

    def sync_max_button(self) -> None:
        self.btn_max.setText("❐" if self._owner.isMaximized() else "□")

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self._owner.frameGeometry().topLeft()
        return super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.MouseButton.LeftButton):
            if self._owner.isMaximized():
                return super().mouseMoveEvent(e)
            self._owner.move(e.globalPosition().toPoint() - self._drag_pos)
        return super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None
        return super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._toggle_max_restore()
        return super().mouseDoubleClickEvent(e)


class SeraphineMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.resize(1200, 760)

        self.setStyleSheet(build_app_qss())

        root = QWidget()
        self.setCentralWidget(root)
        root_lay = QVBoxLayout(root)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        self.window_title_bar = WindowTitleBar(self)
        root_lay.addWidget(self.window_title_bar)

        body = QWidget()
        root_lay.addWidget(body)

        body_lay = QHBoxLayout(body)
        body_lay.setContentsMargins(0, 0, 0, 0)
        body_lay.setSpacing(0)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self._sidebar_width_expanded = 210
        self._sidebar_width_compact = 80
        self._sidebar_compact = True
        self.sidebar.setFixedWidth(self._sidebar_width_compact)

        sb_lay = QVBoxLayout(self.sidebar)
        sb_lay.setContentsMargins(10, 10, 10, 10)
        sb_lay.setSpacing(8)
        icons_dir = Path(__file__).resolve().parent.parent / "assets" / "icons"

        brand = QHBoxLayout()
        self.btn_toggle = QPushButton("≡")
        self.btn_toggle.setFixedSize(32, 32)
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.setStyleSheet(
            "QPushButton {"
            " border: 1px solid rgba(200, 170, 110, 0.34);"
            " border-radius: 9px;"
            f" color: {LOLPalette.GOLD_HOVER};"
            " background: rgba(9,20,40,0.88);"
            " font-weight: 700;"
            "}"
            "QPushButton:hover { background: rgba(20,37,60,0.96); border: 1px solid rgba(240,230,210,0.65); }"
        )
        brand.addWidget(self.btn_toggle)
        self._brand_title = QLabel(f"{APP_NAME} v{APP_VERSION}")
        self._brand_title.setStyleSheet(
            f"font-weight: 800; font-size: 15px; color: {LOLPalette.GOLD_HOVER};"
        )
        brand.addWidget(self._brand_title)
        brand.addStretch()
        sb_lay.addLayout(brand)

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
        self._conn_txt.setStyleSheet(
            f"color: {LOLPalette.TEXT_DIM}; font-size: 12px; font-weight: 600;"
        )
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
            f" color: {LOLPalette.GOLD_HOVER};"
            " background: rgba(9,20,40,0.88);"
            " border: 1px solid rgba(200,170,110,0.32);"
            "}"
            "QPushButton:hover {"
            " background: rgba(20,37,60,0.96);"
            " border: 1px solid rgba(240,230,210,0.65);"
            "}"
        )
        self.btn_back.setVisible(False)
        top_lay.addWidget(self.btn_back)

        self.page_title = QLabel("首页")
        self.page_title.setStyleSheet(
            f"font-size: 22px; font-weight: 900; color: {LOLPalette.GOLD_HOVER};"
        )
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

        body_lay.addWidget(self.sidebar)
        body_lay.addWidget(right)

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

    def changeEvent(self, e) -> None:
        try:
            if e.type() == QEvent.Type.WindowStateChange:
                self.window_title_bar.sync_max_button()
        except Exception:
            pass
        return super().changeEvent(e)









