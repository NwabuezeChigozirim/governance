"""S1.1: plan files and checker (PL1-03, PL2-04, PL2-05, PL2-06, PL2-07)."""

from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "trust" / "scripts" / "plan.py"
PLAN_JSON = REPO / "plan" / "plan.json"
PLAN_MD = REPO / "plan" / "PLAN.md"

sys.path.insert(0, str(SCRIPT.parent))
import plan as planlib  # noqa: E402


def good() -> dict:
    return planlib.load(PLAN_JSON)


def slice_of(plan: dict, sid: str) -> dict:
    return planlib._find_slice(plan, sid)[1]


def wave_of(plan: dict, wid: str) -> dict:
    return planlib._find_wave(plan, wid)


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *args],
        capture_output=True, text=True, encoding="utf-8", cwd=REPO,
    )


class TheApprovedPlan(unittest.TestCase):
    def test_passes_the_check(self) -> None:
        self.assertEqual(planlib.check(good()), [])

    def test_fixes_the_total(self) -> None:
        plan = good()
        self.assertEqual(planlib.summary(plan), "7 waves, 27 slices, 50 requirements")

    def test_matches_the_approved_markdown(self) -> None:
        """plan.json is a faithful copy of the approved revision: same requirements, slices, links and demos."""
        md = PLAN_MD.read_text(encoding="utf-8")
        plan = good()
        part2 = md[md.index("# Part 2"):]
        md_requirements = re.findall(r"^\| ([A-Z0-9]+-\d\d) \| (?!S\d)", md[:md.index("## Decisions")], re.M)
        self.assertEqual([r["id"] for r in plan["part1"]["requirements"]], md_requirements)
        md_slices = {
            m.group(1): (m.group(2).strip(), [x.strip() for x in m.group(3).split(",")],
                         [] if m.group(4).strip() == "—" else [x.strip() for x in m.group(4).split(",")])
            for m in re.finditer(r"^\| (S\d+\.\d+) ([^|]+)\|[^|]+\| ([^|]+) \| ([^|]+) \|", part2, re.M)
        }
        json_slices = {s["id"]: (s["name"], s["serves"], s["depends_on"]) for w in plan["waves"] for s in w["slices"]}
        self.assertEqual(json_slices, md_slices)
        for wave in plan["waves"]:
            self.assertIn(f"## {wave['id']} · {wave['name']}\n", md)
            self.assertIn(f"**Exit demo.** {wave['exit_demo']}\n", md)


class BrokenCopies(unittest.TestCase):
    """Each kind of break is caught with a message that names what is wrong."""

    def assertFails(self, plan: dict, expected: str) -> None:
        problems = planlib.check(plan)
        self.assertIn(expected, problems, "\n".join(problems))

    def test_deleted_slice_leaves_its_requirements_uncovered(self) -> None:
        plan = good()
        w1 = wave_of(plan, "W1")
        w1["slices"] = [s for s in w1["slices"] if s["id"] != "S1.3"]
        slice_of(plan, "S1.4")["depends_on"] = ["S1.1"]
        self.assertEqual(planlib.check(plan), [
            "Requirement STK-01 isn't served by any slice.",
            "Requirement STK-02 isn't served by any slice.",
        ])

    def test_unknown_requirement_id(self) -> None:
        plan = good()
        slice_of(plan, "S1.1")["serves"].append("XYZ-01")
        self.assertEqual(planlib.check(plan), ["Slice S1.1 serves XYZ-01, which isn't a requirement in part 1."])

    def test_forward_dependency(self) -> None:
        plan = good()
        slice_of(plan, "S6.3")["depends_on"] = ["S7.1"]
        self.assertEqual(planlib.check(plan), [
            "Slice S6.3 depends on S7.1, which comes later. A slice may depend only on earlier slices.",
        ])

    def test_two_exit_demos(self) -> None:
        plan = good()
        w2 = wave_of(plan, "W2")
        w2["exit_demo"] = [w2["exit_demo"], "A second demo."]
        self.assertEqual(planlib.check(plan), ["Wave W2 has 2 exit demos. A wave needs exactly one."])

    def test_missing_exit_demo(self) -> None:
        plan = good()
        del wave_of(plan, "W2")["exit_demo"]
        self.assertEqual(planlib.check(plan), ["Wave W2 has no exit demo. A wave needs exactly one."])

    def test_empty_wave(self) -> None:
        plan = good()
        plan["waves"].insert(5, {"id": "W6b", "name": "Nothing yet", "why_now": "Testing.", "risk": "None.",
                                      "exit_demo": "None.", "hands_over": "Nothing.", "defers": [], "needs": [], "slices": []})
        self.assertEqual(planlib.check(plan), ["Wave W6b has no slices. Every wave needs at least one."])

    def test_dependency_loop(self) -> None:
        plan = good()
        slice_of(plan, "S1.1")["depends_on"] = ["S1.2"]
        problems = planlib.check(plan)
        self.assertIn("Slices depend on each other in a loop: S1.1 → S1.2 → S1.1.", problems)

    def test_self_dependency(self) -> None:
        plan = good()
        slice_of(plan, "S2.1")["depends_on"].append("S2.1")
        self.assertIn("Slice S2.1 depends on itself.", planlib.check(plan))

    def test_unknown_dependency(self) -> None:
        plan = good()
        slice_of(plan, "S2.1")["depends_on"] = ["S9.9"]
        self.assertEqual(planlib.check(plan), ["Slice S2.1 depends on S9.9, which isn't a slice in this plan."])

    def test_duplicate_ids(self) -> None:
        plan = good()
        plan["part1"]["requirements"].append(copy.deepcopy(plan["part1"]["requirements"][0]))
        wave_of(plan, "W2")["slices"].append(copy.deepcopy(slice_of(plan, "S2.1")))
        plan["waves"].append(copy.deepcopy(plan["waves"][-1]))
        problems = planlib.check(plan)
        self.assertIn("Requirement ID PTH-01 is used more than once.", problems)
        self.assertIn("Slice ID S2.1 is used more than once.", problems)
        self.assertIn("Wave ID W7 is used more than once.", problems)

    def test_deferral_to_a_missing_or_earlier_wave(self) -> None:
        plan = good()
        wave_of(plan, "W1")["defers"].append({"what": "Polish", "to": "W9"})
        wave_of(plan, "W3")["defers"].append({"what": "Setup", "to": "W2"})
        problems = planlib.check(plan)
        self.assertIn("Wave W1 defers \"Polish\" to W9, which isn't a wave in this plan.", problems)
        self.assertIn("Wave W3 defers \"Setup\" to W2, which doesn't come after it.", problems)

    def test_wave_needing_a_later_wave(self) -> None:
        plan = good()
        wave_of(plan, "W2")["needs"].append("W3")
        self.assertEqual(planlib.check(plan), ["Wave W2 needs W3, which doesn't come before it."])

    def test_incomplete_slice_card(self) -> None:
        plan = good()
        card = slice_of(plan, "S3.2")
        card["tests"] = ""
        del card["evidence"]
        card["serves"] = []
        problems = planlib.check(plan)
        self.assertIn("Slice S3.2 has no tests.", problems)
        self.assertIn("Slice S3.2 has no acceptance evidence.", problems)
        self.assertIn("Slice S3.2 serves no requirement.", problems)
        self.assertIn("Requirement BLD-03 isn't served by any slice.", problems)

    def test_wave_without_a_reason(self) -> None:
        plan = good()
        wave_of(plan, "W5")["why_now"] = " "
        self.assertEqual(planlib.check(plan), ["Wave W5 doesn't say why it comes now."])

    def test_no_requirements(self) -> None:
        plan = good()
        plan["part1"]["requirements"] = []
        problems = planlib.check(plan)
        self.assertIn("Part 1 has no requirements, so there is no total to measure progress against.", problems)

    def test_wrong_format(self) -> None:
        plan = good()
        plan["format"] = 2
        self.assertEqual(planlib.check(plan), ["The plan says format 2; this checker reads format 1."])


class ThreeZoomLevels(unittest.TestCase):
    def test_overview_lists_every_wave_with_its_demo_and_the_graph(self) -> None:
        plan = good()
        text = planlib.render_overview(plan)
        self.assertIn("7 waves and 27 slices covering all 50 requirements.", text)
        for wave in plan["waves"]:
            self.assertIn(f"| {wave['id']} | {wave['name']} |", text)
            self.assertIn(wave["exit_demo"], text)
        self.assertIn("```mermaid\ngraph LR\n", text)
        for edge in ("W1 --> W2", "W3 --> W6", "W6 --> W7"):
            self.assertIn(edge, text)

    def test_wave_brief(self) -> None:
        text = planlib.render_wave(good(), "W4")
        self.assertTrue(text.startswith("## W4 · The whole build on GitHub\n"))
        for label in ("**Why now.**", "**Exit demo.**", "**Hands over.**", "**Defers.** Plan changes after approval → W5.", "**Your set-up.**"):
            self.assertIn(label, text)
        self.assertEqual(len(re.findall(r"^\| S4\.\d ", text, re.M)), 6)

    def test_slice_card(self) -> None:
        text = planlib.render_slice(good(), "S1.3")
        self.assertTrue(text.startswith("### S1.3 Stack step\n"))
        for label in ("**Outcome.**", "**Serves.** STK-01, STK-02", "**Depends on.** S1.2", "**Tests.**", "**Acceptance evidence.**"):
            self.assertIn(label, text)

    def test_full_plan_holds_every_requirement_and_slice(self) -> None:
        plan = good()
        text = planlib.render_all(plan)
        for req in plan["part1"]["requirements"]:
            self.assertIn(f"| {req['id']} | {req['text']} |", text)
        for wave in plan["waves"]:
            for item in wave["slices"]:
                self.assertIn(f"### {item['id']} {item['name']}\n", text)
        self.assertIn("| PTH-05 | S1.5, S4.5 |", text)

    def test_rendering_is_stable(self) -> None:
        self.assertEqual(planlib.render_all(good()), planlib.render_all(good()))


class CommandLine(unittest.TestCase):
    def test_check_passes_on_the_approved_plan(self) -> None:
        result = run("check", str(PLAN_JSON))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("The plan passes", result.stdout)
        self.assertIn("7 waves, 27 slices, 50 requirements", result.stdout)

    def test_check_fails_on_a_broken_plan_and_names_the_problem(self) -> None:
        plan = good()
        wave_of(plan, "W1")["slices"].pop(2)
        slice_of(plan, "S1.4")["depends_on"] = ["S1.1"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.json"
            path.write_text(json.dumps(plan), encoding="utf-8")
            result = run("check", str(path))
            self.assertEqual(result.returncode, 1)
            self.assertIn("Requirement STK-01 isn't served by any slice.", result.stdout)
            render = run("render", str(path))
            self.assertEqual(render.returncode, 1)
            self.assertEqual(render.stdout, "")

    def test_unreadable_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{ not json", encoding="utf-8")
            result = run("check", str(path))
            self.assertEqual(result.returncode, 2)
            self.assertIn("isn't valid JSON", result.stderr)
            self.assertEqual(run("check", str(Path(tmp) / "missing.json")).returncode, 2)

    def test_render_each_level(self) -> None:
        overview = run("render", str(PLAN_JSON), "overview")
        self.assertEqual(overview.returncode, 0, overview.stderr)
        self.assertTrue(overview.stdout.startswith("## Overview"))
        wave = run("render", str(PLAN_JSON), "wave", "W1")
        self.assertIn("## W1 · See the whole plan before anything is built", wave.stdout)
        card = run("render", str(PLAN_JSON), "slice", "S1.1")
        self.assertIn("### S1.1 Plan files and checker", card.stdout)
        missing = run("render", str(PLAN_JSON), "wave", "W9")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("There is no wave W9", missing.stderr)


if __name__ == "__main__":
    unittest.main()
