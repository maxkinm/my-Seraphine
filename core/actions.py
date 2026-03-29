import requests

from core.connector import lcu_conn
from core.stats_fetcher import TeamAnalyzer

analyzer = TeamAnalyzer(lcu_conn)


def auto_accept_match(data):
    """自动接受对局（示例：仅在 ReadyCheck 时调用）。"""
    if not lcu_conn.is_connected:
        return

    state = (data or {}).get("state")
    if state != "InProgress":
        return

    print("🎯 发现对局！正在自动接受...")
    url = f"https://127.0.0.1:{lcu_conn.port}/lol-matchmaking/v1/ready-check/accept"
    try:
        requests.post(url, headers=lcu_conn.headers, verify=False, timeout=5)
    except Exception as e:
        print(f"❌ 自动接受失败: {e}")


async def handle_champ_select(data):
    """处理选人阶段逻辑（查队友最近胜率/段位/常用英雄）。"""
    if not lcu_conn.is_connected:
        return

    my_team = (data or {}).get("myTeam", [])
    if not my_team:
        return

    print("\n🔍 [Seraphine] 正在侦测队友信息...")
    stats = await analyzer.analyze_team(my_team)

    print("=" * 60)
    for p in stats:
        champs = "、".join(p.get("top_champions") or []) or "-"
        print(
            f"{p.get('name','召唤师'):<16} | {p.get('rank','未知'):<18} | {p.get('wr','0%'):>6} | 常用: {champs}"
        )
    print("=" * 60 + "\n")
