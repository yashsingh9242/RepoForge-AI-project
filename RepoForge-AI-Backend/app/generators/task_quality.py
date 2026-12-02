
import json
import re
from pathlib import Path
from difflib import SequenceMatcher
from collections import Counter

from app.repository.clone import APPROVED_REPOSITORIES


BASE_DIR = Path(__file__).resolve().parents[2]

GENERATED_TASKS_DIR = BASE_DIR / "generated_tasks"
WORKSPACE_DIR = BASE_DIR / "workspace"


class TaskQualityError(Exception):
    pass


VAGUE_WORDS = {
    "improve",
    "enhance",
    "optimize",
    "better",
    "update",
    "fix",
    "manage",
    "handle",
    "support"
}

GENERIC_TITLES = {
    "add feature",
    "new feature",
    "improve functionality",
    "update functionality",
    "enhance application"
}


def normalize_text(value: str) -> str:
    value = str(value or "").lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return " ".join(value.split())


def similarity(first: str, second: str) -> float:
    return SequenceMatcher(
        None,
        normalize_text(first),
        normalize_text(second)
    ).ratio()


def load_tasks(repository_id: str) -> list:
    task_file = GENERATED_TASKS_DIR / f"{repository_id}_tasks.json"

    if not task_file.is_file():
        raise TaskQualityError(
            "Generated tasks file does not exist."
        )

    try:
        data = json.loads(task_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise TaskQualityError(
            "Generated tasks JSON is invalid."
        ) from exc

    tasks = data.get("tasks", []) if isinstance(data, dict) else data

    if not isinstance(tasks, list):
        raise TaskQualityError(
            "Generated tasks must be a list."
        )

    return tasks


def load_repository_analysis(repository_id: str) -> dict:
    analysis_file = WORKSPACE_DIR / f"{repository_id}_analysis.json"

    if not analysis_file.is_file():
        raise TaskQualityError(
            "Repository analysis file does not exist."
        )

    try:
        return json.loads(
            analysis_file.read_text(encoding="utf-8")
        )
    except json.JSONDecodeError as exc:
        raise TaskQualityError(
            "Repository analysis JSON is invalid."
        ) from exc


def get_existing_symbols(analysis: dict) -> set:
    symbols = set()

    python_analysis = analysis.get("python_analysis", [])

    for file_data in python_analysis:
        for function in file_data.get("functions", []):
            symbols.add(normalize_text(function.get("name", "")))

        for class_data in file_data.get("classes", []):
            symbols.add(normalize_text(class_data.get("name", "")))

            for method in class_data.get("methods", []):
                symbols.add(normalize_text(method))

    return {symbol for symbol in symbols if symbol}


def task_text(task: dict) -> str:
    fields = [
        task.get("title", ""),
        task.get("description", ""),
        task.get("goal", "")
    ]

    requirements = task.get("requirements", [])
    acceptance = task.get("acceptance_criteria", [])

    if isinstance(requirements, list):
        fields.extend(requirements)
    else:
        fields.append(requirements)

    if isinstance(acceptance, list):
        fields.extend(acceptance)
    else:
        fields.append(acceptance)

    return normalize_text(" ".join(str(x) for x in fields))


def check_task_completeness(task: dict) -> list:
    issues = []

    title = str(task.get("title", "")).strip()
    description = str(task.get("description", "")).strip()
    goal = str(task.get("goal", "")).strip()

    requirements = task.get("requirements", [])
    acceptance = task.get("acceptance_criteria", [])

    if len(title) < 10:
        issues.append("Task title is too short.")

    if normalize_text(title) in GENERIC_TITLES:
        issues.append("Task title is too generic.")

    if len(description) < 30:
        issues.append("Task description is too short.")

    if len(goal) < 20:
        issues.append("Task goal is unclear or incomplete.")

    if not isinstance(requirements, list) or len(requirements) < 2:
        issues.append(
            "At least two clear requirements are needed."
        )

    if not isinstance(acceptance, list) or len(acceptance) < 2:
        issues.append(
            "At least two acceptance criteria are needed."
        )

    combined = normalize_text(
        f"{title} {description} {goal}"
    )

    vague_found = [
        word for word in VAGUE_WORDS
        if word in combined.split()
    ]

    if len(vague_found) >= 3:
        issues.append(
            "Task contains too many vague action words."
        )

    return issues


def check_existing_functionality(task: dict, symbols: set) -> list:
    issues = []

    title = normalize_text(task.get("title", ""))
    goal = normalize_text(task.get("goal", ""))

    for symbol in symbols:
        if len(symbol) < 4:
            continue

        if symbol == title or symbol == goal:
            issues.append(
                f"Task may duplicate an existing symbol: {symbol}"
            )

        elif f" {symbol} " in f" {title} ":
            issues.append(
                f"Task title references existing symbol: {symbol}"
            )

    return issues


def check_duplicates(tasks: list) -> list:
    duplicate_pairs = []

    for first_index in range(len(tasks)):
        for second_index in range(first_index + 1, len(tasks)):
            first_text = task_text(tasks[first_index])
            second_text = task_text(tasks[second_index])

            score = similarity(first_text, second_text)

            if score >= 0.72:
                duplicate_pairs.append({
                    "task_1": tasks[first_index].get("task_id"),
                    "task_2": tasks[second_index].get("task_id"),
                    "similarity": round(score, 3),
                    "reason": "Tasks have highly similar descriptions."
                })

    return duplicate_pairs


def check_unique_titles(tasks: list) -> list:
    titles = [
        normalize_text(task.get("title", ""))
        for task in tasks
    ]

    duplicates = [
        title
        for title, count in Counter(titles).items()
        if title and count > 1
    ]

    return duplicates


def evaluate_task_quality(repository_id: str) -> dict:
    if repository_id not in APPROVED_REPOSITORIES:
        raise TaskQualityError("Repository is not approved.")

    tasks = load_tasks(repository_id)
    analysis = load_repository_analysis(repository_id)

    symbols = get_existing_symbols(analysis)

    if len(tasks) != 5:
        raise TaskQualityError(
            f"Exactly 5 tasks are required. Found {len(tasks)}."
        )

    task_reports = []

    for index, task in enumerate(tasks, start=1):
        issues = check_task_completeness(task)

        existing_issues = check_existing_functionality(
            task,
            symbols
        )

        issues.extend(existing_issues)

        task_reports.append({
            "task_id": task.get(
                "task_id",
                f"task-{index:02d}"
            ),
            "title": task.get("title", ""),
            "status": "passed" if not issues else "needs_review",
            "issues": issues
        })

    duplicate_pairs = check_duplicates(tasks)
    duplicate_titles = check_unique_titles(tasks)

    for pair in duplicate_pairs:
        for report in task_reports:
            if report["task_id"] in (
                pair["task_1"],
                pair["task_2"]
            ):
                report["status"] = "needs_review"
                report["issues"].append(
                    "Potential duplicate task detected."
                )

    for report in task_reports:
        if normalize_text(report["title"]) in duplicate_titles:
            report["status"] = "needs_review"
            report["issues"].append(
                "Duplicate task title detected."
            )

    passed_count = sum(
        1 for report in task_reports
        if report["status"] == "passed"
    )

    result = {
        "repository_id": repository_id,
        "total_tasks": len(tasks),
        "passed_tasks": passed_count,
        "needs_review": len(tasks) - passed_count,
        "duplicate_pairs": duplicate_pairs,
        "task_reports": task_reports,
        "overall_status": (
            "passed"
            if passed_count == 5 and not duplicate_pairs
            else "needs_review"
        )
    }

    report_dir = GENERATED_TASKS_DIR / repository_id
    report_dir.mkdir(parents=True, exist_ok=True)

    report_file = report_dir / "quality_report.json"

    report_file.write_text(
        json.dumps(result, indent=4),
        encoding="utf-8"
    )

    return result