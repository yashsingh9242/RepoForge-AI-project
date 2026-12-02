"""Drive the whole RepoForge pipeline through the running API.

Usage (backend must be running, Docker + OPENAI_API_KEY configured):
    python scripts/run_pipeline.py click            # repository id from /api/repositories
    python scripts/run_pipeline.py click --tasks 5 --api http://localhost:8000

Stops at the first failing step and prints the error, so you can fix it and re-run
(finished steps are cheap to repeat). Uses only httpx (already in requirements.txt).
"""
from __future__ import annotations

import argparse
import sys
import time

import httpx


class StepError(RuntimeError):
    pass


def call(client: httpx.Client, method: str, path: str, body: dict | None = None) -> dict:
    r = client.request(method, path, json=body)
    try:
        data = r.json()
    except ValueError:
        data = {"detail": r.text[:300]}
    if r.status_code >= 400:
        raise StepError(f"{method} {path} -> {r.status_code}: {data.get('detail', data)}")
    return data


def wait_job(client: httpx.Client, data: dict, timeout: int) -> dict:
    job = data.get("job")
    if not job:
        return data
    job_id = job["job_id"]
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = call(client, "GET", f"/api/jobs/{job_id}")["job"]
        if job["status"] == "completed":
            return job
        if job["status"] == "failed":
            raise StepError(f"job {job_id} failed: {job.get('error')}")
        time.sleep(3)
    raise StepError(f"job {job_id} timed out after {timeout}s")


def step(name: str, fn):
    print(f"\n==> {name}", flush=True)
    result = fn()
    print("    ok", flush=True)
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repository_id")
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--tasks", type=int, default=5, help="how many task-NN to process")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds per job")
    a = ap.parse_args()
    repo = {"repository_id": a.repository_id}

    with httpx.Client(base_url=a.api, timeout=60) as c:
        job = lambda method, path, body=None: wait_job(c, call(c, method, path, body), a.timeout)  # noqa: E731
        try:
            step("health", lambda: call(c, "GET", "/api/health"))
            step("clone repository", lambda: job("POST", "/api/repositories/clone", repo))
            step("analyse repository", lambda: job("POST", "/api/repositories/analyze", repo))
            step("pin baseline", lambda: job("POST", "/api/baselines/pin", repo))
            step("validate baseline (Docker)", lambda: job("POST", "/api/baselines/validate", repo))
            step("generate tasks (OpenAI)", lambda: job("POST", "/api/repoforge/tasks/generate", repo))
            step("quality evaluation", lambda: call(c, "POST", "/api/quality/evaluate", repo))
            for n in range(1, a.tasks + 1):
                body = {**repo, "task_id": f"task-{n:02d}"}
                tid = body["task_id"]
                step(f"{tid}: solution", lambda b=body: job("POST", "/api/solutions/generate", b))
                step(f"{tid}: tests", lambda b=body: job("POST", "/api/tests/generate", b))
                step(f"{tid}: package", lambda b=body: job("POST", "/api/packaging/create", b))
                step(f"{tid}: structural validation", lambda b=body: job("POST", "/api/validation/run", b))
                step(f"{tid}: harbor package validation", lambda b=body: job("POST", "/api/harbor-validation/run", b))
                step(f"{tid}: report", lambda b=body: job("POST", "/api/repoforge/reports/generate", b))
        except StepError as exc:
            print(f"\nFAILED: {exc}", file=sys.stderr)
            return 1
    print("\nPipeline finished. Task packages are in generated_tasks/. Now run Harbor NOP/Oracle on them (see README).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
