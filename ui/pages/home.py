from __future__ import annotations

from typing import Callable

from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core.config import get_config
from ui.pages.common import make_panel


class HomePage(QWidget):
    def __init__(
        self,
        *,
        on_launch_client: Callable[[str], None],
        on_client_path_changed: Callable[[str], None],
        svg_icon_supported: bool,
    ):
        super().__init__()
        self._on_launch_client = on_launch_client
        self._on_client_path_changed = on_client_path_changed

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(14)

        hero = make_panel()
        hero_lay = QVBoxLayout(hero)
        hero_lay.setContentsMargins(22, 22, 22, 22)
        hero_lay.setSpacing(12)

        self.home_title = QLabel("等待客户端连接中")
        self.home_title.setStyleSheet("font-size: 34px; font-weight: 900; color: #0f1720;")
        self.home_sub = QLabel("启动英雄联盟客户端后，Seraphine 会自动连接 LCU 本地接口。")
        if not svg_icon_supported:
            self.home_sub.setText(
                self.home_sub.text()
                + "\n提示：检测到 Qt SVG 渲染插件缺失，侧边栏图标已回退。安装 PyQt6-Qt6 后可启用 SVG 图标。"
            )
        self.home_sub.setStyleSheet("font-size: 13px; color: #5b6b76;")
        hero_lay.addWidget(self.home_title)
        hero_lay.addWidget(self.home_sub)

        row = QHBoxLayout()
        self.btn_launch = QPushButton("启动客户端")
        self.btn_launch.setObjectName("PrimaryBtn")
        self.btn_launch.clicked.connect(self._handle_launch)
        row.addWidget(self.btn_launch)
        row.addStretch()
        hero_lay.addLayout(row)

        path_row = QHBoxLayout()
        path_row.addWidget(QLabel("客户端路径:"))
        self.client_path = QComboBox()
        self.client_path.setEditable(True)
        self.client_path.setMinimumWidth(520)
        cfg = get_config()
        for p in cfg.client_paths:
            self.client_path.addItem(p)
        if cfg.selected_client_path:
            self.client_path.setCurrentText(cfg.selected_client_path)
        self.client_path.currentTextChanged.connect(self._on_client_path_changed)
        path_row.addWidget(self.client_path)
        path_row.addStretch()
        hero_lay.addLayout(path_row)

        lay.addWidget(hero)
        lay.addStretch()

    def _handle_launch(self) -> None:
        path = self.client_path.currentText().strip()
        if not path:
            return
        self._on_launch_client(path)

    def set_connected(self, is_on: bool) -> None:
        self.home_title.setText("已连接客户端" if is_on else "等待客户端连接中")
        self.home_sub.setText(
            "可以切到“选人队友”查看队友信息。"
            if is_on
            else "启动英雄联盟客户端后，Seraphine 会自动连接 LCU 本地接口。"
        )
