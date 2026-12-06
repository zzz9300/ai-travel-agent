"""项目④核心：LangGraph StateGraph 编排三个Agent。
需求分析Agent → 信息收集Agent(prebuilt ReAct子图) → 行程规划Agent。
"""
import json
import operator
from typing import Annotated, TypedDict

from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import create_react_agent

import config
from tools.amap import search_attractions
from tools.weather import get_weather_forecast


class TravelState(TypedDict):
    user_input: str
    history: Annotated[list, operator.add]
    slots: dict
    clarify: str
    attractions: list
    weather: list
    itinerary: dict
    trace: Annotated[list, operator.add]


llm = ChatOpenAI(
    model=config.MODEL_NAME,
    api_key=config.DASHSCOPE_API_KEY,
    base_url=config.DASHSCOPE_BASE_URL,
    temperature=0.3,
)


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text.strip())


@tool
def attraction_search(city: str, keywords: str = "景点") -> str:
    """搜索指定城市的景点，返回名称、地址、坐标、评分列表。city为中文城市名，keywords可换如「博物馆」「公园」。"""
    return json.dumps(search_attractions(city, keywords), ensure_ascii=False)


@tool
def weather_forecast(city: str) -> str:
    """查询指定城市未来7天天气预报，返回日期、白天天气、最低最高温度。city为中文城市名。"""
    return json.dumps(get_weather_forecast(city), ensure_ascii=False)


gather_agent = create_react_agent(
    llm,
    [attraction_search, weather_forecast],
    prompt=(
        "你是信息收集Agent。任务：为行程规划收集两类信息——目的地景点列表和未来7天天气。"
        "必须两个工具都调用成功（返回不是error）才算完成。"
        "若景点返回error或为空，换keywords重试一次。完成后用一句话总结收集结果。"
    ),
)


def analyze_need(state: TravelState) -> dict:
    prompt = (
        "你是出行需求分析Agent。从对话中提取槽位：destination(中文城市名)、days(1-7整数)、"
        "preferences(偏好，可空字符串)、start_date(YYYY-MM-DD，可空字符串)。\n"
        f"已知槽位：{json.dumps(state.get('slots', {}), ensure_ascii=False)}\n"
        f"对话历史：{json.dumps(state.get('history', []), ensure_ascii=False)}\n"
        f"最新用户输入：{state['user_input']}\n"
        "规则：新输入覆盖旧值；没提到的槽位保留旧值。只输出JSON："
        '{"destination":"","days":0,"preferences":"","start_date":"","clarify":""}'
        "其中clarify：destination或days仍缺失时写一句中文追问（一次只问缺的），否则空字符串。"
    )
    raw = llm.invoke([HumanMessage(content=prompt)]).content
    data = _parse_json(raw)
    slots = {k: data.get(k) or state.get("slots", {}).get(k) or "" for k in
             ("destination", "preferences", "start_date")}
    slots["days"] = data.get("days") or state.get("slots", {}).get("days") or 0
    clarify = data.get("clarify", "") if not (slots["destination"] and slots["days"]) else ""
    return {
        "slots": slots,
        "clarify": clarify,
        "history": [{"role": "user", "content": state["user_input"]}],
        "trace": [f"需求分析Agent：槽位={json.dumps(slots, ensure_ascii=False)}"
                  + (f"，追问={clarify}" if clarify else "")],
    }


def route_after_analyze(state: TravelState) -> str:
    return END if state["clarify"] else "gather"


def gather_info(state: TravelState) -> dict:
    task = (
        f"目的地：{state['slots']['destination']}。"
        f"用户偏好：{state['slots']['preferences'] or '无'}。"
        "请收集该城市景点（优先匹配偏好，可搜两次不同keywords）和未来7天天气。"
    )
    result = gather_agent.invoke({"messages": [HumanMessage(content=task)]},
                                 config={"recursion_limit": 12})
    attractions, weather, calls = [], [], []
    for msg in result["messages"]:
        if isinstance(msg, ToolMessage):
            calls.append(msg.name)
            try:
                data = json.loads(msg.content)
            except json.JSONDecodeError:
                continue
            if isinstance(data, list):
                if msg.name == "attraction_search":
                    attractions.extend(data)
                elif msg.name == "weather_forecast":
                    weather = data
    seen = set()
    attractions = [a for a in attractions if not (a["name"] in seen or seen.add(a["name"]))]
    return {
        "attractions": attractions,
        "weather": weather,
        "trace": [f"信息收集Agent：工具调用{calls}，景点{len(attractions)}个，天气{len(weather)}天"],
    }


def plan_itinerary(state: TravelState) -> dict:
    prompt = (
        "你是行程规划Agent。根据槽位、景点、天气生成逐日行程。只输出JSON，结构：\n"
        '{"city":"","days":0,"summary":"一句话概述","daily":[{"day":1,"date":"","weather":"",'
        '"theme":"","items":[{"period":"上午","name":"","address":"","reason":"推荐理由含天气考量"}]}],'
        '"tips":["实用提示"]}\n'
        f"槽位：{json.dumps(state['slots'], ensure_ascii=False)}\n"
        f"景点候选：{json.dumps(state['attractions'][:15], ensure_ascii=False)}\n"
        f"天气预报：{json.dumps(state['weather'], ensure_ascii=False)}\n"
        "规则：每天2-3个景点，分上午/下午/晚上；name必须来自候选列表不得编造；"
        "day1对应天气预报第一天，依次顺延；降雨天优先博物馆/纪念馆等室内景点或提示带伞；"
        "同一天景点坐标(location)尽量接近；评分高优先；start_date为空则date用预报日期。"
    )
    raw = llm.invoke([HumanMessage(content=prompt)]).content
    try:
        itinerary = _parse_json(raw)
    except json.JSONDecodeError:
        itinerary = {"error": "行程规划Agent输出解析失败", "raw": raw[:500]}
    return {
        "itinerary": itinerary,
        "history": [{"role": "assistant", "content": "已生成行程" if "error" not in itinerary else "行程生成失败"}],
        "trace": [f"行程规划Agent：{'成功' if 'error' not in itinerary else '解析失败'}"],
    }


def build_graph():
    g = StateGraph(TravelState)
    g.add_node("analyze", analyze_need)
    g.add_node("gather", gather_info)
    g.add_node("plan", plan_itinerary)
    g.add_edge(START, "analyze")
    g.add_conditional_edges("analyze", route_after_analyze, {"gather": "gather", END: END})
    g.add_edge("gather", "plan")
    g.add_edge("plan", END)
    return g.compile(checkpointer=MemorySaver())


graph = build_graph()