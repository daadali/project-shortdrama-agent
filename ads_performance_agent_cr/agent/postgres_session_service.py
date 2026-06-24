import logging
from typing import Optional, List
from google.adk.sessions.base_session_service import BaseSessionService, ListSessionsResponse
from google.adk.sessions.session import Session
from google.adk.events.event import Event
import db

class PostgresSessionService(BaseSessionService):
    def __init__(self):
        super().__init__()
        db.init_db()
        self._session_cache = {}

    async def get_session(self, session_id: str, **kwargs) -> Optional[Session]:
        logging.info(f"[PostgresSessionService.get_session] Called for session_id={session_id}")
        return self.get_session_sync(session_id, **kwargs)

    def get_session_sync(self, session_id: str, **kwargs) -> Optional[Session]:
        # Check in-memory cache first to avoid redundant sequential database hits during single request cycle
        import time
        cached = self._session_cache.get(session_id)
        if cached and (time.time() - cached["timestamp"] < 5):
            return cached["session"]

        conn = db.get_connection()
        if not conn:
            return None
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT user_id, state, updated_at FROM agent_sessions
                    WHERE thread_id = %s;
                """, (session_id,))
                row = cur.fetchone()
                if row:
                    user_id, state_data, updated_at = row
                    if isinstance(state_data, str):
                        import json
                        state_data = json.loads(state_data)
                    
                    events_data = state_data.get("__events__", [])
                    events = [Event(**e) for e in events_data]
                    
                    if "__events__" in state_data:
                        del state_data["__events__"]
                        
                    last_update_time = updated_at.timestamp() if updated_at else 0.0
                        
                    session = Session(
                        id=session_id,
                        user_id=user_id,
                        app_name=kwargs.get("app_name", "ads_performance_agent"),
                        events=events,
                        state=state_data,
                        last_update_time=last_update_time
                    )
                    
                    # Cache the retrieved session
                    self._session_cache[session_id] = {
                        "session": session,
                        "timestamp": time.time()
                    }
                    return session
        except Exception as e:
            logging.error(f"Error in PostgresSessionService.get_session: {e}")
        finally:
            conn.close()
        return None

    async def create_session(self, user_id: str, session_id: Optional[str], app_name: str, state: Optional[dict] = None, **kwargs) -> Session:
        return self.create_session_sync(user_id, session_id, app_name, state=state, **kwargs)

    def create_session_sync(self, user_id: str, session_id: Optional[str], app_name: str, state: Optional[dict] = None, **kwargs) -> Session:
        if not session_id:
            import uuid
            session_id = str(uuid.uuid4())
            logging.info(f"Generated new session_id: {session_id}")
            
        existing = self.get_session_sync(session_id, app_name=app_name)
        if existing:
            return existing
            
        initial_state = state if state is not None else {}
        import datetime
        if "last_conversation_at" not in initial_state:
            initial_state["last_conversation_at"] = datetime.datetime.utcnow().isoformat() + "Z"

        db.save_session_state(user_id, session_id, initial_state)
        
        import time
        session = Session(
            id=session_id,
            user_id=user_id,
            app_name=app_name,
            events=[],
            state=initial_state,
            last_update_time=time.time()
        )
        
        # Cache the newly created session
        self._session_cache[session_id] = {
            "session": session,
            "timestamp": time.time()
        }
        return session

    async def append_event(self, session=None, event=None, **kwargs):
        if session:
            session_id = session.id
        else:
            session_id = kwargs.get("session_id")
            
        if not session_id:
            logging.error("append_event called without session or session_id")
            return
            
        if not session:
            session = self.get_session_sync(session_id)
            if not session:
                logging.error(f"Cannot append event, session not found: {session_id}")
                return
                
        session.events.append(event)
        
        # Apply event's state_delta changes to the session.state synchronously
        # This prevents state sync updates (like canvasWidgets) from being lost or erased on subsequent runs
        if hasattr(event, "actions") and event.actions and hasattr(event.actions, "state_delta") and event.actions.state_delta:
            for key, val in event.actions.state_delta.items():
                session.state[key] = val
        
        # Update last_conversation_at to current UTC ISO zulu timestamp on interaction
        import datetime
        state = session.state.to_dict() if hasattr(session.state, "to_dict") else dict(session.state)
        state["last_conversation_at"] = datetime.datetime.utcnow().isoformat() + "Z"
        
        # Update in-memory cache immediately with latest state modifications
        import time
        self._session_cache[session_id] = {
            "session": session,
            "timestamp": time.time()
        }
        
        # Use mode='json' to handle bytes serialization (like thought_signature)
        events_data = [e.model_dump(mode='json') for e in session.events]
        state["__events__"] = events_data
        
        # Asynchronously commit session state in a background thread to prevent database write latency
        import threading
        def _save_bg(user_id, s_id, s_data):
            import logging
            import db
            try:
                db.save_session_state(user_id, s_id, s_data)
            except Exception as e:
                logging.error(f"Background save to Postgres failed for thread {s_id}: {e}")
                
        threading.Thread(target=_save_bg, args=(session.user_id, session.id, state), daemon=True).start()
        logging.info(f"[PostgresSessionService.append_event] Dispatched background database commit for thread={session.id}")

    async def delete_session(self, session_id: str, **kwargs):
        conn = db.get_connection()
        if not conn:
            return
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM agent_sessions
                    WHERE thread_id = %s;
                """, (session_id,))
            conn.commit()
        except Exception as e:
            logging.error(f"Error in PostgresSessionService.delete_session: {e}")
        finally:
            conn.close()

    async def list_sessions(self, *, app_name: str, user_id: Optional[str] = None, **kwargs) -> ListSessionsResponse:
        if not user_id:
            return ListSessionsResponse(sessions=[])
            
        conn = db.get_connection()
        if not conn:
            return ListSessionsResponse(sessions=[])
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT thread_id, state FROM agent_sessions
                    WHERE user_id = %s;
                """, (user_id,))
                rows = cur.fetchall()
                sessions = []
                for row in rows:
                    thread_id, state_data = row
                    if isinstance(state_data, str):
                        import json
                        state_data = json.loads(state_data)
                    events_data = state_data.get("__events__", [])
                    events = [Event(**e) for e in events_data]
                    
                    sessions.append(Session(
                        id=thread_id,
                        user_id=user_id,
                        app_name=app_name,
                        events=events,
                        state=state_data
                    ))
                return ListSessionsResponse(sessions=sessions)
        except Exception as e:
            logging.error(f"Error in PostgresSessionService.list_sessions: {e}")
        finally:
            conn.close()
        return ListSessionsResponse(sessions=[])
