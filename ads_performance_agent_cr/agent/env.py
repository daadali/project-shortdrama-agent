"""Common environment variables for ads performance agent."""
import os

GEMINI_MODEL_VERSION = os.environ.get("GEMINI_MODEL_VERSION", "gemini-3.5-flash")
GCP_PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "gps-search-350400")
GCS_BUCKET_NAME = os.environ.get("GCS_BUCKET_NAME", "daadali-short-drama-agent")
BQ_PROJECT_ID = os.environ.get("BQ_PROJECT_ID", GCP_PROJECT_ID)
