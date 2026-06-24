"""Database utilities for PostgreSQL persistence (Synchronous)."""

import os
import json
import logging
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import Optional

POSTGRES_URL = os.getenv("POSTGRES_URL")

from psycopg2.pool import ThreadedConnectionPool

_pool: Optional[ThreadedConnectionPool] = None

def get_pool() -> Optional[ThreadedConnectionPool]:
    global _pool
    if _pool is None and POSTGRES_URL:
        try:
            logging.info("[db] Initializing ThreadedConnectionPool (min_conn=2, max_conn=15)...")
            _pool = ThreadedConnectionPool(2, 15, POSTGRES_URL)
        except Exception as e:
            logging.error(f"[db] Failed to initialize connection pool: {e}")
    return _pool

class PooledConnection:
    """Lightweight wrapper to override the read-only 'close' attribute of psycopg2 connection objects."""
    def __init__(self, conn, pool):
        self._conn = conn
        self._pool = pool

    def __getattr__(self, name):
        # Delegate all standard attribute/method lookups to the underlying connection
        return getattr(self._conn, name)

    def close(self):
        try:
            # Safely release connection back to ThreadedConnectionPool instead of closing physically
            self._pool.putconn(self._conn)
        except Exception as e:
            logging.error(f"[db] Failed to return connection to pool: {e}")
            try:
                self._conn.close()
            except Exception:
                pass

    def __enter__(self):
        self._conn.__enter__()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return self._conn.__exit__(exc_type, exc_val, exc_tb)

def get_connection():
    """Get a connection from the pool wrapped inside PooledConnection wrapper."""
    pool = get_pool()
    if pool:
        try:
            conn = pool.getconn()
            return PooledConnection(conn, pool)
        except Exception as e:
            logging.error(f"[db] Failed to get connection from pool: {e}")
            
    # Fallback to direct raw connection if pool is unavailable
    if not POSTGRES_URL:
        logging.error("POSTGRES_URL environment variable not set!")
        return None
    try:
        conn = psycopg2.connect(POSTGRES_URL)
        return conn
    except Exception as e:
        logging.error(f"Failed to connect to Postgres directly: {e}")
        return None

def init_db():
    """Create the sessions table if it doesn't exist."""
    conn = get_connection()
    if not conn:
        return
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS agent_sessions (
                    user_id TEXT,
                    thread_id TEXT,
                    state JSONB,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, thread_id)
                );
            """)
        conn.commit()
        logging.info("Ensured agent_sessions table exists.")
    except Exception as e:
        logging.error(f"Error initializing DB: {e}")
        conn.rollback()
    finally:
        conn.close()

def save_session_state(user_id: str, thread_id: str, state: dict):
    """Save agent state to Postgres."""
    conn = get_connection()
    if not conn:
        return
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO agent_sessions (user_id, thread_id, state, updated_at)
                VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
                ON CONFLICT (user_id, thread_id)
                DO UPDATE SET state = %s, updated_at = CURRENT_TIMESTAMP;
            """, (user_id, thread_id, json.dumps(state), json.dumps(state)))
        conn.commit()
        logging.info(f"Saved state for user={user_id}, thread={thread_id}")
    except Exception as e:
        logging.error(f"Error saving session state: {e}")
        conn.rollback()
    finally:
        conn.close()

def load_session_state(user_id: str, thread_id: str) -> Optional[dict]:
    """Load agent state from Postgres."""
    conn = get_connection()
    if not conn:
        return None
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT state FROM agent_sessions
                WHERE user_id = %s AND thread_id = %s;
            """, (user_id, thread_id))
            row = cur.fetchone()
            if row:
                # RealDictCursor returns a dict, state is a JSON string or dict depending on driver config
                state_data = row['state']
                if isinstance(state_data, str):
                    return json.loads(state_data)
                return state_data
    except Exception as e:
        logging.error(f"Error loading session state: {e}")
    finally:
        conn.close()
    return None
