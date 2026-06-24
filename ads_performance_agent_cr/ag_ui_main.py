"""FastAPI application to serve the Ads Agent via AG-UI protocol."""

from __future__ import annotations

from ag_ui_adk import ADKAgent, add_adk_fastapi_endpoint
from dotenv import load_dotenv
from fastapi import FastAPI
from agent import root_agent

load_dotenv()

import os
import logging
from google.genai import Client as OriginalClient

class PatchedClient(OriginalClient):
    def __init__(self, *args, **kwargs):
        project = os.getenv("GCP_PROJECT_ID") or os.getenv("GOOGLE_CLOUD_PROJECT")
        location = os.getenv("GCP_LOCATION") or "us-central1"
        if project and "vertexai" not in kwargs:
            logging.info("Monkey-patching Client to use VertexAI: project=%s, location=%s", project, location)
            kwargs["vertexai"] = True
            kwargs["project"] = project
            kwargs["location"] = location
        super().__init__(*args, **kwargs)

import google.genai
google.genai.Client = PatchedClient

from agent import root_agent

ads_agent = root_agent()

# Create ADK middleware agent instance
adk_ads_agent = ADKAgent(
    adk_agent=ads_agent,
    user_id="demo_user",
    session_timeout_seconds=3600,
    use_in_memory_services=True,
    delete_session_on_cleanup=False,
)

# Create FastAPI app
app = FastAPI(title="ADK Middleware Ads Agent")

# Add the ADK endpoint
add_adk_fastapi_endpoint(app, adk_ads_agent, path="/")

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import os
    import uvicorn

    if not os.getenv("GOOGLE_API_KEY"):
        print("ℹ️  GOOGLE_API_KEY not set. Attempting to use Application Default Credentials (ADC).")
        print("   Ensure you have run 'gcloud auth application-default login' locally.")
        print()

    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
