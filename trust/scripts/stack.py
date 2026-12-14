"""Read the stack of existing code, and record a stack in the plan.

Step 3 of Trust. Existing code already has a stack: this script reads it from
the repo's own files, so the owner has nothing to answer. An empty repo is new
work: the script says so, and the agent recommends a stack with alternatives,
judged against part 1, for the owner to accept or change.

    python stack.py read   <repo>                      show what the repo is built with
    python stack.py record <repo> <plan.json>          read it and record it in the plan

`read` exits 0 when it found a stack, 3 when the repo holds no code yet (new work).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # Python 3.10
    tomllib = None

NEW_WORK = 3

# Folders that never say what a project is built with.
SKIP = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build", ".tox", ".mypy_cache", "plan"}

# package.json dependencies worth naming, in the order they are reported.
FRAMEWORKS = {
    "next": "Next.js", "react": "React", "vue": "Vue", "svelte": "Svelte", "@angular/core": "Angular",
    "express": "Express", "fastify": "Fastify", "@nestjs/core": "NestJS", "hono": "Hono",
}
JS_TESTS = {"vitest": "Vitest", "jest": "Jest", "mocha": "Mocha", "@playwright/test": "Playwright"}
PY_FRAMEWORKS = {"django": "Django", "flask": "Flask", "fastapi": "FastAPI"}
LOCKFILES = (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "Yarn"), ("bun.lockb", "Bun"), ("package-lock.json", "npm"))


def _files(repo: Path, suffixes: tuple[str, ...]) -> list[Path]:
    found = []
    for path in repo.rglob("*"):
        if any(part in SKIP for part in path.relative_to(repo).parts[:-1]):
            continue
        if path.is_file() and path.suffix in suffixes:
            found.append(path)
    return found


def _entry(choice: str, decision: str, why: str) -> dict:
    return {"choice": choice, "decision": decision, "why": why}


def _python_deps(repo: Path) -> tuple[set[str], str | None, str | None]:
    """Dependency names, the Python version asked for, and the file it came from."""
    names: set[str] = set()
    version = source = None
    pyproject = repo / "pyproject.toml"
    if pyproject.is_file():
        text = pyproject.read_text(encoding="utf-8", errors="replace")
        data = {}
        if tomllib:
            try:
                data = tomllib.loads(text)
            except tomllib.TOMLDecodeError:
                data = {}
        project = data.get("project") or {}
        version = project.get("requires-python")
        if version is None:
            match = re.search(r'requires-python\s*=\s*"([^"]+)"', text)
            version = match.group(1) if match else None
        deps = list(project.get("dependencies") or [])
        for group in (project.get("optional-dependencies") or {}).values():
            deps += group
        for group in (data.get("dependency-groups") or {}).values():
            deps += [d for d in group if isinstance(d, str)]
        if not data:
            deps += re.findall(r'"([A-Za-z0-9_.\-]+)[^"]*"', text)
        names |= {re.split(r"[\s\[<>=!~;]", d, maxsplit=1)[0].lower() for d in deps if isinstance(d, str)}
        source = "pyproject.toml"
    for name in ("requirements.txt", "requirements-dev.txt", "dev-requirements.txt"):
        path = repo / name
        if path.is_file():
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.split("#", 1)[0].strip()
                if line and not line.startswith("-"):
                    names.add(re.split(r"[\s\[<>=!~;]", line, maxsplit=1)[0].lower())
            source = source or name
    return names, version, source


def _python(repo: Path) -> list[dict]:
    code = _files(repo, (".py",))
    deps, version, source = _python_deps(repo)
    if not code and not source:
        return []
    found = []
    language = f"Python {version}" if version else "Python"
    why = f"Read from {source}" if version else f"{len(code)} Python file{'s' if len(code) != 1 else ''} in the repo"
    found.append(_entry("Language", language, why))
    frameworks = [label for name, label in PY_FRAMEWORKS.items() if name in deps]
    if frameworks:
        found.append(_entry("Framework", ", ".join(frameworks), f"Listed in {source}"))
    if (repo / "uv.lock").is_file():
        found.append(_entry("Packages", "uv", "uv.lock is in the repo"))
    elif (repo / "poetry.lock").is_file():
        found.append(_entry("Packages", "Poetry", "poetry.lock is in the repo"))
    elif source:
        found.append(_entry("Packages", "pip", f"Dependencies are listed in {source}"))
    if "pytest" in deps or (repo / "pytest.ini").is_file() or (repo / "conftest.py").is_file():
        found.append(_entry("Tests", "pytest", "pytest is set up in the repo"))
    elif any(p.name.startswith("test") for p in code):
        found.append(_entry("Tests", "Python's built-in unittest", "Test files with no test package listed"))
    return found


def _node(repo: Path) -> list[dict]:
    package = repo / "package.json"
    if not package.is_file():
        return []
    try:
        data = json.loads(package.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        data = {}
    deps = {**(data.get("dependencies") or {}), **(data.get("devDependencies") or {})}
    found = []
    if "typescript" in deps or (repo / "tsconfig.json").is_file():
        version = deps.get("typescript")
        why = "tsconfig.json and package.json" if (repo / "tsconfig.json").is_file() else "TypeScript is listed in package.json"
        found.append(_entry("Language", f"TypeScript {version.lstrip('^~')}" if version else "TypeScript", why))
    else:
        found.append(_entry("Language", "JavaScript", "package.json with no TypeScript"))
    engine = (data.get("engines") or {}).get("node")
    found.append(_entry("Runtime", f"Node.js {engine}" if engine else "Node.js", "package.json"))
    frameworks = [label for name, label in FRAMEWORKS.items() if name in deps]
    if "Next.js" in frameworks and "React" in frameworks:
        frameworks.remove("React")  # Next.js is React; naming both says nothing more.
    if frameworks:
        found.append(_entry("Framework", ", ".join(frameworks), "Listed in package.json"))
    for lockfile, manager in LOCKFILES:
        if (repo / lockfile).is_file():
            found.append(_entry("Packages", manager, f"{lockfile} is in the repo"))
            break
    tests = [label for name, label in JS_TESTS.items() if name in deps]
    if tests:
        found.append(_entry("Tests", ", ".join(tests), "Listed in package.json"))
    return found


def _ci(repo: Path) -> list[dict]:
    workflows = repo / ".github" / "workflows"
    if workflows.is_dir() and any(workflows.glob("*.y*ml")):
        return [_entry("CI", "GitHub Actions", ".github/workflows")]
    return []


def read(repo: Path) -> list[dict]:
    """The stack the repo's own files show. Empty means no code yet: new work."""
    repo = Path(repo)
    node, python = _node(repo), _python(repo)
    if not node and not python:
        return []
    if node and python:
        # Node is named first; Python's rows say they are Python's.
        python = [{**item, "choice": "Second language" if item["choice"] == "Language" else f"{item['choice']} (Python)"}
                  for item in python]
    found = node + python
    return found + _ci(repo)


# --------------------------------------------------------------------------- command line

USAGE = "usage: stack.py read <repo>\n       stack.py record <repo> <plan.json>"


def _show(stack: list[dict]) -> str:
    width = max(len(s["choice"]) for s in stack)
    return "\n".join(f"  {s['choice']:<{width}}  {s['decision']}  ({s['why']})" for s in stack)


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    if not argv or argv[0] not in ("read", "record") or len(argv) != (2 if argv[0] == "read" else 3):
        print(USAGE, file=sys.stderr)
        return 2
    repo = Path(argv[1])
    if not repo.is_dir():
        print(f"{repo} isn't a folder.", file=sys.stderr)
        return 2
    stack = read(repo)
    if not stack:
        print("No code here yet, so this is new work. Recommend a stack with alternatives, judged against part 1, "
              "and record the one the owner accepts.")
        return NEW_WORK
    if argv[0] == "read":
        print("This repo is built with:\n" + _show(stack))
        return 0
    target = Path(argv[2])
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import plan as planlib

    try:
        plan = planlib.load(target)
    except planlib.PlanError as exc:
        print(exc, file=sys.stderr)
        return 2
    plan["stack"] = stack
    plan["stack_origin"] = "read"
    plan.pop("stack_accepted", None)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Recorded the stack read from the repo in {target}:\n" + _show(stack))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
