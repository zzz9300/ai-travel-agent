"""三个API的连通性自检：python scripts/check_api.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
import config


def check_dashscope():
    if not config.DASHSCOPE_API_KEY or config.DASHSCOPE_API_KEY.startswith("sk-xxx"):
        return False, "Key 未填写"
    r = httpx.post(
        f"{config.DASHSCOPE_BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {config.DASHSCOPE_API_KEY}"},
        json={
            "model": config.MODEL_NAME,
            "messages": [{"role": "user", "content": "回复「通」一个字"}],
            "max_tokens": 8,
        },
        timeout=30,
    )
    if r.status_code == 200:
        return True, f"模型 {config.MODEL_NAME} 回复：{r.json()['choices'][0]['message']['content']}"
    return False, f"HTTP {r.status_code}: {r.text[:200]}"


def check_amap():
    if not config.AMAP_API_KEY or config.AMAP_API_KEY.startswith("xxx"):
        return False, "Key 未填写"
    r = httpx.get(
        f"{config.AMAP_BASE_URL}/v3/place/text",
        params={"key": config.AMAP_API_KEY, "keywords": "西湖", "city": "杭州", "types": "110000", "offset": 3},
        timeout=15,
    )
    data = r.json()
    if data.get("status") == "1" and data.get("pois"):
        names = "、".join(p["name"] for p in data["pois"][:3])
        return True, f"搜到景点：{names}"
    return False, f"infocode={data.get('infocode')} info={data.get('info')}"


def check_qweather():
    if not config.QWEATHER_API_KEY or config.QWEATHER_API_KEY.startswith("xxx"):
        return False, "Key 未填写"
    if not config.QWEATHER_API_HOST or config.QWEATHER_API_HOST.startswith("xxx"):
        return False, "API Host 未填写（控制台「设置」里的专属域名）"
    r = httpx.get(
        f"https://{config.QWEATHER_API_HOST}/v7/weather/3d",
        params={"location": "101210101", "key": config.QWEATHER_API_KEY},
        timeout=15,
    )
    data = r.json()
    if data.get("code") == "200" and data.get("daily"):
        d = data["daily"][0]
        return True, f"杭州明天：{d['textDay']} {d['tempMin']}~{d['tempMax']}°C"
    return False, f"code={data.get('code')}（200=成功，401=Key错，403=无权限/Host错）"


if __name__ == "__main__":
    all_ok = True
    for name, fn in [("百炼 DashScope", check_dashscope), ("高德地图", check_amap), ("和风天气", check_qweather)]:
        try:
            ok, msg = fn()
        except Exception as e:
            ok, msg = False, f"异常：{e}"
        print(f"[{'OK' if ok else 'FAIL'}] {name}: {msg}")
        all_ok = all_ok and ok
    print("\n全部通过，可以进入阶段2。" if all_ok else "\n有未通过项，按上面提示处理。")