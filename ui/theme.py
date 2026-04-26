from __future__ import annotations

from typing import Optional

from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QGraphicsDropShadowEffect, QWidget


class LOLPalette:
    BG_DARK = "#010A13"
    BG_PANEL = "#091428"
    BG_PANEL_2 = "#0A1428"
    GOLD = "#C8AA6E"
    GOLD_HOVER = "#F0E6D2"
    TEXT_MAIN = "#F0E6D2"
    TEXT_DIM = "#A09B8C"
    ACCENT_BLUE = "#00CFBC"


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


def build_app_qss() -> str:
    return f"""
    QMainWindow {{
        background-color: {LOLPalette.BG_DARK};
        border: none;
    }}
    QFrame#WindowTitleBar {{
        background: rgba(9, 20, 40, 0.98);
        border-bottom: 1px solid rgba(200, 170, 110, 0.24);
    }}
    QLabel#WindowTitleText {{
        color: {LOLPalette.GOLD_HOVER};
        font-size: 14px;
        font-weight: 700;
    }}
    QPushButton#WinCtlButton {{
        background: transparent;
        border: none;
        color: {LOLPalette.TEXT_MAIN};
        min-width: 42px;
        max-width: 42px;
        min-height: 30px;
        max-height: 30px;
        font-size: 13px;
        font-weight: 700;
    }}
    QPushButton#WinCtlButton:hover {{
        background: rgba(200, 170, 110, 0.14);
    }}
    QPushButton#WinCloseButton {{
        background: transparent;
        border: none;
        color: {LOLPalette.TEXT_MAIN};
        min-width: 42px;
        max-width: 42px;
        min-height: 30px;
        max-height: 30px;
        font-size: 13px;
        font-weight: 700;
    }}
    QPushButton#WinCloseButton:hover {{
        background: rgba(210, 55, 55, 0.82);
    }}
    QLabel {{
        color: {LOLPalette.TEXT_MAIN};
        font-family: "Microsoft YaHei";
    }}
    QFrame#Sidebar {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {LOLPalette.BG_PANEL},
            stop:1 {LOLPalette.BG_PANEL_2});
        border-right: 1px solid rgba(200, 170, 110, 0.22);
    }}
    QFrame#Topbar {{
        background: transparent;
        border: none;
        border-radius: 0px;
    }}
    QStackedWidget {{
        background: rgba(9, 20, 40, 0.45);
        border-radius: 12px;
    }}
    QPushButton#PrimaryBtn {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 #1E3A5F, stop:1 #2D5A82);
        color: {LOLPalette.GOLD_HOVER};
        border: 1px solid rgba(200, 170, 110, 0.42);
        padding: 10px 14px;
        border-radius: 12px;
        font-weight: 700;
    }}
    QPushButton#PrimaryBtn:hover {{
        border: 1px solid rgba(240, 230, 210, 0.72);
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 #29527a, stop:1 #386B96);
    }}
    QPushButton {{
        background: rgba(9, 20, 40, 0.88);
        border: 1px solid rgba(200, 170, 110, 0.18);
        border-radius: 10px;
        padding: 7px 10px;
        color: {LOLPalette.TEXT_MAIN};
    }}
    QPushButton:hover {{
        border: 1px solid rgba(200, 170, 110, 0.48);
        background: rgba(20, 37, 60, 0.96);
    }}
    QLineEdit, QComboBox, QTextEdit {{
        background: rgba(9, 20, 40, 0.86);
        border: 1px solid rgba(200, 170, 110, 0.20);
        border-radius: 10px;
        padding: 7px 10px;
        color: {LOLPalette.TEXT_MAIN};
        selection-background-color: rgba(200, 170, 110, 0.26);
    }}
    QLineEdit:focus, QComboBox:focus, QTextEdit:focus {{
        border: 1px solid rgba(200, 170, 110, 0.52);
        background: rgba(9, 20, 40, 0.96);
    }}
    QCheckBox {{
        color: {LOLPalette.TEXT_MAIN};
        font-weight: 600;
    }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border: 1px solid rgba(200, 170, 110, 0.26);
        border-radius: 5px;
        background: rgba(9, 20, 40, 0.84);
    }}
    QCheckBox::indicator:checked {{
        border: 1px solid rgba(200, 170, 110, 0.70);
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 rgba(200, 170, 110, 0.96),
            stop:1 rgba(141, 114, 72, 0.96));
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 6px 2px 6px 2px;
    }}
    QScrollBar::handle:vertical {{
        background: rgba(200, 170, 110, 0.26);
        border-radius: 5px;
        min-height: 34px;
    }}
    QScrollBar::handle:vertical:hover {{ background: rgba(200, 170, 110, 0.48); }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 10px;
        margin: 2px 6px 2px 6px;
    }}
    QScrollBar::handle:horizontal {{
        background: rgba(200, 170, 110, 0.26);
        border-radius: 5px;
        min-width: 34px;
    }}
    QScrollBar::handle:horizontal:hover {{ background: rgba(200, 170, 110, 0.48); }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}
    """


def nav_button_qss() -> str:
    return f"""
    QPushButton {{
        border: 1px solid transparent;
        text-align: left;
        background: transparent;
        border-radius: 12px;
    }}
    QPushButton:hover {{
        background: rgba(200, 170, 110, 0.10);
        border: 1px solid rgba(200, 170, 110, 0.24);
    }}
    QPushButton:checked {{
        background: rgba(200, 170, 110, 0.16);
        border: 1px solid rgba(200, 170, 110, 0.42);
    }}
    QLabel {{
        color: {LOLPalette.TEXT_DIM};
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton:hover QLabel {{
        color: {LOLPalette.GOLD_HOVER};
    }}
    QPushButton:checked QLabel {{
        color: {LOLPalette.GOLD};
        font-weight: 700;
    }}
    """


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
