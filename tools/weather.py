"""和风天气工具：城市名→LocationID→未来7天预报。"""
import httpx
import config


def _get(path: str, params: dict) -> dict:
    params = {**params, "key": config.QWEATHER_API_KEY}
    r = httpx.get(f"https://{config.QWEATHER_API_HOST}{path}", params=params, timeout=15)
    return r.json()


def lookup_city_id(city: str) -> str | None:
    data = _get("/geo/v2/city/lookup", {"location": city, "range": "cn"})
    if data.get("code") == "200" and data.get("location"):
        return data["location"][0]["id"]
    return None


def get_weather_forecast(city: str, days: int = 7) -> list[dict] | dict:
    """返回未来N天天气 [{date, textDay, tempMin, tempMax}]。失败返回 {"error": 原因}。"""
    try:
        city_id = lookup_city_id(city)
        if not city_id:
            return {"error": f"和风天气找不到城市：{city}"}
        data = _get(f"/v7/weather/{days}d", {"location": city_id})
    except Exception as e:
        return {"error": f"和风请求异常：{e}"}
    if data.get("code") != "200":
        return {"error": f"和风返回错误 code={data.get('code')}"}
    return [
        {"date": d["fxDate"], "textDay": d["textDay"], "tempMin": d["tempMin"], "tempMax": d["tempMax"]}
        for d in data.get("daily", [])
    ]


if __name__ == "__main__":
    import json
    import sys
    city = sys.argv[1] if len(sys.argv) > 1 else "杭州"
    print(json.dumps(get_weather_forecast(city), ensure_ascii=False, indent=2))