"""Run Harbor NOP and Oracle agents on every packaged task and store the evidence.

    python scripts/run_harbor_evidence.py                # all generated tasks
    python scripts/run_harbor_evidence.py click task-01  # one task

Expectation for a good task: NOP (does nothing) must NOT pass the tests, Oracle (applies the
reference solution) MUST pass. The command is configurable because Harbor's CLI flags differ
between versions:   HARBOR_RUN_CMD="harbor run -p {path} -a {agent}"
Logs go to evidence/<repo>/<task>/{nop,oracle}.log and a summary to evidence/SUMMARY.md.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "generated_tasks"
EVIDENCE = ROOT / "evidence"
CMD = os.getenv("HARBOR_RUN_CMD", "harbor run -p {path} -a {agent}")
TIMEOUT = int(os.getenv("HARBOR_TIMEOUT", "3600"))


def find_rewards(obj) -> list[float]:
    """Collect numeric values under any key called reward/rewards (shape differs by version)."""
    found: list[float] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in {"reward", "rewards", "mean", "mean_reward"} and isinstance(v, (int, float)):
                found.append(float(v))
            else:
                found += find_rewards(v)
    elif isinstance(obj, list):
        for v in obj:
            found += find_rewards(v)
    return found


def snapshot() -> dict[Path, int]:
    return {p: p.stat().st_mtime_ns for p in ROOT.glob("jobs/*/result.json")}


def new_result(before: dict[Path, int]) -> Path | None:
    """A result file that did not exist before the run, or changed during it."""
    hits = [p for p, m in snapshot().items() if before.get(p) != m]
    return max(hits, key=lambda p: p.stat().st_mtime_ns) if hits else None


def run_agent(task_path: Path, agent: str, log: Path) -> dict:
    cmd = shlex.split(CMD.format(path=str(task_path), agent=agent))
    before = snapshot()
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=TIMEOUT)
        code, output = p.returncode, p.stdout + "\n" + p.stderr
    except FileNotFoundError:
        detail = f"command not found: {cmd[0]}"
        log.write_text(f"$ {' '.join(cmd)}\n\nERROR: {detail}\n", encoding="utf-8")
        return {"agent": agent, "verdict": "ERROR", "detail": detail}
    except subprocess.TimeoutExpired as exc:
        detail = f"timeout after {TIMEOUT}s"
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")
        partial = stdout + "\n" + stderr
        log.write_text(f"$ {' '.join(cmd)}\n\nERROR: {detail}\n{partial}", encoding="utf-8")
        return {"agent": agent, "verdict": "ERROR", "detail": detail}
    log.write_text(f"$ {' '.join(cmd)}\nexit code: {code}\n\n{output}", encoding="utf-8")
    if code != 0:
        return {
            "agent": agent,
            "verdict": "ERROR",
            "exit": code,
            "detail": f"Harbor command exited with status {code}; inspect {log}",
        }
    rewards: list[float] = []
    result = new_result(before)
    if result:
        try:
            rewards = find_rewards(json.loads(result.read_text(encoding="utf-8")))
        except ValueError:
            pass
    passed = (max(rewards) >= 1.0) if rewards else None
    return {"agent": agent, "exit": code, "rewards": rewards, "passed": passed, "result": str(result) if result else None}


def judge(nop: dict, oracle: dict) -> str:
    if "verdict" in nop or "verdict" in oracle:
        return "ERROR"
    if nop["passed"] is None or oracle["passed"] is None:
        return "UNKNOWN (reward not found; read the logs)"
    return "GOOD" if (not nop["passed"] and oracle["passed"]) else "BAD"


def main() -> int:
    only = sys.argv[1:]
    pkgs = sorted(TASKS.glob("*/task-*/harbor_task"))
    if len(only) >= 1:
        pkgs = [p for p in pkgs if p.parent.parent.name == only[0] and (len(only) < 2 or p.parent.name == only[1])]
    if not pkgs:
        print("No packaged tasks found in generated_tasks/. Run scripts/run_pipeline.py first.", file=sys.stderr)
        return 2
    rows = []
    for pkg in pkgs:
        repo, task = pkg.parent.parent.name, pkg.parent.name
        out = EVIDENCE / repo / task
        out.mkdir(parents=True, exist_ok=True)
        print(f"==> {repo}/{task}", flush=True)
        nop = run_agent(pkg, "nop", out / "nop.log")
        oracle = run_agent(pkg, "oracle", out / "oracle.log")
        verdict = judge(nop, oracle)
        print(f"    NOP={nop.get('passed', nop.get('detail'))}  ORACLE={oracle.get('passed', oracle.get('detail'))}  -> {verdict}")
        rows.append((repo, task, nop, oracle, verdict))
    lines = ["# Harbor evidence", "", "| Repo | Task | NOP passed | Oracle passed | Verdict |", "|---|---|---|---|---|"]
    for repo, task, nop, oracle, verdict in rows:
        lines.append(f"| {repo} | {task} | {nop.get('passed', nop.get('detail'))} | {oracle.get('passed', oracle.get('detail'))} | {verdict} |")
    lines += ["", "GOOD = NOP fails and Oracle passes. Logs: evidence/<repo>/<task>/."]
    (EVIDENCE / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSummary written to {EVIDENCE / 'SUMMARY.md'}")
    return 0 if all(r[4] == "GOOD" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
