# RepoForge AI — Backend

FastAPI backend for the RepoForge AI application. The original backend application, API routes, validators, generators, tests, scripts, and configuration templates are retained. Runtime AI/LLM implementation remains here so the existing application continues to run without changing imports.

## Requirements
- Python 3.10+ (Python 3.11 recommended)
- pip
- Docker Desktop only for Harbor/baseline pipeline operations

## Setup and run (Windows PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

## Tests
```bash
pytest -v
```
Optional Harbor dependencies: `pip install -r requirements-harbor.txt`.

## Environment
Set provider API keys in `.env` only when needed. Never commit `.env`; `.env.example` contains placeholders. The procedural demo mode can run without an LLM key.

## AI engine repository
`RepoForge-AI-AI-Engine` is provided as a separately browsable snapshot of the AI/visual engine modules. To preserve current runtime behavior, the canonical executable copies and imports remain in this backend repository.
