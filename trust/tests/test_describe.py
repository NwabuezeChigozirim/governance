"""S1.2: describe to part 1 (PTH-03, PTH-04, DSC-01..04, PL1-01, PL1-02)."""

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
IDEA = SAMPLES / "idea" / "plan" / "plan.json"
FSD_PLAN = SAMPLES / "fsd" / "plan" / "plan.json"
FSD_DOC = SAMPLES / "fsd" / "plan" / "fsd.md"
SKILL = TRUST / "skills" / "describe" / "SKILL.md"

sys.path.insert(0, str(SCRIPTS))
import fsd as fsdlib  # noqa: E402
import plan as planlib  # noqa: E402

FSD_IDS = ["FR-01", "FR-02", "FR-03", "FR-04", "FR-05", "FR-06", "NFR-01", "NFR-02"]


PART_2_AND_STACK = ("waves", "stack", "stack_origin", "stack_accepted")


def load(path: Path) -> dict:
    """The sample as step 1 left it: part 1 only. Later steps added the stack and part 2."""
    plan = planlib.load(path)
    for key in PART_2_AND_STACK:
        plan.pop(key, None)
    return plan


def check(plan: dict, base: Path = FSD_PLAN.parent) -> list[str]:
    return planlib.check(plan, base)


def run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", str(SCRIPTS / "plan.py"), *args],
                          capture_output=True, text=True, encoding="utf-8", cwd=cwd)


class TheTwoSamples(unittest.TestCase):
    def test_idea_sample_passes_as_part_1(self) -> None:
        self.assertEqual(check(load(IDEA), IDEA.parent), [])
        self.assertEqual(planlib.summary(load(IDEA)), "7 requirements")

    def test_fsd_sample_passes_as_part_1(self) -> None:
        self.assertEqual(check(load(FSD_PLAN)), [])
        self.assertEqual(planlib.summary(load(FSD_PLAN)), "10 requirements")

    def test_fsd_sample_keeps_the_fsds_own_ids(self) -> None:
        plan = load(FSD_PLAN)
        self.assertEqual(plan["part1"]["fsd"]["requirements"], FSD_IDS)
        self.assertEqual(planlib.requirement_ids(plan), FSD_IDS + ["ADD-01", "ADD-02"])
        own = {r["id"] for r in plan["part1"]["requirements"]}
        self.assertFalse(own & set(FSD_IDS), "part 1 must not copy FSD requirements")

    def test_both_samples_hold_every_part_1_section(self) -> None:
        for path in (IDEA, FSD_PLAN):
            part1 = load(path)["part1"]
            for key in ("problem", "who", "requirements", "glossary", "decisions", "owner_setup", "testing", "out_of_scope"):
                self.assertTrue(part1.get(key), f"{path.parent.parent.name}: {key} is empty")

    def test_each_sample_has_its_interview(self) -> None:
        for name in ("idea", "fsd"):
            text = (SAMPLES / name / "interview.md").read_text(encoding="utf-8")
            self.assertIn("(Recommended)", text)
            self.assertIn("Looked up, not asked", text)


class IndexingAnFsd(unittest.TestCase):
    def test_finds_table_rows_and_bullets_but_not_mentions(self) -> None:
        found, duplicates = fsdlib.index_file(FSD_DOC)
        self.assertEqual([r["id"] for r in found], FSD_IDS)
        self.assertEqual(duplicates, [])
        self.assertEqual(found[1]["text"], "A staff member can book a free room for a time slot")
        self.assertEqual(found[6]["text"], "Pages load in under two seconds on the office Wi-Fi.")

    def test_other_id_styles(self) -> None:
        found, duplicates = fsdlib.index(
            "## REQ-4.1 Export\n1. **UC-12** — Sign in\nSEC-A-3: Encrypt at rest\n"
            "Text that cites REQ-4.1 again.\n| REQ-4.1 | duplicate |\n"
        )
        self.assertEqual([r["id"] for r in found], ["REQ-4.1", "UC-12", "SEC-A-3"])
        self.assertEqual([r["text"] for r in found], ["Export", "Sign in", "Encrypt at rest"])
        self.assertEqual(duplicates, ["REQ-4.1"])


class CheckingPart1(unittest.TestCase):
    def test_copying_an_fsd_requirement_fails(self) -> None:
        plan = load(FSD_PLAN)
        plan["part1"]["requirements"].append({"id": "FR-02", "text": "Book a room"})
        self.assertIn("Requirement FR-02 copies the FSD. Part 1 keeps the FSD's own IDs and records only gaps and additions.", check(plan))

    def test_repeating_fsd_wording_under_a_new_id_fails(self) -> None:
        plan = load(FSD_PLAN)
        plan["part1"]["requirements"].append({"id": "ADD-03", "text": "A staff member can cancel their  own booking"})
        self.assertEqual(check(plan), ["Requirement ADD-03 repeats an FSD requirement word for word. Refer to the FSD's ID instead."])

    def test_clarifying_an_unknown_fsd_id_fails(self) -> None:
        plan = load(FSD_PLAN)
        plan["part1"]["clarifications"].append({"id": "FR-99", "text": "Something"})
        self.assertEqual(check(plan), ["A clarification is about FR-99, which isn't an FSD requirement."])

    def test_fsd_changed_after_indexing_fails(self) -> None:
        plan = load(FSD_PLAN)
        plan["part1"]["fsd"]["requirements"].remove("NFR-02")
        plan["part1"]["fsd"]["requirements"].append("FR-07")
        self.assertEqual(sorted(check(plan)), sorted([
            "FSD requirement FR-07 is no longer in fsd.md.",
            "fsd.md defines NFR-02, which part 1 hasn't indexed. Run plan.py init again or add it.",
        ]))

    def test_missing_fsd_file_fails(self) -> None:
        plan = load(FSD_PLAN)
        plan["part1"]["fsd"]["path"] = "gone.md"
        self.assertEqual(check(plan), ["The FSD gone.md can't be found next to the plan."])

    def test_missing_sections_are_named(self) -> None:
        plan = load(IDEA)
        part1 = plan["part1"]
        part1["problem"] = ""
        part1["who"] = []
        del part1["out_of_scope"]
        part1["glossary"] = []
        self.assertEqual(check(plan, IDEA.parent), [
            "Part 1 doesn't say what problem is being solved.",
            "Part 1 doesn't say who it's for.",
            "Part 1 has no out-of-scope list. Write an empty list if there are none.",
            "The glossary is empty. Agreed terms keep the owner and agents meaning the same thing.",
        ])

    def test_glossary_entries(self) -> None:
        plan = load(IDEA)
        plan["part1"]["glossary"] += [{"term": "item", "meaning": "Again"}, {"term": "Aisle"}]
        self.assertEqual(check(plan, IDEA.parent), [
            "The glossary defines \"item\" twice.",
            "A glossary entry needs a term and what it means.",
        ])

    def test_part_2_is_required_once_started(self) -> None:
        plan = load(IDEA)
        plan["waves"] = []
        self.assertIn("Part 2 has no waves.", check(plan, IDEA.parent))

    def test_fsd_requirements_count_toward_coverage(self) -> None:
        plan = load(FSD_PLAN)
        plan["waves"] = [{"id": "W1", "name": "Book a room", "why_now": "Core.", "exit_demo": "Book one.",
                          "slices": [{"id": "S1.1", "name": "Book", "outcome": "Booking works", "serves": ["FR-02", "ADD-01"],
                                      "depends_on": [], "tests": "t", "evidence": "e"}]}]
        problems = check(plan)
        self.assertIn("Requirement FR-01 isn't served by any slice.", problems)
        self.assertNotIn("Requirement FR-02 isn't served by any slice.", problems)
        self.assertIn("Requirement ADD-02 isn't served by any slice.", problems)


class StartingAPlan(unittest.TestCase):
    def test_init_from_an_fsd_indexes_its_ids_and_wont_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan_dir = Path(tmp) / "plan"
            plan_dir.mkdir()
            shutil.copy(FSD_DOC, plan_dir / "fsd.md")
            target = plan_dir / "plan.json"
            result = run("init", str(target), "Rooms", "--fsd", "fsd.md")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Indexed 8 requirements from fsd.md under their own IDs.", result.stdout)
            plan = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(plan["part1"]["fsd"], {"path": "fsd.md", "requirements": FSD_IDS})
            self.assertNotIn("waves", plan)
            again = run("init", str(target), "Rooms")
            self.assertEqual(again.returncode, 1)
            self.assertIn("won't overwrite", again.stderr)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), plan)

    def test_an_unfilled_plan_fails_with_what_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "plan.json"
            self.assertEqual(run("init", str(target), "Idea").returncode, 0)
            result = run("check", str(target))
            self.assertEqual(result.returncode, 1)
            self.assertIn("Part 1 doesn't say what problem is being solved.", result.stdout)
            self.assertIn("Part 1 has no requirements", result.stdout)

    def test_cli_reports_part_1_and_renders_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(FSD_DOC, Path(tmp) / "fsd.md")
            target = Path(tmp) / "plan.json"
            target.write_text(json.dumps(load(FSD_PLAN)), encoding="utf-8")
            result = run("check", str(target))
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(result.stdout.strip(), "Part 1 passes (10 requirements) and the stack isn't recorded yet. Part 2 isn't drafted yet.")
            text = run("render", str(target)).stdout
            self.assertIn("### From the FSD (fsd.md)", text)
            self.assertIn("| FR-02 | Slots are 30-minute steps, from 30 minutes up to 4 hours |", text)
            self.assertIn("## Glossary", text)
            self.assertNotIn("Part 2", text)
            self.assertEqual(run("render", str(target), "overview").returncode, 2)


class TheSkill(unittest.TestCase):
    """The interview's rules are in the skill the agent follows."""

    def setUp(self) -> None:
        self.text = SKILL.read_text(encoding="utf-8")

    def test_frontmatter(self) -> None:
        front = re.match(r"^---\nname: describe\ndescription: \"[^\"]+\"\n---\n", self.text)
        self.assertIsNotNone(front)

    def test_states_the_interview_rules(self) -> None:
        for rule in (
            "Every question goes through the question tool",            # PTH-03
            "Put your recommendation first",                            # PTH-03
            "Plain language",                                           # PTH-04
            "until nothing is assumed",                                 # DSC-01
            "ask **only about gaps**",                                  # DSC-02
            "glossary",                                                 # DSC-03
            "Ask the owner only what only the owner can answer",        # DSC-04
            "keep their own IDs",                                       # PL1-02
            "plan.py check",                                            # PL1-01
        ):
            self.assertIn(rule, self.text)

    def test_commands_it_names_exist(self) -> None:
        for command in set(re.findall(r"scripts/plan\.py (\w+)", self.text)):
            self.assertIn(command, ("init", "check", "render"))


if __name__ == "__main__":
    unittest.main()
