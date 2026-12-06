import base64
import os
import secrets

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agents.graph import graph

app = FastAPI(title="智能出行Agent")

DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "")


@app.middleware("http")
async def demo_auth(request: Request, call_next):
    if DEMO_PASSWORD:
        header = request.headers.get("Authorization", "")
        ok = False
        if header.startswith("Basic "):
            try:
                _, _, pwd = base64.b64decode(header[6:]).decode().partition(":")
                ok = secrets.compare_digest(pwd, DEMO_PASSWORD)
            except Exception:
                ok = False
        if not ok:
            return JSONResponse(
                {"detail": "需要演示密码"},
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="travel-agent-demo"'},
            )
    return await call_next(request)


class ChatIn(BaseModel):
    thread_id: str = "web"
    message: str


@app.post("/api/chat")
def chat(inp: ChatIn):
    cfg = {"configurable": {"thread_id": inp.thread_id}}
    prev = len(graph.get_state(cfg).values.get("trace", []))
    state = graph.invoke({"user_input": inp.message}, cfg)
    return {
        "clarify": state.get("clarify", ""),
        "itinerary": state.get("itinerary"),
        "trace": state.get("trace", [])[prev:],
    }


app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)