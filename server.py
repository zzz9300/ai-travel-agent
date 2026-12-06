from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agents.graph import graph

app = FastAPI(title="智能出行Agent")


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