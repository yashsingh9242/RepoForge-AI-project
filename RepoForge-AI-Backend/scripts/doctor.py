"""Pre-flight check: run this before the pipeline so failures are clear and early.

    python scripts/doctor.py
Exit code 1 if something blocking is missing.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass

problems: list[str] = []


def report(ok: bool, label: str, detail: str = "", blocking: bool = True):
    mark = "OK  " if ok else ("FAIL" if blocking else "WARN")
    print(f"[{mark}] {label}" + (f" - {detail}" if detail else ""))
    if not ok and blocking:
        problems.append(label)


def run(cmd: list[str]) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


report(sys.version_info >= (3, 11), "Python >= 3.11 (tomllib required)", sys.version.split()[0])
report(shutil.which("git") is not None, "git on PATH")

if shutil.which("docker"):
    code, out = run(["docker", "info", "--format", "{{.ServerVersion}}"])
    report(code == 0, "Docker daemon reachable", out.splitlines()[0] if out else "")
else:
    report(False, "Docker installed")

if shutil.which("harbor"):
    code, out = run(["harbor", "--version"])
    report(code == 0 and "0.25" in out, "Harbor 0.25.x", out.splitlines()[0] if out else "no output")
else:
    report(False, "Harbor CLI installed", "pip install -r requirements-harbor.txt")

key = os.getenv("OPENAI_API_KEY", "").strip()
report(bool(key) and not key.startswith("replace_with"), "OPENAI_API_KEY set (needed for task/solution/test generation)")

for name, env in [("Anthropic", "ANTHROPIC_API_KEY"), ("Gemini", "GEMINI_API_KEY"), ("OpenRouter", "OPENROUTER_API_KEY")]:
    report(bool(os.getenv(env, "").strip()), f"{name} key ({env})", "optional: model falls back to offline baseline", blocking=False)

for mod in ["fastapi", "uvicorn", "httpx", "git", "docker", "PIL", "openai"]:
    try:
        __import__(mod)
        report(True, f"python module {mod}")
    except ImportError:
        report(False, f"python module {mod}", "pip install -r requirements.txt")

print()
if problems:
    print("Blocking problems:", ", ".join(problems))
    sys.exit(1)
print("All blocking checks passed.")
