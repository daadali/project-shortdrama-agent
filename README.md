# DramaIQ - ShortDrama Ads Performance Agent (Cloud Run)

Welcome to **DramaIQ**, a production-ready, full-stack AI Copilot built using Google's **Agent Development Kit (ADK)** and **CopilotKit** with **AG-UI**. This application is fully restructured into a high-performance flat layout optimized for seamless local development and automated deployment to Google Cloud Run.

DramaIQ enables interactive natural language queries, custom automated workflows, deep-dive retention analysis, and automatic HTML dashboard generation across your ShortDrama advertising campaigns and video assets stored in Google BigQuery.

---

## 🏗️ Architecture Overview

The codebase is organized in a clean, flat-directory layout, unifying both the frontend client and the AI agent under a single repository workspace:

```mermaid
graph TD
    User([User Browser]) -->|Next.js Client: Port 3000| FE[src/app & components]
    FE -->|CopilotKit Runtime / SSE| BE_API[FastAPI Agent: Port 8000]
    subgraph FastAPI Agent Backend
        BE_API -->|ADK Framework| Agent[agent/agent.py]
        Agent -->|Database Session Service| DB_Session[(PostgreSQL Session DB)]
        Agent -->|Skills & Tools| Tools[agent/tools & agent/skills]
        Tools -->|Query Engine| BQ[BigQuery Datasets]
    end
    FE -->|Serves Dashboards| GCS[Google Cloud Storage Bucket]
```

- **Frontend (`src/`, `public/`)**: Next.js 16+ application styled with Tailwind CSS, leveraging CopilotKit and AG-UI elements to provide an interactive, state-of-the-art chat assistant and analytics interface.
- **Backend (`agent/`)**: Python FastAPI server executing the ADK AI Agent. Handles persistent session management using PostgreSQL, registers specialized marketing workflows/tools, and formats SQL prompts.
- **Automation Scripts (`scripts/`)**: Shell and batch scripts (`run-agent.sh`, `setup-agent.sh`, etc.) to bootstrap Python environments and run servers effortlessly.
- **DevOps (`Dockerfile`, `cloudbuild.yaml`)**: High-performance multi-stage Docker build and Google Cloud Build automation for one-click Cloud Run deployments.

---

## ✨ Key Features & Capabilities

- **Interactive Marketing Assistant**: Chat natively with your ad campaigns and target KPIs.
- **Database-Driven Date Query Tracking**: Displays precise database time range badges (using table `event_date` or column filters) directly on country headers, trend dashboards, and visualizers rather than local client system times.
- **Split Dual-Axis IAA Retention Charts**: Splits Day 1 retention metrics into two dedicated analytical charts:
  1. **Installs & CPI**: Installs plotted against Cost-Per-Install ($).
  2. **In-App Actions & CPA**: In-app action performance plotted against Cost-Per-Action ($).
- **Automated HTML Dashboard Generation**: Spawns standalone card-based ECharts visualizers with integrated date header extraction logic.

---

## 🛠️ Prerequisites

Before running locally or deploying, ensure you have the following installed:
* **Node.js**: `18.x` or higher (Node 22 recommended)
* **Python**: `3.12` or higher (with `uv` recommended for ultra-fast dependency resolution)
* **Google Cloud CLI (`gcloud`)**: Configured and authenticated with your GCP project
* **BigQuery Datasets**: Populated tables with the schemas described below
* **PostgreSQL Database**: Instance (local or Cloud SQL) for persistent user chat session state

---

## 💾 BigQuery Data Sources

The agent is pre-configured in [agent/prompts/data_configs.py](file:///Users/daadali/Desktop/shortdrama_agent_demo/ads_performance_agent_cr/agent/prompts/data_configs.py) to fetch advertising insights from three primary database tables under the Google Cloud Project `gps-search-350400.shortdrama_agent`:

### 1. Campaign Level Performance (`shortdrama_asset_performance_fast`)
* **Scope**: Daily campaign performance metrics (Cost, Installs, Impressions, Clicks, ROAS) at the campaign and geographic level.
* **CRITICAL**: Contains **NO** video asset-level characteristics, labels, or themes. Use strictly for overall app, channel, platform, and geographic trends.

### 2. Video Asset Performance & Themes (`shortdrama_video_from_apps_fast`)
* **Scope**: Monthly creative understanding data alongside performance metrics for individual video assets (YouTube videos).
* **Fields**: `video_id`, `theme_genre`, `plot_elements`, `setting`, `visual_style`, `male_main_character_archetypes`, `female_main_character_archetypes`, `music_tone`, `cpi`, `cost_usd`, `installs`, `asset_url`.
* **Usage**: ALWAYS query this table for video asset performance, creative attributes, narrative themes, character archetypes, or top creative attributes.

### 3. Video Retention & Conversions (IAA) (`shortdrama_video_retention_fast`)
* **Scope**: Dedicated video understanding and Day 1 (D1) retention conversion metrics specifically for In-App Advertising (IAA) drama apps: **Melolo**, **FreeReels**, and **PineDrama**.
* **Usage**: Use this table for questions targeting IAA app retention rate, in-app actions, D1 conversions, or IAA video asset performance.

---

## 🚀 Local Development Setup

Thanks to our unified workspace structure, setting up and launching the entire application (both Next.js and FastAPI) is simple and streamlined:

### 1. Install Dependencies
Run the following command at the root of the project:
```bash
npm install
```
> [!TIP]
> This command automatically runs a `postinstall` hook that triggers `./scripts/setup-agent.sh` to initialize a Python virtual environment (`.venv`) inside the `agent/` folder and install all necessary Python dependencies using `uv`.

### 2. Set Up Environment Variables
Create a local `.env` file in the root directory and ensure the following variables are configured:

#### Root `.env` (Next.js Frontend Configuration)
```bash
# Next.js Server Port (Default: 3000)
PORT=3000

# Backend URL pointing to the FastAPI ADK agent
AGENT_URL=http://127.0.0.1:8000
```

#### Agent `.env` (`agent/.env` Backend Configuration)
Create a `.env` file inside the `agent/` folder:
```bash
# Core Google Vertex AI Credentials
GOOGLE_API_KEY="your-gemini-api-key"
GCP_PROJECT_ID="YOU_GCP_PROJECT_ID"
GCS_BUCKET_NAME="your-gcs-bucket-for-html-dashboards"

# Database Connection (PostgreSQL Session state)
POSTGRES_URL="postgresql://postgres:password@localhost:5432/dramaiq-db"

# Regional Location Settings
GCP_LOCATION="global"
```
> [!IMPORTANT]
> Keep `GCP_LOCATION` set to `"global"` to utilize Vertex API global endpoints and avoid location conflicts during database/bucket connections.

### 3. Start Development Servers
Start both the Next.js UI (port 3000) and the FastAPI ADK agent (port 8000) concurrently using:
```bash
npm run dev
```

---

## 📜 Available Scripts

You can execute the following task-specific npm scripts directly from the workspace root:

* `npm run dev` — Run Next.js and FastAPI servers concurrently in development mode.
* `npm run dev:ui` — Start only the Next.js development frontend server on port 3000.
* `npm run dev:agent` — Run only the Python ADK backend agent on port 8000.
* `npm run dev:debug` — Run the developer suite with verbose debug level logging enabled.
* `npm run build` — Build the Next.js application optimized for production release.
* `npm run start` — Boot the Next.js server using production build outputs.
* `npm run install:agent` — Set up the Python virtual environment and download package requirements.

---

## ☁️ Google Cloud Run Deployment

The project includes an optimized multi-stage `Dockerfile` and automated `cloudbuild.yaml` config for rapid deployment to GCP.

### Automated Deployment via Cloud Build (Recommended)

To protect your API credentials and database passwords from being leaked onto public Git repositories, we utilize **Cloud Build Substitutions** combined with a local deployment script.

The `cloudbuild.yaml` file in the repository contains only safe placeholders (`$_GOOGLE_API_KEY` and `$_POSTGRES_URL`), meaning your private credentials are never committed or saved in version control.

---

### ⚡ Future Cloud Builds & Deployments

For all future builds and deployments, you do **not** need to type out the long command with your credentials every time. You have two secure ways to deploy:

#### 🟢 Option A: The Easy & Secure Way (Recommended)
Since we created the local `deploy.sh` script (which contains your credentials and is safely ignored by Git), you can deploy at any time with just **one simple command** from your terminal inside the `ads_performance_agent_cr` directory:
```bash
./deploy.sh
```
*(Note: `deploy.sh` is excluded from Git tracking in `.gitignore` to keep your credentials strictly on your local machine).*

#### 🛠️ Option B: The Manual Command
If you prefer to submit the build manually without utilizing the local shell script, run the following command in your terminal (replacing placeholders with your active credentials found in your local `deploy.sh` file):
```bash
gcloud builds submit --config cloudbuild.yaml \
  --substitutions=_GOOGLE_API_KEY="YOUR_GEMINI_API_KEY",_POSTGRES_URL="YOUR_POSTGRES_CONNECTION_URL" .
```

---

### 💡 Pro Tip: Rotating Credentials
If you ever generate a new Gemini API key or change your database password in the future:
1. Open your local `deploy.sh` file on your Mac.
2. Update the credentials on line 9 (`API_KEY`) and line 12 (`POSTGRES_URL`).
3. Save the file and run `./deploy.sh` again to redeploy instantly!

Your credentials will remain completely secure and unindexed by Git.

#### 📦 What This Automates
1. **Frontend Compilation**: Builds the Next.js production bundle using a lightweight `node:22-slim` environment.
2. **Runtime Assembly**: Spawns a production runner image containing Node 22 and Python 3.12, installs python requirements via `uv pip`, and copies Next.js build chunks.
3. **Database & API Secret Injection**: Deploys the service directly to Cloud Run on port `3000`, injecting database credentials and linking the service to your Cloud SQL PostgreSQL instance (`gps-search-350400:us-central1:dramaiq-agent-db`).
4. **Co-Process Lifecycle Execution**: Runs the `entrypoint.sh` process which boots the FastAPI microservice on port `8000` before forwarding frontend requests from port `3000` via CopilotKit.
