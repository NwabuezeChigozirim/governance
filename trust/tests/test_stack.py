"""S1.3: the stack step (STK-01, STK-02)."""

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TRUST = Path(__file__).resolve().parents[1]
SCRIPTS = TRUST / "scripts"
SAMPLES = Path(__file__).resolve().parent / "samples"
PYTHON_REPO = SAMPLES / "stack" / "python"
TS_REPO = SAMPLES / "stack" / "typescript"
IDEA = SAMPLES / "idea" / "plan" / "plan.json"
FSD_PLAN = SAMPLES / "fsd" / "plan" / "plan.json"
OWN_PLAN = TRUST.parent / "plan" / "plan.json"
SKILL = TRUST / "skills" / "stack" / "SKILL.md"

sys.path.insert(0, str(SCRIPTS))
import plan as planlib  # noqa: E402
import stack as stacklib  # noqa: E402


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", str(SCRIPTS / script), *args],
                          capture_output=True, text=True, encoding="utf-8")


def as_table(stack: list[dict]) -> dict[str, str]:
    return {item["choice"]: item["decision"] for item in stack}


class ReadingExistingCode(unittest.TestCase):
    """STK-02: the stack is read from the repo; the owner has nothing to answer."""

    def test_python_repo(self) -> None:
        self.assertEqual(as_table(stacklib.read(PYTHON_REPO)), {
            "Language": "Python >=3.11",
            "Framework": "FastAPI",
            "Packages": "uv",
            "Tests": "pytest",
            "CI": "GitHub Actions",
        })

    def test_typescript_repo(self) -> None:
        self.assertEqual(as_table(stacklib.read(TS_REPO)), {
            "Language": "TypeScript 5.4.5",
            "Runtime": "Node.js >=20",
            "Framework": "React",
            "Packages": "pnpm",
            "Tests": "Vitest",
        })

    def test_every_entry_says_where_it_was_read(self) -> None:
        for repo in (PYTHON_REPO, TS_REPO):
            for item in stacklib.read(repo):
                self.assertTrue(item["why"], item)

    def test_repo_with_both_names_the_second_language(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            shutil.copytree(TS_REPO, repo, dirs_exist_ok=True)
            (repo / "requirements.txt").write_text("django==5.0\n", encoding="utf-8")
            (repo / "manage.py").write_text("", encoding="utf-8")
            table = as_table(stacklib.read(repo))
        self.assertEqual(table["Language"], "TypeScript 5.4.5")
        self.assertEqual(table["Second language"], "Python")
        self.assertEqual(table["Framework (Python)"], "Django")
        self.assertEqual(table["Packages (Python)"], "pip")

    def test_installed_packages_are_not_read_as_the_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "node_modules" / "x").mkdir(parents=True)
            (Path(tmp) / "node_modules" / "x" / "build.py").write_text("", encoding="utf-8")
            self.assertEqual(stacklib.read(Path(tmp)), [])

    def test_record_writes_it_into_the_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "plan.json"
            target.write_text(IDEA.read_text(encoding="utf-8"), encoding="utf-8")
            result = run("stack.py", "record", str(PYTHON_REPO), str(target))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Recorded the stack read from the repo", result.stdout)
            saved = planlib.load(target)
        self.assertEqual(saved["stack_origin"], "read")
        self.assertEqual(saved["stack"], stacklib.read(PYTHON_REPO))
        self.assertNotIn("stack_accepted", saved)
        self.assertEqual(planlib.check_stack(saved), [], "a read stack needs no owner answer")


class NewWork(unittest.TestCase):
    """STK-01: an empty repo gets a recommendation with alternatives that the owner accepts."""

    def test_empty_repo_is_new_work(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(stacklib.read(Path(tmp)), [])
            result = run("stack.py", "read", tmp)
        self.assertEqual(result.returncode, stacklib.NEW_WORK)
        self.assertIn("new work. Recommend a stack with alternatives", result.stdout)

    def test_record_refuses_nothing_to_read(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "plan" / "plan.json"
            target.parent.mkdir()
            target.write_text(IDEA.read_text(encoding="utf-8"), encoding="utf-8")
            before = target.read_text(encoding="utf-8")
            result = run("stack.py", "record", tmp, str(target))
            self.assertEqual(result.returncode, stacklib.NEW_WORK)
            self.assertEqual(target.read_text(encoding="utf-8"), before)

    def test_idea_sample_holds_an_accepted_recommendation(self) -> None:
        plan = planlib.load(IDEA)
        self.assertEqual(plan["stack_origin"], "recommended")
        self.assertRegex(plan["stack_accepted"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertTrue(any(item.get("alternatives") for item in plan["stack"]))
        self.assertEqual(planlib.check(plan, IDEA.parent), [])
        interview = (SAMPLES / "idea" / "interview.md").read_text(encoding="utf-8")
        self.assertIn("## Step 3: Stack", interview)

    def test_renders_with_its_alternatives(self) -> None:
        result = run("plan.py", "render", str(IDEA))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("# Stack", result.stdout)
        self.assertIn("accepted by the owner on", result.stdout)
        self.assertIn("| Choice | Decision | Why | Alternatives weighed |", result.stdout)
        self.assertIn("A native phone app", result.stdout)

    def test_cli_says_the_stack_is_recorded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan = planlib.load(IDEA)
            del plan["waves"]
            target = Path(tmp) / "plan.json"
            target.write_text(json.dumps(plan), encoding="utf-8")
            self.assertIn("and the stack is recorded", run("plan.py", "check", str(target)).stdout)

    def test_own_plan_records_its_accepted_stack(self) -> None:
        plan = planlib.load(OWN_PLAN)
        self.assertEqual(plan["stack_origin"], "recommended")
        self.assertEqual(planlib.check_stack(plan), [])


class CheckingTheStack(unittest.TestCase):
    def setUp(self) -> None:
        self.plan = planlib.load(IDEA)

    def problems(self) -> list[str]:
        return planlib.check_stack(self.plan)

    def test_unaccepted_recommendation_fails(self) -> None:
        del self.plan["stack_accepted"]
        self.assertTrue(any("isn't accepted yet" in p for p in self.problems()))

    def test_recommendation_without_alternatives_fails(self) -> None:
        for item in self.plan["stack"]:
            item.pop("alternatives", None)
        self.assertTrue(any("names the alternatives" in p for p in self.problems()))

    def test_unknown_origin_fails(self) -> None:
        self.plan["stack_origin"] = "guessed"
        self.assertTrue(any("where it came from" in p for p in self.problems()))

    def test_incomplete_entry_and_repeat_fail(self) -> None:
        self.plan["stack"].append({"choice": "Hosting", "decision": "Netlify", "why": "x"})
        self.plan["stack"].append({"choice": "Database"})
        found = self.problems()
        self.assertTrue(any("decides \"Hosting\" twice" in p for p in found))
        self.assertTrue(any("number 6 needs a choice, a decision and why" in p for p in found))

    def test_empty_stack_fails(self) -> None:
        self.plan["stack"] = []
        self.assertEqual(self.problems(), ["The stack is empty. Record at least the language."])

    def test_no_stack_is_fine_until_part_2(self) -> None:
        plan = planlib.load(FSD_PLAN)
        for key in ("waves", "stack", "stack_origin", "stack_accepted"):
            plan.pop(key)
        self.assertEqual(planlib.check_stack(plan), [])
        plan["waves"] = []
        self.assertTrue(any("has no stack" in p for p in planlib.check_stack(plan)))

    def test_part_2_without_a_stack_fails_the_whole_check(self) -> None:
        plan = copy.deepcopy(planlib.load(OWN_PLAN))
        for key in ("stack", "stack_origin", "stack_accepted"):
            plan.pop(key)
        self.assertIn("The plan has no stack. Step 3 records it before part 2 is drafted.", planlib.check(plan))


class TheSkill(unittest.TestCase):
    def setUp(self) -> None:
        self.text = SKILL.read_text(encoding="utf-8")

    def test_frontmatter(self) -> None:
        self.assertRegex(self.text, r"^---\nname: stack\ndescription: \"[^\"]+\"\n---\n")

    def test_states_the_rules(self) -> None:
        for rule in (
            "Ask nothing: the code already decided",        # STK-02
            "weigh one or two real alternatives",            # STK-01
            "through the question tool",                     # PTH-03
            "recommendation first",                          # PTH-03
            "record theirs, not yours",                      # STK-01
            "plan.py check",
        ):
            self.assertIn(rule, self.text)

    def test_commands_it_names_exist(self) -> None:
        for command in set(re.findall(r"scripts/stack\.py (\w+)", self.text)):
            self.assertIn(command, ("read", "record"))
        for command in set(re.findall(r"scripts/plan\.py (\w+)", self.text)):
            self.assertIn(command, ("init", "check", "render"))


if __name__ == "__main__":
    unittest.main()
