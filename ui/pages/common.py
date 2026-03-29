from __future__ import annotations

from typing import Optional

from PyQt6.QtWidgets import QFrame

from ui.theme import apply_shadow, card_frame_qss, surface_bg


def make_panel(*, radius: int = 16, tint: Optional[str] = None, shadow: bool = True) -> QFrame:
    box = QFrame()
    box.setStyleSheet(card_frame_qss(radius=radius, bg=surface_bg(tint=tint), border_alpha=0.04))
    if shadow:
        apply_shadow(box, blur=30, dy=10, alpha=22)
    return box
