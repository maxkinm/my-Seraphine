from __future__ import annotations

from typing import Optional

from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QGraphicsDropShadowEffect, QWidget


def apply_shadow(w: QWidget, *, blur: int = 28, dy: int = 10, alpha: int = 26) -> None:
    # Qt stylesheets don't support box-shadow; use a drop-shadow effect for cards.
    try:
        eff = QGraphicsDropShadowEffect(w)
        eff.setBlurRadius(float(blur))
        eff.setOffset(0.0, float(dy))
        eff.setColor(QColor(15, 23, 32, int(alpha)))
        w.setGraphicsEffect(eff)
    except Exception:
        pass


def surface_bg(*, tint: Optional[str] = None) -> str:
    """Return a premium-looking surface background.

    `tint` should be a QSS color string, e.g. 'rgba(46, 204, 113, 0.16)'.
    """
    if tint:
        # Slightly angled tint for "win/lose" panels etc.
        return (
            "qlineargradient(x1:0, y1:0, x2:1, y2:1, "
            "stop:0 rgba(255,255,255,0.94), "
            "stop:0.55 rgba(255,255,255,0.84), "
            f"stop:1 {tint})"
        )

    return (
        "qlineargradient(x1:0, y1:0, x2:1, y2:1, "
        "stop:0 rgba(255,255,255,0.98), "
        "stop:0.52 rgba(251,254,255,0.92), "
        "stop:1 rgba(245,250,255,0.84))"
    )


def card_frame_qss(*, radius: int = 16, bg: Optional[str] = None, border_alpha: float = 0.06) -> str:
    background = bg or surface_bg()
    return (
        "QFrame {"
        f" background: {background};"
        f" border: 1px solid rgba(15, 23, 32, {border_alpha});"
        f" border-radius: {int(radius)}px;"
        "}"
    )
