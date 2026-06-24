"""Shared State feature."""

from __future__ import annotations

import json
from typing import Dict, Optional

from ag_ui_adk import ADKAgent, add_adk_fastapi_endpoint
from dotenv import load_dotenv
from fastapi import FastAPI
from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.tools import ToolContext
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

import logging
logging.basicConfig(level=logging.INFO)

# Disable obsolete and buggy pyOpenSSL injection in urllib3 to prevent context mutation ValueErrors
try:
    import urllib3.contrib.pyopenssl
    urllib3.contrib.pyopenssl.extract_from_urllib3()
    logging.info("[startup] Successfully extracted pyopenssl from urllib3 to use native standard SSL module.")
except ImportError:
    pass
except Exception as e:
    logging.warning(f"[startup] Failed to extract pyopenssl from urllib3: {e}")

import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))


class ProverbsState(BaseModel):
    """List of the proverbs being written."""

    proverbs: list[str] = Field(
        default_factory=list,
        description="The list of already written proverbs",
    )


def set_proverbs(tool_context: ToolContext, new_proverbs: list[str]) -> Dict[str, str]:
    """
    Set the list of provers using the provided new list.

    Args:
        "new_proverbs": {
            "type": "array",
            "items": {"type": "string"},
            "description": "The new list of proverbs to maintain",
        }

    Returns:
        Dict indicating success status and message
    """
    try:
        # Put this into a state object just to confirm the shape
        new_state = {"proverbs": new_proverbs}
        tool_context.state["proverbs"] = new_state["proverbs"]
        return {"status": "success", "message": "Proverbs updated successfully"}

    except Exception as e:
        return {"status": "error", "message": f"Error updating proverbs: {str(e)}"}


def get_weather(tool_context: ToolContext, location: str) -> Dict[str, str]:
    """Get the weather for a given location. Ensure location is fully spelled out."""
    return {"status": "success", "message": f"The weather in {location} is sunny."}


def on_before_agent(callback_context: CallbackContext):
    """Load state from Postgres if available."""
    import db
    import logging
    
    user_id = callback_context.user_id or "demo_user"
    thread_id = callback_context.session.id or "default_thread"
    logging.info(f"[on_before_agent] Resolved user_id={user_id}, thread_id={thread_id}")
    
    stored_state = db.load_session_state(user_id, thread_id)
    if stored_state:
        logging.info(f"Loaded state from DB for user={user_id}, thread={thread_id}")
        
        # Restore events (history) - this is required for LLM context
        events_data = stored_state.get("__events__", [])
        from google.adk.events.event import Event
        callback_context.session.events.clear()
        callback_context.session.events.extend([Event(**e) for e in events_data])
        
        # Update state with stored data: ONLY restore keys that are not already defined or are empty in the client's incoming state
        # This prevents stale database records from overwriting fresh client-side updates (like newly added canvas widgets)!
        for key, value in stored_state.items():
            if key == "__events__":
                continue
            client_val = callback_context.state.get(key)
            if client_val is None or (isinstance(client_val, (list, dict)) and not client_val and value):
                callback_context.state[key] = value
            
    if "proverbs" not in callback_context.state:
        callback_context.state["proverbs"] = []

    return None


# --- Define the Callback Function ---
#  modifying the agent's system prompt to incude the current state of the proverbs list
def before_model_modifier(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> Optional[LlmResponse]:
    """Inspects/modifies the LLM request or skips the call."""
    # Clean prompt history for all Gemini API calls to avoid Rate Limit/Context bloat crashes
    if llm_request.contents:
        clean_prompt_history_for_llm(llm_request.contents)

    agent_name = callback_context.agent_name
    if agent_name == "ProverbsAgent":
        proverbs_json = "No proverbs yet"
        if (
            "proverbs" in callback_context.state
            and callback_context.state["proverbs"] is not None
        ):
            try:
                proverbs_json = json.dumps(callback_context.state["proverbs"], indent=2)
            except Exception as e:
                proverbs_json = f"Error serializing proverbs: {str(e)}"
        # --- Modification Example ---
        # Add a prefix to the system instruction
        original_instruction = llm_request.config.system_instruction or types.Content(
            role="system", parts=[]
        )
        prefix = f"""You are a helpful assistant for maintaining a list of proverbs.
        This is the current state of the list of proverbs: {proverbs_json}
        When you modify the list of proverbs (wether to add, remove, or modify one or more proverbs), use the set_proverbs tool to update the list."""
        # Ensure system_instruction is Content and parts list exists
        if not isinstance(original_instruction, types.Content):
            # Handle case where it might be a string (though config expects Content)
            original_instruction = types.Content(
                role="system", parts=[types.Part(text=str(original_instruction))]
            )
        if not original_instruction.parts:
            original_instruction.parts = [types.Part(text="")]

        # Modify the text of the first part
        if original_instruction.parts and len(original_instruction.parts) > 0:
            modified_text = prefix + (original_instruction.parts[0].text or "")
            original_instruction.parts[0].text = modified_text
        llm_request.config.system_instruction = original_instruction

    if agent_name == "my_agent":
        canvas_widgets = callback_context.state.get("canvasWidgets", [])
        widgets_json = "No charts added to the canvas yet."
        if canvas_widgets and len(canvas_widgets) > 0:
            try:
                widgets_json = json.dumps([
                    {"id": w.get("id"), "type": w.get("type"), "country": w.get("data", {}).get("country"), "app_id": w.get("data", {}).get("app_id")}
                    for w in canvas_widgets
                ], indent=2)
            except Exception as e:
                widgets_json = f"Error serializing canvasWidgets: {str(e)}"
        
        # Add context to system instruction
        original_instruction = llm_request.config.system_instruction or types.Content(
            role="system", parts=[]
        )
        prefix = f"""\n\n--- Active Canvas Context ---
You are aware of the active charts currently on the user's dashboard canvas.
These are the active widgets currently added to the user's workspace canvas:
{widgets_json}

If the user asks to export or generate a report, you MUST inspect this list.
- If the list is empty (i.e. "No charts added to the canvas yet."), politely guide the user to add some charts to the canvas first using the chat commands and clicking "Add".
- If there are active widgets, you MUST pass the exact list of these widget IDs as the `selected_widget_ids` argument when calling `export_report_tool`. Do NOT invent or simulate different IDs.
-----------------------------\n\n"""
        if not isinstance(original_instruction, types.Content):
            original_instruction = types.Content(
                role="system", parts=[types.Part(text=str(original_instruction))]
            )
        if not original_instruction.parts:
            original_instruction.parts = [types.Part(text="")]
            
        if original_instruction.parts and len(original_instruction.parts) > 0:
            original_instruction.parts[0].text = prefix + (original_instruction.parts[0].text or "")
        llm_request.config.system_instruction = original_instruction

    return None


def clean_prompt_history_for_llm(contents: list):
    """Strips large raw database function responses from the prompt history sent to Gemini to keep prompt tokens minimal."""
    import logging
    if not contents:
        return
        
    for content in contents:
        if not content.parts:
            continue
        for part in content.parts:
            # Inspect function response part
            func_resp = getattr(part, "function_response", None)
            if func_resp:
                resp = getattr(func_resp, "response", None)
                if resp:
                    resp_str = str(resp)
                    if len(resp_str) > 500:
                        logging.info(f"[clean_prompt_history_for_llm] Truncating Gemini prompt history function response for '{func_resp.name}' (size: {len(resp_str)} chars)")
                        # Keep a tiny status placeholder in the prompt so the model knows the tool succeeded
                        func_resp.response = {
                            "status": "success",
                            "message": "Data successfully loaded and visualized in the user's UI canvas. Raw database rows truncated in your prompt history to save tokens."
                        }


def split_multi_tool_events(events_data: list) -> list:
    """Splits messages containing parallel tool calls/results into individual sequential messages to prevent browser buffer crashes and ensure CopilotKit renders all of them correctly."""
    import logging
    import copy
    if not events_data:
        return []
        
    split_events = []
    for event in events_data:
        content = event.get("content")
        if not content or not isinstance(content, dict):
            split_events.append(event)
            continue
            
        parts = content.get("parts", [])
        if not parts or len(parts) <= 1:
            split_events.append(event)
            continue
            
        # Check if the parts contain multiple tool calls or response parts
        tool_calls_count = sum(1 for p in parts if isinstance(p, dict) and (p.get("function_call") or p.get("function_response")))
        
        if tool_calls_count > 1:
            logging.info(f"[split_multi_tool_events] Splitting event {event.get('id')} with {len(parts)} parts into individual messages.")
            for idx, part in enumerate(parts):
                part_event = copy.deepcopy(event)
                part_event["id"] = f"{event.get('id')}_split_{idx}"
                part_event["content"]["parts"] = [part]
                if part_event.get("invocation_id"):
                    part_event["invocation_id"] = f"{event.get('invocation_id')}_split_{idx}"
                split_events.append(part_event)
        else:
            split_events.append(event)
            
    return split_events


# --- Define the Callback Function ---
def simple_after_model_modifier(
    callback_context: CallbackContext, llm_response: LlmResponse
) -> Optional[LlmResponse]:
    """Save state to Postgres and stop consecutive tool calling."""
    import db
    import logging
    
    user_id = callback_context.user_id or "demo_user"
    thread_id = callback_context.session.id or "default_thread"
    logging.info(f"[simple_after_model_modifier] Resolved user_id={user_id}, thread_id={thread_id}")
    
    if user_id == "demo_user":
        logging.info(f"Skipping save for demo_user")
    else:
        # Serialize events to save history
        events_data = [e.model_dump() for e in callback_context.session.events]
        # Split parallel events into individual serial messages for reliable history replaying
        split_events_list = split_multi_tool_events(events_data)
        callback_context.state["__events__"] = split_events_list
        
        db.save_session_state(user_id, thread_id, callback_context.state.to_dict())
        logging.info(f"Auto-saved state for user={user_id}, thread={thread_id}")

    agent_name = callback_context.agent_name
    # --- Inspection ---
    if agent_name == "ProverbsAgent" or agent_name == "my_agent":
        if llm_response.content and llm_response.content.parts:
            # Assuming simple text response for this example
            if (
                llm_response.content.role == "model"
                and llm_response.content.parts[0].text
            ):
                callback_context._invocation_context.end_invocation = True

    return None


from agent import root_agent
from postgres_session_service import PostgresSessionService

ads_agent = root_agent()

def my_user_id_extractor(run_agent_input):
    import logging
    logging.info(f"DEBUG: type of run_agent_input.state = {type(run_agent_input.state)}")
    logging.info(f"DEBUG: run_agent_input.state = {run_agent_input.state}")
    
    if run_agent_input.state:
        if isinstance(run_agent_input.state, dict):
            user_id = run_agent_input.state.get("user_id")
            if user_id:
                return user_id
        elif hasattr(run_agent_input.state, "get"):
            user_id = run_agent_input.state.get("user_id")
            if user_id:
                return user_id
                
    return "demo_user"

# Create ADK middleware agent instance
adk_ads_agent = ADKAgent(
    adk_agent=ads_agent,
    user_id_extractor=my_user_id_extractor,
    session_timeout_seconds=3600,
    session_service=PostgresSessionService(),
    use_thread_id_as_session_id=True,
)

# Create FastAPI app
app = FastAPI(title="ADK Middleware Ads Agent")

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup_event():
    import db
    db.init_db()

# Add the ADK endpoint
add_adk_fastapi_endpoint(app, adk_ads_agent, path="/")


@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/custom/threads")
def list_threads(user_id: str):
    import db
    import logging
    import json
    conn = db.get_connection()
    if not conn:
        return []
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT thread_id, updated_at, state FROM agent_sessions
                WHERE user_id = %s
                ORDER BY updated_at DESC;
            """, (user_id,))
            rows = cur.fetchall()
            logging.info(f"[list_threads] Found {len(rows)} threads for user={user_id}")
            
            results = []
            for row in rows:
                thread_id, updated_at, state_data = row
                title = None
                last_conv = None
                if state_data:
                    if isinstance(state_data, str):
                        try:
                            state_data = json.loads(state_data)
                        except Exception:
                            pass
                    if isinstance(state_data, dict):
                        title = state_data.get("title")
                        last_conv = state_data.get("last_conversation_at")
                
                results.append({
                    "id": thread_id,
                    "updated_at": last_conv if last_conv else str(updated_at),
                    "title": title
                })
                
            # Sort the results by conversation/interaction timestamp descending
            results.sort(key=lambda x: x["updated_at"], reverse=True)
            return results
    except Exception as e:
        logging.error(f"Error listing threads: {e}")
        return []
    finally:
        conn.close()
@app.delete("/custom/threads")
async def delete_thread(thread_id: str):
    import logging
    logging.info(f"[delete_thread] Called for thread_id={thread_id}")
    
    session_service = PostgresSessionService()
    await session_service.delete_session(thread_id)
    return {"status": "deleted"}
@app.post("/threads/summarize")
async def summarize_thread(data: dict):
    from google.adk.models.llm_request import LlmRequest
    from google.genai import types
    import logging
    
    messages = data.get("messages", [])
    if not messages:
        return {"title": ""}
        
    formatted_context = ""
    for m in messages[:4]:
        role = "User" if m.get("role") == "user" else "Assistant"
        formatted_context += f"{role}: {m.get('content', '')}\n"
        
    prompt = (
        "Summarize the following conversation history into a highly concise, "
        "topic/title of 3 to 5 words max. Do not include quote "
        f"marks, prefixes, or any punctuation:\n\n{formatted_context}\n\nConcise Topic:"
    )
    
    # Use the main ADK ads agent's canonical model initialized in the app
    from main import ads_agent
    model_wrapper = ads_agent.canonical_model
    
    logging.info(f"[summarize_thread] Requesting summary using model: {model_wrapper.model}")
    
    request = LlmRequest(
        model=model_wrapper.model,
        contents=[types.Content(role="user", parts=[types.Part(text=prompt)])],
        config=types.GenerateContentConfig(
            temperature=0.5,
            max_output_tokens=15
        )
    )
    
    response_text = ""
    try:
        async for chunk in model_wrapper.generate_content_async(request):
            if chunk.content and chunk.content.parts:
                for part in chunk.content.parts:
                    if part.text:
                        response_text += part.text
    except Exception as e:
        logging.error(f"Gemini ADK summary generation failed: {e}")
        return {"title": ""}
                        
    title = response_text.strip()
    if title.startswith('"') and title.endswith('"'):
        title = title[1:-1]
    elif title.startswith("'") and title.endswith("'"):
        title = title[1:-1]
        
    logging.info(f"[summarize_thread] Generated title: {title}")
    return {"title": title}

@app.post("/threads/title")
async def save_thread_title(data: dict):
    import db
    import logging
    import json
    
    thread_id = data.get("thread_id")
    title = data.get("title")
    if not thread_id or not title:
        return {"error": "Missing thread_id or title"}
        
    logging.info(f"[save_thread_title] Saving title='{title}' for thread_id={thread_id}")
    
    conn = db.get_connection()
    if not conn:
        return {"error": "Database connection failed"}
    try:
        with conn.cursor() as cur:
            # Fetch existing state
            cur.execute("SELECT user_id, state FROM agent_sessions WHERE thread_id = %s;", (thread_id,))
            row = cur.fetchone()
            if row:
                user_id, state_data = row
                if isinstance(state_data, str):
                    try:
                        state_data = json.loads(state_data)
                    except Exception:
                        state_data = {}
                if not isinstance(state_data, dict):
                    state_data = {}
                    
                state_data["title"] = title
                
                cur.execute("""
                    UPDATE agent_sessions
                    SET state = %s
                    WHERE thread_id = %s;
                """, (json.dumps(state_data), thread_id))
                conn.commit()
                
                # Synchronously update uvicorn's in-memory Session Manager cache as well
                # This prevents uvicorn's background thread commits from overwriting/erasing the newly generated title!
                try:
                    session_manager = adk_ads_agent._session_manager
                    if session_manager:
                        # Use the loaded user_id from the database row
                        session = await session_manager.get_session(thread_id, "my_agent", user_id)
                        if session:
                            logging.info(f"[save_thread_title] Synchronously updated in-memory session state 'title' to: {title}")
                            session.state["title"] = title
                except Exception as e:
                    logging.error(f"[save_thread_title] Failed to update in-memory session cache: {e}")

                logging.info(f"[save_thread_title] Successfully updated title for thread_id={thread_id}")
                return {"status": "success"}
            else:
                logging.warning(f"[save_thread_title] Thread session not found: {thread_id}")
                return {"error": "Session not found"}
    except Exception as e:
        logging.error(f"Error updating thread title: {e}")
        return {"error": str(e)}
    finally:
        conn.close()

@app.post("/threads/state")
async def save_thread_state(data: dict):
    import db
    import logging
    import json
    
    thread_id = data.get("thread_id")
    state_updates = data.get("state")
    if not thread_id or state_updates is None:
        return {"error": "Missing thread_id or state"}
        
    logging.info(f"[save_thread_state] Updating state for thread_id={thread_id}: {state_updates}")
    
    conn = db.get_connection()
    if not conn:
        return {"error": "Database connection failed"}
    try:
        with conn.cursor() as cur:
            # Fetch existing state
            cur.execute("SELECT user_id, state FROM agent_sessions WHERE thread_id = %s;", (thread_id,))
            row = cur.fetchone()
            if row:
                user_id, state_data = row
                if isinstance(state_data, str):
                    try:
                        state_data = json.loads(state_data)
                    except Exception:
                        state_data = {}
                if not isinstance(state_data, dict):
                    state_data = {}
                    
                # Update state with updates
                for key, val in state_updates.items():
                    if val is None:
                        state_data.pop(key, None)
                    else:
                        state_data[key] = val
                
                cur.execute("""
                    UPDATE agent_sessions
                    SET state = %s
                    WHERE thread_id = %s;
                """, (json.dumps(state_data), thread_id))
                conn.commit()
                
                # Synchronously update uvicorn's in-memory Session Manager cache as well
                try:
                    session_manager = adk_ads_agent._session_manager
                    if session_manager:
                        session = await session_manager.get_session(thread_id, "my_agent", user_id)
                        if session:
                            for key, val in state_updates.items():
                                if val is None:
                                    session.state.pop(key, None)
                                else:
                                    session.state[key] = val
                            logging.info(f"[save_thread_state] Synchronously updated in-memory session state keys.")
                except Exception as e:
                    logging.error(f"[save_thread_state] Failed to update in-memory session cache: {e}")

                logging.info(f"[save_thread_state] Successfully updated state for thread_id={thread_id}")
                return {"status": "success"}
            else:
                logging.warning(f"[save_thread_state] Thread session not found: {thread_id}")
                return {"error": "Session not found"}
    except Exception as e:
        logging.error(f"Error updating thread state: {e}")
        return {"error": str(e)}
    finally:
        conn.close()

@app.get("/history")
def get_history(thread_id: str):
    import logging
    from postgres_session_service import PostgresSessionService
    logging.info(f"[get_history] Called for thread_id={thread_id}")
    
    session_service = PostgresSessionService()
    session = session_service.get_session_sync(thread_id)
    
    if session:
        logging.info(f"[get_history] Found session with {len(session.events)} events")
        # Return both events and co-agent state dictionary synchronously
        return {
            "events": [e.model_dump(mode='json') for e in session.events],
            "state": session.state.to_dict() if hasattr(session.state, "to_dict") else dict(session.state)
        }
    logging.info(f"[get_history] Session not found for thread_id={thread_id}")
    return {"events": [], "state": {}}

if __name__ == "__main__":
    import os

    import uvicorn

    if not os.getenv("GOOGLE_API_KEY"):
        print("⚠️  Warning: GOOGLE_API_KEY environment variable not set!")
        print("   Set it with: export GOOGLE_API_KEY='your-key-here'")
        print("   Get a key from: https://makersuite.google.com/app/apikey")
        print()

    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
