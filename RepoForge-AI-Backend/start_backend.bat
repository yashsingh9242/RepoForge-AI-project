@echo off
if not exist .venv (
  py -3.11 -m venv .venv 2>nul || python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env copy .env.example .env
echo Starting RepoForge AI Backend on http://localhost:8000 ...
uvicorn app.main:app --reload --port 8000
