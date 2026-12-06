"""阶段3命令行验证：python scripts/chat_cli.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.graph import graph

CFG = {"configurable": {"thread_id": "cli"}}


def show(state: dict, trace_from: int = 0):
    for line in state.get("trace", [])[trace_from:]:
        print(f"  · {line}")
    if state.get("clarify"):
        print(f"Agent追问：{state['clarify']}")
        return
    it = state.get("itinerary") or {}
    if "error" in it:
        print(f"失败：{it['error']}")
        return
    print(f"\n{it.get('city')} {it.get('days')}天 | {it.get('summary')}")
    for day in it.get("daily", []):
        print(f"\nDay{day['day']} {day.get('date')} {day.get('weather')} 主题：{day.get('theme')}")
        for item in day.get("items", []):
            print(f"  {item['period']} {item['name']}（{item.get('address', '')}）{item.get('reason', '')}")
    for tip in it.get("tips", []):
        print(f"提示：{tip}")


if __name__ == "__main__":
    print("智能出行Agent（输入 q 退出）")
    while True:
        try:
            text = input("\n你：").strip()
        except EOFError:
            break
        if not text or text.lower() == "q":
            break
        prev = len(graph.get_state(CFG).values.get("trace", []))
        state = graph.invoke({"user_input": text}, CFG)
        show(state, prev)