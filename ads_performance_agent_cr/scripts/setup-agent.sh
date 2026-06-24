#!/bin/bash

# Navigate to the agent directory
cd "$(dirname "$0")/../agent" || exit 1

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install --extra-index-url https://pypi.org/simple fastapi "uvicorn[standard]" python-dotenv pydantic google-adk google-genai ag-ui-adk google-cloud-bigquery Jinja2 absl-py psycopg2-binary
