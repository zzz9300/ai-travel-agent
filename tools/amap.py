"""高德地图工具：景点POI搜索。Agent 通过函数调用使用。"""
import httpx
import config


def search_attractions(city: str, keywords: str = "景点", page_size: int = 10) -> list[dict] | dict:
    """搜索城市景点，返回名称/地址/坐标/评分。失败时返回 {"error": 原因}。"""
    try:
        r = httpx.get(
            f"{config.AMAP_BASE_URL}/v3/place/text",
            params={
                "key": config.AMAP_API_KEY,
                "keywords": keywords,
                "city": city,
                "citylimit": "true",
                "types": "110000",
                "offset": page_size,
                "extensions": "all",
            },
            timeout=15,
        )
        data = r.json()
    except Exception as e:
        return {"error": f"高德请求异常：{e}"}
    if data.get("status") != "1":
        return {"error": f"高德返回错误 infocode={data.get('infocode')} info={data.get('info')}"}
    pois = []
    for p in data.get("pois", []):
        biz = p.get("biz_ext") or {}
        pois.append({
            "name": p.get("name", ""),
            "address": p.get("address", ""),
            "location": p.get("location", ""),
            "rating": biz.get("rating") or None,
            "type": p.get("type", ""),
        })
    return pois


if __name__ == "__main__":
    import json
    import sys
    city = sys.argv[1] if len(sys.argv) > 1 else "杭州"
    print(json.dumps(search_attractions(city), ensure_ascii=False, indent=2))