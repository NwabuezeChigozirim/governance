"""S3.5 (BLD-06): each slice's status, planned → merged, comes from evidence only.

The author's repository and the second agent's clone are built as in test_gate. GitHub is a fake
that returns whatever issues and pull requests a test gives it.
"""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import unittest

TRUST = Path(__file__).resolve().parents[1]
SCRIPT = TRUST / "scripts" / "status.py"
sys.path.insert(0, str(TRUST / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import status as statuslib  # noqa: E402
from test_gate import Proving  # noqa: E402


class FakeGitHub:
    def __init__(self, issues=(), pulls=(), broken: bool = False):
        self._issues, self._pulls, self.broken = list(issues), list(pulls), broken

    def issues(self):
        if self.broken:
            raise RuntimeError("HTTP 401")
        return self._issues

    def pulls(self):
        return self._pulls


def issue(number: int, title: str = "S1.2 Login", state: str = "open") -> dict:
    return {"number": number, "title": title, "state": state}


class Status(Proving):
    """Each test walks the slice S1.2 of the sample plan along its own branch."""

    def setUp(self) -> None:
        super().setUp()
        self.commit("the project")
        self.git("checkout", "-q", "-b", "s1.2-login")

    def pull(self, number: int = 7, merged: bool = False, state: str = "open") -> dict:
        return {"number": number, "title": "Login", "branch": "s1.2-login",
                "sha": self.git("rev-parse", "HEAD").strip(), "state": "closed" if merged else state, "merged": merged}

    def status(self, github=None, offline: bool = False) -> dict:
        rows, self.note = statuslib.statuses(self.root, "W1", github=github or FakeGitHub(), offline=offline)
        return next(row for row in rows if row["slice"] == "S1.2")

    def leave_branch(self) -> None:
        """Back on the default branch, with no branch named for the slice: only GitHub can show it."""
        self.git("checkout", "-q", "-")
        self.git("branch", "-q", "-D", "s1.2-login")

    def test_planned_from_the_plan_alone(self) -> None:
        self.leave_branch()
        self.assertEqual(self.status()["status"], "planned")
        self.assertEqual(self.status(FakeGitHub([issue(3, "S1.3 Other")]))["status"], "planned")

    def test_ticket_open_needs_an_issue_titled_with_the_slice(self) -> None:
        self.leave_branch()
        row = self.status(FakeGitHub([issue(3)]))
        self.assertEqual(row["status"], "ticket open")
        self.assertIn("issue #3 (open)", row["evidence"])

    def test_in_progress_needs_a_branch_or_pull_request(self) -> None:
        row = self.status(FakeGitHub([issue(3)]))
        self.assertEqual(row["status"], "in progress")
        self.assertIn("branch s1.2-login", row["evidence"][-2])
        self.leave_branch()
        self.git("checkout", "-q", "-b", "elsewhere")
        self.assertEqual(self.status(FakeGitHub([issue(3)], [self.pull()]))["status"], "in progress")

    def test_a_contract_alone_isnt_proven(self) -> None:
        self.freeze()
        self.commit()
        self.assertEqual(self.status()["status"], "in progress")

    def test_proven_needs_a_proven_receipt_on_the_branch(self) -> None:
        self.proven()
        row = self.status()
        self.assertEqual(row["status"], "proven")
        self.assertIn("separate check missing", row["evidence"][-1])

    def test_a_failing_receipt_isnt_proven(self) -> None:
        from test_receipt import FAILS
        import receipt as receiptlib
        self.freeze(test=FAILS)
        self.commit()
        receiptlib.run(self.root, "S1.2")
        self.commit("receipt")
        self.assertEqual(self.status()["status"], "in progress")

    def test_verified_needs_the_separate_check_to_pass(self) -> None:
        self.proven()
        self.checked()
        row = self.status()
        self.assertEqual(row["status"], "verified")
        self.assertIn("receipt proven and separate check passed", row["evidence"][-1])

    def test_a_line_changed_after_the_proof_goes_back_to_in_progress(self) -> None:
        self.proven()
        self.checked()
        (self.root / "app.txt").write_text("ok, changed\n", encoding="utf-8")
        self.commit("after the proof")
        row = self.status()
        self.assertEqual(row["status"], "in progress")
        self.assertIn("receipt stale", row["evidence"][-1])

    def test_merged_needs_a_merged_pull_request_with_its_proof(self) -> None:
        self.proven()
        self.checked()
        row = self.status(FakeGitHub([issue(3, state="closed")], [self.pull(merged=True)]))
        self.assertEqual(row["status"], "merged")
        self.assertIn("pull request #7 merged with its proof", row["evidence"])

    def test_a_pull_request_merged_without_proof_isnt_merged(self) -> None:
        self.freeze()
        self.commit()
        row = self.status(FakeGitHub([issue(3, state="closed")], [self.pull(merged=True)]))
        self.assertEqual(row["status"], "in progress")
        self.assertIn("merged without matching proof, so it doesn't count as merged", row["evidence"])

    def test_an_issue_closed_by_hand_isnt_merged(self) -> None:
        self.leave_branch()
        self.assertEqual(self.status(FakeGitHub([issue(3, state="closed")]))["status"], "ticket open")

    def test_an_open_pull_request_with_proof_is_verified_not_merged(self) -> None:
        self.proven()
        self.checked()
        self.assertEqual(self.status(FakeGitHub([], [self.pull()]))["status"], "verified")

    def test_github_unreadable_or_offline_never_advances(self) -> None:
        self.leave_branch()
        row = self.status(FakeGitHub([issue(3)], broken=True))
        self.assertEqual(row["status"], "planned")
        self.assertIn("GitHub couldn't be read (HTTP 401)", self.note)
        self.assertEqual(self.status(FakeGitHub([issue(3)]), offline=True)["status"], "planned")
        self.assertIn("offline", self.note)

    def test_a_pull_request_whose_commit_isnt_here_isnt_proof(self) -> None:
        self.leave_branch()
        ghost = {"number": 9, "title": "S1.2 Login", "branch": "x", "sha": "0" * 40, "state": "closed", "merged": True}
        row = self.status(FakeGitHub([], [ghost]))
        self.assertEqual(row["status"], "in progress")
        self.assertIn("isn't available here", row["evidence"][-2])

    def test_no_worktrees_are_left_behind(self) -> None:
        self.proven()
        self.status()
        self.assertEqual(len(self.git("worktree", "list").splitlines()), 1)

    def test_command_line(self) -> None:
        self.proven()
        self.checked()
        done = subprocess.run([sys.executable, str(SCRIPT), "--wave", "W1", "--offline"], capture_output=True,
                              text=True, cwd=self.root, env=self.env, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("| verified |", done.stdout)
        self.assertIn("Note: offline", done.stdout)


if __name__ == "__main__":
    unittest.main()
