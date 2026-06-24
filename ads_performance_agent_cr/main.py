"""FastAPI application to serve the ads performance agent."""

import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai import types
from pydantic import BaseModel

from agent import root_agent

app = FastAPI(title="Ads Performance Agent API")

current_dir = os.path.dirname(os.path.abspath(__file__))

@app.get("/")
async def read_index():
  return FileResponse(os.path.join(current_dir, "index.html"))

# Initialize in-memory session service for simplicity.
# For production on Cloud Run, you might want to use a persistent session service
# like Firestore or Redis if you need to maintain session state across instances.
session_service = InMemorySessionService()

# Initialize runner
app_name = os.environ.get("APP_NAME", "ads_performance_agent")
agent = root_agent()
runner = Runner(app_name=app_name, agent=agent, session_service=session_service)


class QueryRequest(BaseModel):
  user_id: str
  session_id: str
  question: str


@app.post("/query")
async def query(request: QueryRequest):
  """Sends a query to the agent and returns the accumulated text response."""
  new_message = types.Content(
      role="user", parts=[types.Part(text=request.question)]
  )

  response_text = ""
  try:
    async for event in runner.run_async(
        user_id=request.user_id,
        session_id=request.session_id,
        new_message=new_message,
    ):
      # Accumulate text from model responses
      if event.content and event.content.parts:
        for part in event.content.parts:
          if part.text:
            response_text += part.text

    if not response_text:
      return {"response": "Agent did not return a text response."}

    return {"response": response_text}
  except Exception as e:
    raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health():
  return {"status": "ok"}
