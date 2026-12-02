# RepoForge AI — Visual Task Factory & Harbor Pipeline

Full-stack hackathon project combining a **React 18 + Vite** dashboard, a **FastAPI** backend, and a **Visual Benchmark & Harbor AI Engine** for generating verifiable visual tasks, evaluating multimodal vision LLMs, and orchestrating repository benchmark pipelines.

## Project Structure

- **`RepoForge-AI-Frontend/`** — React 18 + Vite dashboard (`npm run dev` on `:5173`)
- **`RepoForge-AI-Backend/`** — FastAPI server, SQLite persistence, visual task & Harbor pipeline (`uvicorn app.main:app` on `:8000`)
- **`AI-Integration/`** — Standalone reference snapshot of the `app/visual/` AI & vision-LLM modules

## Quick Start

### Option 1: Single Unified Server (Frontend + Backend on `http://localhost:8000`)
Build the frontend once, then start only the FastAPI backend — it serves both the React dashboard and the API on port `8000`:
```powershell
cd RepoForge-AI-Frontend
npm install
npm run build

cd ..\RepoForge-AI-Backend
.\start_backend.bat   # or: uvicorn app.main:app --reload --port 8000
```
Open `http://localhost:8000` for the full app and `http://localhost:8000/docs` for Swagger API docs.

### Option 2: One-Command Dev Launch (Hot-Reload)
- **Windows:** run `start_dev.bat` (starts Backend on `:8000` and Vite Frontend on `:5173`)
- **macOS / Linux:** run `sh start_dev.sh`

### Option 2: Manual Setup

1. **Start the Backend (`http://localhost:8000`)**
   ```powershell
   cd RepoForge-AI-Backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   Copy-Item .env.example .env    # optional: add OPENAI_API_KEY / ANTHROPIC_API_KEY / GEMINI_API_KEY
   uvicorn app.main:app --reload --port 8000
   ```
   API docs are available at `http://localhost:8000/docs`.

2. **Start the Frontend (`http://localhost:5173`)**
   ```bash
   cd RepoForge-AI-Frontend
   npm install
   npm run dev
   ```
   `RepoForge-AI-Frontend/.env.development` configures `VITE_API_BASE_URL=http://localhost:8000/api` so Vite connects directly to FastAPI. Clear `VITE_API_BASE_URL` to run in standalone demo mode.

## Tests & Build Verification

```bash
# Backend unit & API tests (excluding Docker daemon check when Docker isn't running)
cd RepoForge-AI-Backend
pytest -v -m "not docker"

# Frontend production build
cd RepoForge-AI-Frontend
npm run build
```

## AI Provider Configuration

Set optional API keys in `RepoForge-AI-Backend/.env` (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`). Without keys, the procedural visual scene generator and classical pixel-analysis baseline run fully offline with deterministic ground-truth verification. See `BACKEND_INTEGRATION.md` for the full API contract.
