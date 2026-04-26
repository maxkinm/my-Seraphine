from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal


class UICommunicate(QObject):
    status_signal = pyqtSignal(bool)

    teammate_data_signal = pyqtSignal(list)
    enemy_data_signal = pyqtSignal(list)

    profile_data_signal = pyqtSignal(dict)
    profile_refresh_request_signal = pyqtSignal()

    cosmetics_action_signal = pyqtSignal(dict)  # {'action': 'refresh'|'apply', ...}
    cosmetics_result_signal = pyqtSignal(dict)  # {'ok': bool, 'message': str, 'details': list}

    match_detail_action_signal = pyqtSignal(dict)  # {'gameId': int, 'puuid': str, 'summonerId': int}
    match_detail_result_signal = pyqtSignal(dict)  # {'ok': bool, 'gameId': int, 'message': str, 'data': dict}

    open_match_detail_signal = pyqtSignal(dict)  # {matches: list, selectedGameId: int, puuid: str, summonerId: int, meName: str}


ui_bus = UICommunicate()

