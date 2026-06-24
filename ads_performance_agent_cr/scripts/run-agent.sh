#!/bin/bash

# Navigate to the agent directory
cd "$(dirname "$0")/../agent" || exit 1

# Activate the virtual environment (if it exists)
if [ -f ".venv/bin/activate" ]; then
  source .venv/bin/activate
else
  echo "Warning: .venv/bin/activate not found. Running with system python."
fi

# Run the agent
# Prefer python, fallback to python3 if needed
if command -v python >/dev/null 2>&1; then
  PY=python
elif command -v python3 >/dev/null 2>&1; then
  PY=python3
else
  echo "Error: python is not installed or not in PATH. Install Python 3 or create a 'python' symlink."
  exit 1
fi
$PY main.py
