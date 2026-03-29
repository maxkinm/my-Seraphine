from __future__ import annotations

import re
from typing import Any, Dict

from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ui.bus import ui_bus
from ui.pages.common import make_panel


_DIGITS_RE = re.compile(r"(\d+)")


def _combo_to_int(cb: QComboBox) -> int:
    try:
        v = cb.currentData()
        if isinstance(v, int) and v > 0:
            return v
    except Exception:
        pass

    t = (cb.currentText() or "").strip()
    m = _DIGITS_RE.findall(t)
    if not m:
        return 0
    try:
        return int(m[-1])
    except Exception:
        return 0


def _select_by_id(cb: QComboBox, iid: Any) -> None:
    try:
        target = int(iid)
    except Exception:
        return
    if target <= 0:
        return

    idx = cb.findData(target)
    if idx >= 0:
        cb.setCurrentIndex(idx)
    else:
        cb.setEditText(str(target))


def _fill_options(cb: QComboBox, items: list[dict], *, placeholder: str) -> None:
    cb.blockSignals(True)
    try:
        cur = cb.currentData() if cb.currentIndex() >= 0 else None
        cb.clear()
        cb.addItem("（不修改）", 0)
        for it in items:
            iid = it.get("id")
            name = (it.get("name") or "").strip()
            if not iid:
                continue
            label = f"{name} ({iid})" if name and name != str(iid) else str(iid)
            cb.addItem(label, int(iid))

        if isinstance(cur, int) and cur > 0:
            _select_by_id(cb, cur)
        if cb.isEditable() and cb.lineEdit():
            cb.lineEdit().setPlaceholderText(placeholder)
    finally:
        cb.blockSignals(False)


class CosmeticsPage(QWidget):
    def __init__(self):
        super().__init__()

        self._options_loaded = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(14)

        box = make_panel()
        b = QVBoxLayout(box)
        b.setContentsMargins(18, 16, 18, 16)
        b.setSpacing(12)

        title = QLabel("生涯装扮")
        title.setStyleSheet("font-size: 18px; font-weight: 900; color: #0f1720;")
        desc = QLabel(
            "用于修改客户端生涯/资料展示的部分装扮（接口依客户端版本而异）。\n"
            "提示：只对你拥有的装扮生效，且可能会被客户端自动回滚。\n"
            "如果下拉为空：看下方[下拉探测]，把 404/403 的接口返回截图给我，我会按你客户端版本固化可用接口。"
        )
        desc.setStyleSheet("color: #5b6b76; font-size: 12px;")

        form_box = QFrame()
        form_box.setStyleSheet(
            "QFrame { background: #f7fafc; border: 1px solid #e6edf2; border-radius: 14px; }"
        )
        form = QFormLayout(form_box)
        form.setContentsMargins(14, 12, 14, 12)
        form.setSpacing(10)

        def _mk_combo(ph: str) -> QComboBox:
            cb = QComboBox()
            cb.setEditable(True)
            cb.setMaxVisibleItems(18)
            cb.setMinimumWidth(420)
            if cb.lineEdit():
                cb.lineEdit().setPlaceholderText(ph)
            cb.addItem("（不修改）", 0)
            return cb

        self.cb_icon = _mk_combo("选择或输入头像ID")
        self.cb_banner = _mk_combo("选择或输入旗帜ID")
        self.cb_crest = _mk_combo("选择或输入徽章ID")
        self.cb_title = _mk_combo("选择或输入称号ID")
        self.cb_background = _mk_combo("选择或输入背景ID（字段兼容性不保证）")

        form.addRow("头像 (profileIconId)", self.cb_icon)
        form.addRow("旗帜 (bannerId)", self.cb_banner)
        form.addRow("徽章 (crestId)", self.cb_crest)
        form.addRow("称号 (titleId)", self.cb_title)
        form.addRow("背景 (background)", self.cb_background)

        btn_row = QHBoxLayout()
        self.btn_refresh = QPushButton("刷新当前")
        self.btn_apply = QPushButton("应用")
        self.btn_apply.setObjectName("PrimaryBtn")
        btn_row.addWidget(self.btn_refresh)
        btn_row.addWidget(self.btn_apply)
        btn_row.addStretch()

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setStyleSheet(
            "QTextEdit { background: #0f1720; color: #dbe7ef; border-radius: 12px; padding: 10px; }"
        )
        self.log.setMinimumHeight(200)

        b.addWidget(title)
        b.addWidget(desc)
        b.addWidget(form_box)
        b.addLayout(btn_row)
        b.addWidget(QLabel("调试输出"))
        b.addWidget(self.log)

        lay.addWidget(box)
        lay.addStretch()

        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_apply.clicked.connect(self.apply)

        ui_bus.cosmetics_result_signal.connect(self.on_result)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        if not self._options_loaded:
            self.refresh()

    def refresh(self) -> None:
        ui_bus.cosmetics_action_signal.emit({"action": "refresh", "withOptions": True})

    def apply(self) -> None:
        payload: Dict[str, Any] = {
            "action": "apply",
            "profileIconId": _combo_to_int(self.cb_icon),
            "bannerId": _combo_to_int(self.cb_banner),
            "crestId": _combo_to_int(self.cb_crest),
            "titleId": _combo_to_int(self.cb_title),
            "backgroundId": _combo_to_int(self.cb_background),
        }
        ui_bus.cosmetics_action_signal.emit(payload)

    def _apply_options(self, options: Dict[str, Any]) -> None:
        if not isinstance(options, dict):
            return

        icons = options.get("icons") or []
        banners = options.get("banners") or []
        crests = options.get("crests") or []
        titles = options.get("titles") or []
        bgs = options.get("backgrounds") or []

        if isinstance(icons, list):
            _fill_options(self.cb_icon, icons, placeholder="选择或输入头像ID")
        if isinstance(banners, list):
            _fill_options(self.cb_banner, banners, placeholder="选择或输入旗帜ID")
        if isinstance(crests, list):
            _fill_options(self.cb_crest, crests, placeholder="选择或输入徽章ID")
        if isinstance(titles, list):
            _fill_options(self.cb_title, titles, placeholder="选择或输入称号ID")
        if isinstance(bgs, list):
            _fill_options(self.cb_background, bgs, placeholder="选择或输入背景ID")

        if any(len(x) for x in (icons, banners, crests, titles, bgs)):
            self._options_loaded = True

    def on_result(self, data: Dict[str, Any]) -> None:
        msg = data.get("message") or ""
        self.log.append(msg)

        details = data.get("details") or []
        for d in details:
            self.log.append(f"- {d.get('method','')} {d.get('path','')} -> {d.get('status','')}")
        self.log.append("")

        probes = data.get("probes") or []
        if isinstance(probes, list) and probes:
            self.log.append("[下拉探测]")
            for pr in probes[:80]:
                self.log.append(
                    f"- {pr.get('method','')} {pr.get('path','')} -> {pr.get('status','')} ({pr.get('shape','')})"
                )
            self.log.append("")

        options = data.get("options")
        if isinstance(options, dict) and options:
            try:
                cnt_icons = len(options.get("icons") or [])
                cnt_banners = len(options.get("banners") or [])
                cnt_crests = len(options.get("crests") or [])
                cnt_titles = len(options.get("titles") or [])
                cnt_bgs = len(options.get("backgrounds") or [])
                if any((cnt_icons, cnt_banners, cnt_crests, cnt_titles, cnt_bgs)):
                    self.log.append(
                        f"[下拉数量] 头像{cnt_icons} 旗帜{cnt_banners} 徽章{cnt_crests} 称号{cnt_titles} 背景{cnt_bgs}"
                    )
                    self.log.append("")
            except Exception:
                pass
            self._apply_options(options)

        state = data.get("state")
        if isinstance(state, dict):
            if "profileIconId" in state:
                _select_by_id(self.cb_icon, state.get("profileIconId"))

            reg = state.get("regalia")
            if isinstance(reg, dict):
                _select_by_id(self.cb_banner, reg.get("bannerId"))
                _select_by_id(self.cb_crest, reg.get("crestId"))
                _select_by_id(self.cb_title, reg.get("titleId"))

