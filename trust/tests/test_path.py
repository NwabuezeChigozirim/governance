"""S1.5: the path and /next while planning (PTH-01, PTH-02, PTH-05, NXT-02, GH-01)."""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

TRUST = Path(__file__).resolve().parents[1]
SCRIPTS = TRUST / "scripts"
SAMPLES = Path(__file__).resolve().parent / "samples"
IDEA = SAMPLES / "idea" / "plan" / "plan.json"
FSD_PLAN = SAMPLES / "fsd" / "plan" / "plan.json"
FSD_DOC = SAMPLES / "fsd" / "plan" / "fsd.md"
PYTHON_REPO = SAMPLES / "stack" / "python"
PLANNING_SCRIPTS = ("plan.py", "fsd.py", "stack.py", "where.py")

sys.path.insert(0, str(SCRIPTS))
import plan as planlib  # noqa: E402
import stack as stacklib  # noqa: E402
import where as wherelib  # noqa: E402


def write(folder: Path, plan: dict) -> Path:
    target = folder / "plan.json"
    target.write_text(json.dumps(plan), encoding="utf-8")
    return target


def without(plan: dict, *keys: str) -> dict:
    return {k: v for k, v in plan.items() if k not in keys}


class WhereYouAre(unittest.TestCase):
    """/next is right at each of steps 1 to 4, read from the plan file alone."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.full = planlib.load(IDEA)

    def at(self, plan: dict | None) -> dict:
        path = write(self.tmp, plan) if plan is not None else self.tmp / "plan.json"
        return wherelib.where(path)

    def test_no_plan_yet_is_step_1(self) -> None:
        position = self.at(None)
        self.assertEqual(position["line"], "Step 1 of 5 · Describe")
        self.assertEqual(position["skill"], "describe")
        self.assertIn("what you want to build", position["you"])

    def test_part_1_with_gaps_is_still_step_1(self) -> None:
        plan = without(self.full, "part1_confirmed", "stack", "stack_origin", "stack_accepted", "waves")
        plan["part1"] = {**plan["part1"], "problem": "", "who": []}
        position = self.at(plan)
        self.assertEqual(position["line"], "Step 1 of 5 · Describe · 2 gaps left in part 1")
        self.assertEqual(position["you"], "Answer the questions Trust asks.")

    def test_part_1_waiting_for_the_owner_is_step_2(self) -> None:
        position = self.at(without(self.full, "part1_confirmed", "stack", "stack_origin", "stack_accepted", "waves"))
        self.assertEqual(position["line"], "Step 2 of 5 · Plan, part 1: What we're building · 7 requirements")
        self.assertIn("Read part 1 and say whether it's right", position["you"])

    def test_confirmed_part_1_is_step_3(self) -> None:
        position = self.at(without(self.full, "stack", "stack_origin", "stack_accepted", "waves"))
        self.assertEqual(position["line"], "Step 3 of 5 · Stack")
        self.assertEqual(position["skill"], "stack")

    def test_a_recommendation_not_yet_accepted_waits_for_the_owner(self) -> None:
        position = self.at(without(self.full, "stack_accepted", "waves"))
        self.assertEqual(position["line"], "Step 3 of 5 · Stack · waiting for you")
        self.assertEqual(position["you"], "Accept or change the recommended stack.")

    def test_recorded_stack_is_step_4(self) -> None:
        position = self.at(without(self.full, "waves"))
        self.assertEqual(position["line"], "Step 4 of 5 · Plan, part 2: How we'll build it · drafting")
        self.assertEqual(position["skill"], "waves")
        self.assertEqual(position["you"], "Nothing yet.")

    def test_a_draft_with_problems_is_still_being_drafted(self) -> None:
        plan = json.loads(json.dumps(self.full))
        plan["waves"][0]["exit_demo"] = ""
        position = self.at(plan)
        self.assertEqual(position["line"], "Step 4 of 5 · Plan, part 2: How we'll build it · drafting, 1 problem to fix")

    def test_a_plan_that_passes_waits_for_approval(self) -> None:
        position = self.at(self.full)
        self.assertEqual(position["line"],
                         "Step 4 of 5 · Plan, part 2: How we'll build it · plan ready: 3 waves, 6 slices, 7 requirements")
        self.assertEqual(position["you"], "Read the plan. If it's right, type /approve plan.")

    def test_an_unreadable_plan_says_so(self) -> None:
        (self.tmp / "plan.json").write_text("{not json", encoding="utf-8")
        self.assertIn("can't be read", wherelib.where(self.tmp / "plan.json")["line"])

    def test_the_fsd_sample_works_out_the_same_way(self) -> None:
        self.assertIn("plan ready: 3 waves, 7 slices, 10 requirements", wherelib.where(FSD_PLAN)["line"])

    def test_cli_prints_the_step_line_then_you_and_next(self) -> None:
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "where.py"), str(IDEA)],
                                capture_output=True, text=True, encoding="utf-8")
        lines = result.stdout.splitlines()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(lines[0].startswith("Step 4 of 5 · "))
        self.assertTrue(lines[1].startswith("You: "))
        self.assertTrue(lines[2].startswith("Next: "))
        self.assertEqual(lines[3], "Skill: waves")
        as_json = subprocess.run([sys.executable, "-B", str(SCRIPTS / "where.py"), str(IDEA), "--json"],
                                 capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(json.loads(as_json.stdout)["step"], 4)

    def test_cli_defaults_to_plan_json_in_the_repo(self) -> None:
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "where.py")], cwd=self.tmp,
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.stdout.splitlines()[0], "Step 1 of 5 · Describe")


class NothingTouchesGitHub(unittest.TestCase):
    """GH-01: a trap records any process, network call or GitHub command made while planning."""

    def setUp(self) -> None:
        self.calls: list[str] = []
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def trap(self, what: str):
        def sprung(*args, **kwargs):
            self.calls.append(f"{what}: {args[:1]}")
            raise AssertionError(f"Planning tried to use {what}")
        return sprung

    @contextlib.contextmanager
    def trapped(self):
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(subprocess, "Popen", self.trap("a process")))
            stack.enter_context(mock.patch.object(os, "system", self.trap("a shell")))
            stack.enter_context(mock.patch.object(socket.socket, "connect", self.trap("the network")))
            stack.enter_context(mock.patch.object(socket, "create_connection", self.trap("the network")))
            stack.enter_context(mock.patch.object(urllib.request, "urlopen", self.trap("the network")))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            yield

    def test_the_whole_planning_path_runs_inside_the_trap(self) -> None:
        plan_dir = self.tmp / "plan"
        plan_dir.mkdir()
        shutil.copy(FSD_DOC, plan_dir / "fsd.md")
        target = plan_dir / "plan.json"
        full = planlib.load(FSD_PLAN)
        with self.trapped():
            # Step 1: start the plan from the FSD.
            self.assertEqual(planlib.main(["init", str(target), "Rooms", "--fsd", "fsd.md"]), 0)
            wherelib.main([str(target)])
            # Steps 1 and 2: part 1 written, checked, rendered, confirmed.
            write(plan_dir, without(full, "part1_confirmed", "stack", "stack_origin", "stack_accepted", "waves"))
            self.assertEqual(planlib.main(["check", str(target)]), 0)
            self.assertEqual(planlib.main(["render", str(target)]), 0)
            wherelib.main([str(target)])
            # Step 3: the stack read from a repo, and a recommendation recorded.
            self.assertEqual(stacklib.main(["read", str(PYTHON_REPO)]), 0)
            self.assertEqual(stacklib.main(["record", str(PYTHON_REPO), str(target)]), 0)
            self.assertEqual(stacklib.main(["read", str(self.tmp / "plan")]), stacklib.NEW_WORK)
            wherelib.main([str(target)])
            # Step 4: part 2 drafted, checked and rendered at every level.
            write(plan_dir, full)
            for view in ([], ["overview"], ["wave", "W1"], ["slice", "S1.1"]):
                self.assertEqual(planlib.main(["render", str(target), *view]), 0)
            self.assertEqual(planlib.main(["check", str(target)]), 0)
            wherelib.main([str(target), "--json"])
        self.assertEqual(self.calls, [], "planning must not run processes or reach the network")

    def test_the_trap_works(self) -> None:
        with self.assertRaises(AssertionError), self.trapped():
            subprocess.run(["gh", "issue", "create"])
        self.assertEqual(len(self.calls), 1)

    def test_no_planning_script_names_a_github_or_network_tool(self) -> None:
        forbidden = re.compile(r"\bimport (subprocess|urllib|http|socket|requests)\b|\bfrom (subprocess|urllib|http|socket)\b"
                               r"|[\"']gh[\"']|\bgh (api|issue|pr|project|repo)\b|\bgit (push|commit)\b")
        for name in PLANNING_SCRIPTS:
            text = (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertIsNone(forbidden.search(text), f"{name} must not reach GitHub or the network during planning")


class LoadsInBothHosts(unittest.TestCase):
    """The same skills and commands are packaged for Claude Code and for Cursor."""

    def manifest(self, host: str) -> dict:
        return json.loads((TRUST / f".{host}-plugin" / "plugin.json").read_text(encoding="utf-8"))

    def test_both_manifests_name_the_same_plugin(self) -> None:
        claude, cursor = self.manifest("claude"), self.manifest("cursor")
        self.assertEqual(claude["name"], "trust")
        self.assertEqual(cursor["name"], "trust")
        self.assertEqual(claude["version"], cursor["version"])

    def test_cursor_points_at_the_shared_folders(self) -> None:
        cursor = self.manifest("cursor")
        for key in ("skills", "commands"):
            self.assertTrue((TRUST / cursor[key]).is_dir(), key)
        self.assertTrue((TRUST / cursor["hooks"]).is_file(), "hooks")

    def test_every_skill_is_well_formed(self) -> None:
        names = sorted(p.name for p in (TRUST / "skills").iterdir() if p.is_dir())
        self.assertEqual(names, ["contract", "describe", "stack", "waves"])
        for name in names:
            text = (TRUST / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertRegex(text, rf"^---\nname: {name}\ndescription: \"[^\"]+\"\n---\n")
            self.assertIn("python scripts/where.py plan/plan.json", text, f"{name} must carry the path's step line")
            self.assertIn("`You:` and `Next:`", text)

    def test_the_commands(self) -> None:
        commands = sorted(p.stem for p in (TRUST / "commands").glob("*.md"))
        self.assertEqual(commands, ["approve", "next", "start"])
        for name in commands:
            text = (TRUST / "commands" / f"{name}.md").read_text(encoding="utf-8")
            self.assertRegex(text, r"^---\ndescription: .+\n")
            self.assertIn("python ../scripts/where.py plan/plan.json", text)
            self.assertIn({"next": "never from this chat's memory", "start": "don't start over",
                           "approve": "never run an approval step"}[name], text)
            for rule in ("Open with the step line", "`You:`", "`Next:`", "question tool",
                         "nothing is read from or written to GitHub"):
                self.assertIn(rule, text, f"/{name} is missing: {rule}")
        self.assertIn("$ARGUMENTS", (TRUST / "commands" / "start.md").read_text(encoding="utf-8"))

    def test_the_skills_name_only_scripts_that_exist(self) -> None:
        for path in list((TRUST / "skills").glob("*/SKILL.md")) + list((TRUST / "commands").glob("*.md")):
            for script in re.findall(r"scripts/(\w+\.py)", path.read_text(encoding="utf-8")):
                self.assertTrue((SCRIPTS / script).is_file(), f"{path.name} names {script}")


if __name__ == "__main__":
    unittest.main()
