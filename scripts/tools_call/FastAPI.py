from fastapi import FastAPI
from pydantic import BaseModel
import requests

app = FastAPI()

class ChatRequest(BaseModel):
    message: str
    model: str = "qwen3:30b-a3b"

@app.post("/chat")
def chat(req: ChatRequest):
    r = requests.post(
        "http://127.0.0.1:11434/v1/chat/completions",
        json={
            "model": req.model,
            "messages": [{"role": "user", "content": req.message}],
        },
        timeout=120,
    )
    return {"reply": r.json()["choices"][0]["message"]["content"]}
