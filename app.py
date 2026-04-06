import os
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

load_dotenv()

from src.core.groq_provider import GroqProvider
from src.agent.agent import PlanningAgent, create_default_tools

API_KEY = os.getenv("GROQ_API_KEY")
if not API_KEY:
    raise RuntimeError("GROQ_API_KEY is required in .env to run the chatbot.")

llm = GroqProvider(api_key=API_KEY)
tools = create_default_tools()
agent = PlanningAgent(llm=llm, tools=tools)

app = FastAPI(
    title="AI Chatbot",
    description="A local web chatbot powered by the PlanningAgent and Tavily search.",
)

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", response_class=FileResponse)
def index():
    return FileResponse("static/index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/chat")
async def chat(request: Request):
    payload = await request.json()
    message = payload.get("message", "").strip()
    if not message:
        return JSONResponse({"error": "message is required"}, status_code=400)

    try:
        answer = agent.run(message)
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)

    return {"answer": answer}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
