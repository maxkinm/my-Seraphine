from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import QLabel


def _load_pixmap(path: str) -> QPixmap:
    p = Path(path)
    if not path or not p.exists():
        return QPixmap()
    return QPixmap(str(p))


def _cover_scale(src: QPixmap, size: int) -> QPixmap:
    if src.isNull():
        return QPixmap()
    return src.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )


def set_label_pixmap(
    label: QLabel,
    *,
    path: str,
    size: int,
    rounded: bool = False,
    radius: Optional[int] = None,
) -> None:
    pm = _load_pixmap(path)
    if pm.isNull():
        label.setPixmap(QPixmap())
        return

    scaled = _cover_scale(pm, size)
    if scaled.isNull():
        label.setPixmap(QPixmap())
        return

    if not rounded:
        label.setPixmap(scaled)
        return

    r = int(radius) if isinstance(radius, int) else (size // 2)
    out = QPixmap(size, size)
    out.fill(Qt.GlobalColor.transparent)

    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    path_obj = QPainterPath()
    path_obj.addRoundedRect(0, 0, size, size, r, r)
    painter.setClipPath(path_obj)
    painter.drawPixmap(0, 0, scaled)
    painter.end()

    label.setPixmap(out)
