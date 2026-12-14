"""S3.1: the slice card becomes a contract with a proving command per item (BLD-01)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

TRUST = Path(__file__).resolve().parents[1]
SAMPLE = Path(__file__).resolve().parent / "samples" / "idea" / "plan" / "plan.json"
OWN_PLAN = TRUST.parent / "plan" / "plan.json"
sys.path.insert(0, str(TRUST / "scripts"))
import contract as contractlib  # noqa: E402
import plan as planlib  # noqa: E402


def sample() -> dict:
    return planlib.load(SAMPLE)


def filled(plan: dict, sid: str = "S1.2") -> dict:
    made = contractlib.draft(plan, sid)
    for item in made["criteria"]:
        item["command"] = "python -m unittest tests.test_list" if item["kind"] == "test" else "show: two browsers side by side"
    return made


class FromTheCard(unittest.TestCase):
    def test_every_card_criterion_is_in_the_draft_word_for_word(self) -> None:
        made = contractlib.draft(sample(), "S1.2")
        self.assertEqual([(c["id"], c["kind"], c["text"]) for c in made["criteria"]], [
            ("T1", "test", "Adding an item stores it and shows it."),
            ("T2", "test", "Two browsers see the same list"),
            ("E1", "evidence", "Two browsers showing the same added item"),
        ])
        card = contractlib.card_of(sample(), "S1.2")
        self.assertEqual(made["goal"], card["outcome"])
        self.assertEqual(made["serves"], card["serves"])

    def test_every_slice_of_every_plan_drafts(self) -> None:
        for path in (SAMPLE, OWN_PLAN):
            plan = planlib.load(path)
            for wave in plan["waves"]:
                for card in wave["slices"]:
                    with self.subTest(plan=path.parent.parent.name, slice=card["id"]):
                        made = contractlib.draft(plan, card["id"])
                        kinds = {c["kind"] for c in made["criteria"]}
                        self.assertEqual(kinds, {"test", "evidence"})
                        joined = " ".join(c["text"] for c in made["criteria"] if c["kind"] == "test")
                        self.assertEqual(joined, " ".join(card["tests"].split()))

    def test_an_unknown_slice_is_refused(self) -> None:
        with self.assertRaises(contractlib.ContractError):
            contractlib.draft(sample(), "S9.9")


class TheCheck(unittest.TestCase):
    def test_a_complete_contract_passes(self) -> None:
        self.assertEqual(contractlib.check(sample(), filled(sample())), [])

    def test_a_fresh_draft_needs_its_commands(self) -> None:
        problems = contractlib.check(sample(), contractlib.draft(sample(), "S1.2"))
        self.assertEqual(problems, [f"Criterion {i} has no command that proves it." for i in ("T1", "T2", "E1")])

    def test_a_dropped_or_reworded_criterion_is_caught(self) -> None:
        made = filled(sample())
        del made["criteria"][1]
        made["criteria"][0]["text"] = "Adding an item shows it."
        problems = contractlib.check(sample(), made)
        self.assertIn('Card criterion T1 is missing from the contract: "Adding an item stores it and shows it."', problems)
        self.assertIn('Card criterion T2 is missing from the contract: "Two browsers see the same list"', problems)

    def test_a_test_needs_a_command_that_runs(self) -> None:
        made = filled(sample())
        made["criteria"][0]["command"] = "show: I looked at it"
        self.assertEqual(contractlib.check(sample(), made),
                         ['Criterion T1 is a test, so it needs a command that runs, not "show:".'])

    def test_a_changed_card_makes_the_contract_outdated(self) -> None:
        made = filled(sample())
        plan = copy.deepcopy(sample())
        contractlib.card_of(plan, "S1.2")["evidence"] = "A recording instead"
        problems = contractlib.check(plan, made)
        self.assertIn("Slice S1.2's card changed after this contract was drafted. Draft it again.", problems)

    def test_the_goal_must_be_the_cards_outcome(self) -> None:
        made = filled(sample())
        made["goal"] = "Something easier"
        self.assertEqual(contractlib.check(sample(), made), ["The contract's goal isn't S1.2's outcome from the card."])

    def test_broken_shapes_are_named(self) -> None:
        self.assertEqual(contractlib.check(sample(), []), ["The contract isn't a JSON object."])
        made = filled(sample())
        made["criteria"] = "all of them"
        self.assertEqual(contractlib.check(sample(), made), ["The contract's criteria must be a list."])
        made = filled(sample())
        made["slice"] = "S9.9"
        self.assertEqual(contractlib.check(sample(), made), ["The plan has no slice S9.9."])


class TheCommand(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.plan = Path(self.tmp.name) / "plan" / "plan.json"
        self.plan.parent.mkdir()
        shutil.copy(SAMPLE, self.plan)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", str(TRUST / "scripts" / "contract.py"), *args],
                              capture_output=True, text=True, encoding="utf-8", timeout=30)

    def test_draft_check_fill_check_show(self) -> None:
        done = self.run_cli("draft", str(self.plan), "S1.2")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("with 3 criteria from S1.2's card", done.stdout)
        target = self.plan.parent / "contracts" / "S1.2.json"
        self.assertEqual(self.run_cli("check", str(self.plan), "S1.2").returncode, 1)
        target.write_text(json.dumps(filled(sample())), encoding="utf-8")
        done = self.run_cli("check", str(self.plan), "S1.2")
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn("The owner freezes it by typing /approve S1.2.", done.stdout)
        shown = self.run_cli("show", str(self.plan), "S1.2").stdout
        self.assertIn("| T1 | Adding an item stores it and shows it. | `python -m unittest tests.test_list` |", shown)
        self.assertIn("| E1 | Two browsers showing the same added item | two browsers side by side |", shown)

    def test_draft_never_overwrites(self) -> None:
        self.run_cli("draft", str(self.plan), "S1.2")
        done = self.run_cli("draft", str(self.plan), "S1.2")
        self.assertEqual(done.returncode, 1)
        self.assertIn("doesn't overwrite", done.stderr)


if __name__ == "__main__":
    unittest.main()
