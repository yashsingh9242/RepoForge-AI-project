#!/bin/sh
# One command: pre-flight -> full Harbor-task pipeline -> NOP/Oracle evidence.
# Needs: backend running on :8000 (uvicorn app.main:app), Docker, Harbor 0.25.x, OPENAI_API_KEY.
set -e
REPO="${1:-click}"
python scripts/doctor.py
python scripts/run_pipeline.py "$REPO" --tasks "${2:-5}"
python scripts/run_harbor_evidence.py "$REPO"
echo "Done. See evidence/SUMMARY.md and generated_tasks/$REPO/"
