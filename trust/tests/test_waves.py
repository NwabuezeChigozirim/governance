"""S1.4: draft part 2 (PL2-01, PL2-02, PL2-03)."""

from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

TRUST = Path(__file__).resolve().parents[1]
SCRIPTS = TRUST / "scripts"
SAMPLES = Path(__file__).resolve().parent / "samples"
IDEA = SAMPLES / "idea" / "plan" / "plan.json"
FSD_PLAN = SAMPLES / "fsd" / "plan" / "plan.json"
SKILL = TRUST / "skills" / "waves" / "SKILL.md"

sys.path.insert(0, str(SCRIPTS))
import plan as planlib  # noqa: E402


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", str(SCRIPTS / "plan.py"), *args],
                          capture_output=True, text=True, encoding="utf-8")


def wave_of(plan: dict, wid: str) -> dict:
    return next(w for w in plan["waves"] if w["id"] == wid)


def slice_of(plan: dict, sid: str) -> dict:
    return next(s for w in plan["waves"] for s in w["slices"] if s["id"] == sid)


class BothSamplesGetAPart2(unittest.TestCase):
    def test_each_passes_the_check(self) -> None:
        for path, summary in ((IDEA, "3 waves, 6 slices, 7 requirements"), (FSD_PLAN, "3 waves, 7 slices, 10 requirements")):
            plan = planlib.load(path)
            self.assertEqual(planlib.check(plan, path.parent), [], path)
            self.assertEqual(planlib.summary(plan), summary)

    def test_every_wave_has_a_risk_a_reason_one_demo_and_a_hand_over(self) -> None:
        for path in (IDEA, FSD_PLAN):
            for wave in planlib.load(path)["waves"]:
                for key in ("risk", "why_now", "exit_demo", "hands_over"):
                    self.assertIsInstance(wave[key], str, f"{wave['id']} {key}")
                    self.assertTrue(wave[key].strip(), f"{wave['id']} {key}")

    def test_every_slice_states_its_proof_before_code(self) -> None:
        for path in (IDEA, FSD_PLAN):
            for wave in planlib.load(path)["waves"]:
                for item in wave["slices"]:
                    for key in ("outcome", "tests", "evidence"):
                        self.assertTrue(item[key].strip(), f"{item['id']} {key}")

    def test_the_riskiest_thing_comes_first(self) -> None:
        self.assertIn("double buying", wave_of(planlib.load(IDEA), "W1")["risk"])
        self.assertIn("Double bookings", wave_of(planlib.load(FSD_PLAN), "W1")["risk"])

    def test_each_interview_records_the_risks_and_the_owners_answer(self) -> None:
        for name in ("idea", "fsd"):
            text = (SAMPLES / name / "interview.md").read_text(encoding="utf-8")
            self.assertIn("## Step 4: Waves", text)
            self.assertIn("Risks found, riskiest first", text)

    def test_each_renders_at_three_levels(self) -> None:
        for path, slice_id in ((IDEA, "S1.3"), (FSD_PLAN, "S1.3")):
            full = run("render", str(path))
            self.assertEqual(full.returncode, 0, full.stderr)
            self.assertIn("# Part 2: How we'll build it", full.stdout)
            self.assertIn("## Requirement → slice", full.stdout)
            self.assertIn("## Dependency graph", run("render", str(path), "overview").stdout)
            self.assertIn("**Exit demo.**", run("render", str(path), "wave", "W2").stdout)
            self.assertIn("**Acceptance evidence.**", run("render", str(path), "slice", slice_id).stdout)

    def test_the_committed_plans_match_their_json(self) -> None:
        for path in (IDEA, FSD_PLAN):
            committed = (path.parent / "PLAN.md").read_text(encoding="utf-8")
            self.assertEqual(committed, run("render", str(path)).stdout,
                             f"Regenerate {path.parent / 'PLAN.md'} with plan.py render")

    def test_an_infrastructure_slice_shows_what_it_unlocks(self) -> None:
        text = run("render", str(IDEA), "slice", "S1.1").stdout
        self.assertIn("**Unlocks.** Every later slice ships to the same link", text)


class TheMethodIsChecked(unittest.TestCase):
    def setUp(self) -> None:
        self.plan = planlib.load(FSD_PLAN)

    def problems(self) -> list[str]:
        return planlib.check(self.plan, FSD_PLAN.parent)

    def test_a_wave_must_name_its_risk(self) -> None:
        del wave_of(self.plan, "W2")["risk"]
        self.assertEqual(self.problems(), ["Wave W2 doesn't name the risk it removes. Waves are ordered by risk."])

    def test_a_wave_must_say_what_it_hands_over(self) -> None:
        wave_of(self.plan, "W1")["hands_over"] = ""
        self.assertEqual(self.problems(), ["Wave W1 doesn't say what it hands to later waves."])

    def test_deferrals_and_needs_are_lists(self) -> None:
        del wave_of(self.plan, "W3")["defers"]
        del wave_of(self.plan, "W3")["needs"]
        found = self.problems()
        self.assertIn("Wave W3 has no list of deferrals. Write an empty list if there are none.", found)
        self.assertIn("Wave W3 has no list of needed waves. Write an empty list if there are none.", found)

    def test_an_infrastructure_slice_names_what_it_unlocks(self) -> None:
        slice_of(self.plan, "S1.1")["kind"] = "infrastructure"
        self.assertEqual(self.problems(), ["Slice S1.1 is infrastructure but doesn't say what it unlocks."])

    def test_a_slice_lists_its_dependencies(self) -> None:
        del slice_of(self.plan, "S1.1")["depends_on"]
        self.assertEqual(self.problems(), ["Slice S1.1 has no list of what it depends on. Write an empty list if it depends on nothing."])

    def test_building_on_another_wave_means_needing_it(self) -> None:
        wave_of(self.plan, "W3")["needs"] = []
        self.assertEqual(sorted(self.problems()), [
            "Slice S3.1 depends on S2.1 in W2, but wave W3 doesn't list W2 under what it needs.",
            "Slice S3.2 depends on S2.2 in W2, but wave W3 doesn't list W2 under what it needs.",
        ])

    def test_needing_a_wave_through_another_is_enough(self) -> None:
        # W3 needs W2, which needs W1, so a W3 slice may build on a W1 slice.
        slice_of(self.plan, "S3.1")["depends_on"].append("S1.2")
        self.assertEqual(self.problems(), [])

    def test_a_dependency_on_a_later_wave_fails(self) -> None:
        slice_of(self.plan, "S1.3")["depends_on"].append("S2.1")
        self.assertIn("Slice S1.3 depends on S2.1, which comes later. A slice may depend only on earlier slices.", self.problems())

    def test_part_2_needs_the_stack(self) -> None:
        del self.plan["stack"]
        self.assertEqual(self.problems(), ["The plan has no stack. Step 3 records it before part 2 is drafted."])


class TheSkill(unittest.TestCase):
    def setUp(self) -> None:
        self.text = SKILL.read_text(encoding="utf-8")

    def test_frontmatter(self) -> None:
        self.assertRegex(self.text, r"^---\nname: waves\ndescription: \"[^\"]+\"\n---\n")

    def test_states_the_method(self) -> None:
        for rule in (
            "one capability the owner can watch",           # PL2-01
            "**Exactly one** scene a non-developer",         # PL2-01
            "Order the waves by risk",                       # PL2-02
            "works end to end",                              # PL2-03
            "fits one session and one pull request",         # PL2-03
            "Earlier slices only",                           # PL2-03
            "written now, before any code",                  # PL2-03
            "what it unlocks",                               # PL2-03
            "through the question tool",                     # PTH-03
            "Nothing goes to GitHub",                        # GH-01
        ):
            self.assertIn(rule, self.text)

    def test_commands_it_names_exist(self) -> None:
        for command in set(re.findall(r"scripts/plan\.py (\w+)", self.text)):
            self.assertIn(command, ("init", "check", "render"))


if __name__ == "__main__":
    unittest.main()
