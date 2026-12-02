@echo off
setlocal
set REPO=%1
if "%REPO%"=="" set REPO=click
python scripts\doctor.py || exit /b 1
python scripts\run_pipeline.py %REPO% --tasks 5 || exit /b 1
python scripts\run_harbor_evidence.py %REPO%
echo Done. See evidence\SUMMARY.md
