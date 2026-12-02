<<<<<<< HEAD
# RepoForge AI — Frontend

React 18 + Vite dashboard for RepoForge AI. Existing UI source is preserved.

## Requirements
- Node.js 18+ (recommended)
- npm

## Run locally
```bash
npm install
npm run dev
```
Open http://localhost:5173. The API base URL is configured through `VITE_API_BASE_URL`; use `.env.example` as a template.

## Build
```bash
npm run build
```

## Backend connection
The frontend expects the FastAPI service to be available at `http://localhost:8000` by default.
See `BACKEND_INTEGRATION.md` for the existing API integration notes.
=======
# RepoForge AI — AI Engine

This repository isolates the existing AI and visual-evaluation engine source for review, ownership, and hackathon repository organization. It contains the actual `backend/app/visual/` modules copied from the supplied project without rewriting their implementation.

## Included modules
- `app/visual/llm.py` — provider/model configuration and LLM calls
- `app/visual/service.py` — visual evaluation orchestration
- `app/visual/scene.py` — procedural scene/reference logic
- `app/visual/store.py` — visual data persistence

## Important integration note
The running FastAPI application currently imports these modules from `RepoForge-AI-Backend/backend/app/visual/`. This repository is a source snapshot for a distinct AI-engine repo, not yet an independently installable Python package. The matching modules are intentionally retained in the backend repository so the existing application keeps working unchanged. If the hackathon requires the backend to consume this repository as a Git submodule/package, that is a separate integration change and should only be made if organizers require it.

## Provider configuration
Configure keys in the backend `.env` file (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`). Do not store real secrets in this repository.
>>>>>>> 7854532d730c47e697e1baa30ab067baa5b01d22
