
import ast
import json
import tomllib

from pathlib import Path
from git import Repo, InvalidGitRepositoryError


IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    ".pytest_cache",
    ".mypy_cache"
}

MAX_FILES = 1000
MAX_FILE_SIZE = 200_000


def get_language(extension):
    languages = {
        ".py": "Python",
        ".js": "JavaScript",
        ".jsx": "JavaScript",
        ".ts": "TypeScript",
        ".tsx": "TypeScript",
        ".java": "Java",
        ".cpp": "C++",
        ".cc": "C++",
        ".h": "C/C++",
        ".hpp": "C++",
        ".go": "Go",
        ".rs": "Rust"
    }

    return languages.get(extension, "Other")


def get_repository_files(repository_path):
    files = []

    for path in repository_path.rglob("*"):
        if any(part in IGNORED_DIRS for part in path.parts):
            continue

        if path.is_file() and len(files) < MAX_FILES:
            try:
                relative_path = path.relative_to(repository_path)
                files.append(relative_path.as_posix())
            except ValueError:
                continue

    return sorted(files)


def analyze_python_file(file_path, relative_path):
    result = {
        "file": relative_path,
        "classes": [],
        "functions": [],
        "imports": [],
        "error": None
    }

    try:
        if file_path.stat().st_size > MAX_FILE_SIZE:
            result["error"] = "File too large to analyze"
            return result

        source = file_path.read_text(
            encoding="utf-8",
            errors="replace"
        )

        tree = ast.parse(source)

        for node in tree.body:

            if isinstance(node, ast.ClassDef):
                if not node.name.startswith("_"):
                    class_info = {
                        "name": node.name,
                        "methods": []
                    }

                    for child in node.body:
                        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            if not child.name.startswith("_"):
                                class_info["methods"].append(child.name)

                    result["classes"].append(class_info)

            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not node.name.startswith("_"):
                    result["functions"].append(node.name)

            elif isinstance(node, ast.Import):
                for alias in node.names:
                    result["imports"].append(alias.name)

            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    result["imports"].append(node.module)

    except (SyntaxError, OSError, UnicodeError) as error:
        result["error"] = str(error)

    return result


def analyze_dependencies(repository_path):
    dependencies = {
        "pyproject": [],
        "requirements": [],
        "package_json": [],
        "other_config_files": []
    }

    pyproject = repository_path / "pyproject.toml"

    if pyproject.exists():
        try:
            with pyproject.open("rb") as file:
                data = tomllib.load(file)

            project = data.get("project", {})

            dependencies["pyproject"] = (
                project.get("dependencies", [])
            )

            if not dependencies["pyproject"]:
                dependencies["pyproject"] = (
                    data.get("tool", {})
                    .get("poetry", {})
                    .get("dependencies", {})
                )

        except (OSError, tomllib.TOMLDecodeError):
            dependencies["pyproject"] = ["Unable to parse pyproject.toml"]

    requirements = repository_path / "requirements.txt"

    if requirements.exists():
        try:
            dependencies["requirements"] = [
                line.strip()
                for line in requirements.read_text(
                    encoding="utf-8",
                    errors="replace"
                ).splitlines()
                if line.strip() and not line.strip().startswith("#")
            ]
        except OSError:
            pass

    package_json = repository_path / "package.json"

    if package_json.exists():
        try:
            data = json.loads(
                package_json.read_text(encoding="utf-8")
            )

            dependencies["package_json"] = list(
                data.get("dependencies", {}).keys()
            )

        except (OSError, json.JSONDecodeError):
            dependencies["package_json"] = [
                "Unable to parse package.json"
            ]

    for config in [
        "pyproject.toml",
        "setup.py",
        "setup.cfg",
        "requirements.txt",
        "package.json",
        "Cargo.toml",
        "go.mod",
        "pom.xml"
    ]:
        if (repository_path / config).exists():
            dependencies["other_config_files"].append(config)

    return dependencies


def analyze_repository(repository_path):
    repository_path = Path(repository_path).resolve()

    if not repository_path.exists() or not repository_path.is_dir():
        raise ValueError("Repository directory does not exist")

    try:
        repo = Repo(repository_path)

        if repo.bare:
            raise ValueError("Invalid Git repository")

        commit_sha = repo.head.commit.hexsha

    except (InvalidGitRepositoryError, ValueError) as error:
        raise ValueError("A valid Git repository is required") from error

    files = get_repository_files(repository_path)

    file_counts = {}
    language_counts = {}
    directories = set()
    python_analysis = []
    test_files = []

    for relative_path in files:
        file_path = repository_path / relative_path
        extension = file_path.suffix.lower()

        file_counts[extension or "[no extension]"] = (
            file_counts.get(extension or "[no extension]", 0) + 1
        )

        language = get_language(extension)

        if language != "Other":
            language_counts[language] = (
                language_counts.get(language, 0) + 1
            )

        if file_path.parent != repository_path:
            directories.add(file_path.parent.as_posix())

        if (
            "test" in file_path.name.lower()
            or "tests" in file_path.parts
        ):
            test_files.append(relative_path)

        if extension == ".py":
            python_analysis.append(
                analyze_python_file(file_path, relative_path)
            )

    readme_files = [
        name for name in files
        if Path(name).name.lower().startswith("readme")
    ]

    return {
        "repository": repository_path.name,
        "commit_sha": commit_sha,
        "total_files": len(files),
        "file_limit_reached": len(files) >= MAX_FILES,
        "file_counts": file_counts,
        "language_counts": language_counts,
        "directory_structure": sorted(directories),
        "files": files,
        "readme_files": readme_files,
        "test_files": test_files,
        "python_analysis": python_analysis,
        "dependencies": analyze_dependencies(repository_path)
    }
