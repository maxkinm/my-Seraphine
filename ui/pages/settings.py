from __future__ import annotations

from typing import Callable

from PyQt6.QtWidgets import QCheckBox, QVBoxLayout, QWidget

from ui.pages.common import make_panel


class SettingsPage(QWidget):
    def __init__(self, *, auto_accept_checked: bool, on_auto_accept_changed: Callable[[int], None]):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(14)

        box = make_panel()
        b = QVBoxLayout(box)
        b.setContentsMargins(18, 16, 18, 16)
        b.setSpacing(10)

        self.cb_auto_accept = QCheckBox("自动接受对局")
        self.cb_auto_accept.setChecked(auto_accept_checked)
        self.cb_auto_accept.stateChanged.connect(on_auto_accept_changed)
        b.addWidget(self.cb_auto_accept)

        lay.addWidget(box)
        lay.addStretch()
