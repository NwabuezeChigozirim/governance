"""S3.4 (BLD-05): a pull request without a matching receipt and separate check fails its check.

The author's repository and the second agent's clone are built as in test_verify. The gate
runs in a third, fresh clone, the way GitHub Actions checks out a pull request: no approvals,
nothing but the committed code.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

TRUST = Path(__file__).resolve().parents[1]
SCRIPT = TRUST / "scripts" / "gate.py"
sys.path.insert(0, str(TRUST / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate  # noqa: E402
import receipt as receiptlib  # noqa: E402
import verify as verifylib  # noqa: E402
from test_receipt import FAILS  # noqa: E402
from test_verify import NEEDS_LOCAL, Checker  # noqa: E402


class Proving(Checker):
    """Helpers only, no tests: the second agent's pass, and the clone CI checks out."""

    def checked(self) -> None:
        """The second agent's pass, committed and pushed back to the author's branch."""
        clone = self.fresh_clone()
        verifylib.run(clone, "S1.2")
        subprocess.run(["git", "-C", str(clone), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(clone), "commit", "-qm", "separate check"], check=True)
        self.git("pull", "-q", str(clone), "HEAD")

    def ci(self) -> Path:
        """A fresh clone with no approvals, as GitHub Actions checks out the pull request."""
        where = Path(self.other_tmp.name).resolve() / f"ci{len(list(Path(self.other_tmp.name).iterdir()))}"
        done = subprocess.run(["git", "clone", "-q", str(self.root), str(where)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return where

    def gate(self, slice_id: str | None = "S1.2") -> tuple[bool, list[str]]:
        return gate.check(self.ci(), slice_id)


class Gate(Proving):
    def test_a_matching_receipt_and_pass_passes(self) -> None:
        self.proven()
        self.checked()
        passed, lines = self.gate()
        self.assertTrue(passed, lines)
        self.assertIn("S1.2, receipt: proven. Every check passed on commit", lines[0])
        self.assertIn("S1.2, separate check: pass. The separate check passed on commit", lines[1])

    def test_no_receipt_fails(self) -> None:
        self.freeze()
        self.commit()
        passed, lines = self.gate()
        self.assertFalse(passed)
        self.assertIn("receipt: missing", lines[0])
        self.assertIn("separate check: missing", lines[1])

    def test_a_receipt_without_a_separate_check_fails(self) -> None:
        self.proven()
        passed, lines = self.gate()
        self.assertFalse(passed)
        self.assertIn("receipt: proven", lines[0])
        self.assertIn("separate check: missing", lines[1])

    def test_one_line_changed_after_the_proof_fails(self) -> None:
        self.proven()
        self.checked()
        (self.root / "app.txt").write_text("ok, changed after the proof\n", encoding="utf-8")
        self.commit("one more line")
        passed, lines = self.gate()
        self.assertFalse(passed)
        self.assertIn("receipt: stale. The code changed after the checks ran", lines[0])
        self.assertIn("separate check: stale", lines[1])

    def test_a_contract_changed_after_the_proof_fails(self) -> None:
        self.proven()
        self.checked()
        path = self.root / "plan" / "contracts" / "S1.2.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["criteria"][0]["command"] = "show: nothing"
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        self.commit("weaker contract")
        passed, lines = self.gate()
        self.assertFalse(passed)
        self.assertIn("receipt: stale. S1.2's contract changed after the checks ran", lines[0])

    def test_a_failing_receipt_fails(self) -> None:
        self.freeze(test=FAILS)
        self.commit()
        self.assertFalse(receiptlib.run(self.root, "S1.2")["passed"])
        self.commit("receipt")
        passed, lines = self.gate()
        self.assertFalse(passed)
        self.assertIn("receipt: failing. 2 checks failed (T1, T2)", lines[0])

    def test_a_failed_separate_check_fails(self) -> None:
        (self.root / ".gitignore").write_text("local.txt\n", encoding="utf-8")
        (self.root / "local.txt").write_text("only here\n", encoding="utf-8")
        self.proven(test=NEEDS_LOCAL)
        self.checked()
        passed, lines = self.gate()
        self.assertFalse(passed)
        self.assertIn("receipt: proven", lines[0])
        self.assertIn("separate check: fail. The separate check failed (T1, T2)", lines[1])

    def test_no_slice_named_fails(self) -> None:
        self.proven()
        self.checked()
        passed, lines = self.gate(None)
        self.assertFalse(passed)
        self.assertIn("doesn't say which slice", lines[0])

    def test_a_slice_without_a_contract_fails(self) -> None:
        self.proven()
        self.checked()
        passed, lines = self.gate("S1.3")
        self.assertFalse(passed)
        self.assertIn("S1.3: there's no contract", lines[0])

    def test_the_slice_comes_from_the_branch_then_the_title(self) -> None:
        self.assertEqual(gate.slice_named("s3.4-github-gate", None), "S3.4")
        self.assertEqual(gate.slice_named("feature/S12.03-x", "S1.1 other"), "S12.3")
        self.assertEqual(gate.slice_named("fix-typo", "S2.1: the plan view"), "S2.1")
        self.assertEqual(gate.slice_named("fix-typo", "[S2.1] the plan view"), "S2.1")
        self.assertIsNone(gate.slice_named("fix-typo", "Fix a typo"))
        self.assertIsNone(gate.slice_named("slices", "About S1.2"))

    def test_command_line_as_github_actions_runs_it(self) -> None:
        self.proven()
        self.checked()
        ci = self.ci()
        event = Path(self.other_tmp.name) / "event.json"
        event.write_text(json.dumps({"pull_request": {"title": "S1.2 Login"}}), encoding="utf-8")
        report = Path(self.other_tmp.name) / "summary.md"
        env = dict(self.env, GITHUB_HEAD_REF="login", GITHUB_EVENT_PATH=str(event), GITHUB_STEP_SUMMARY=str(report))
        done = subprocess.run([sys.executable, str(SCRIPT), "check", str(ci)], capture_output=True, text=True,
                              env=env, timeout=120)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("Trust gate: passed", done.stdout)
        self.assertIn("### Trust gate: passed", report.read_text(encoding="utf-8"))
        env["GITHUB_HEAD_REF"] = "s1.3-other"
        done = subprocess.run([sys.executable, str(SCRIPT), "check", str(ci)], capture_output=True, text=True,
                              env=env, timeout=120)
        self.assertEqual(done.returncode, 1)
        self.assertIn("Trust gate: failed", done.stdout)


class Install(unittest.TestCase):
    def test_install_writes_a_pinned_workflow(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", tmp], check=True)
            path = gate.install(tmp, "0123abcd")
            text = path.read_text(encoding="utf-8")
            self.assertEqual(path, Path(tmp).resolve() / ".github" / "workflows" / "trust-gate.yml")
            self.assertIn("repository: NwabuezeChigozirim/governance", text)
            self.assertIn("ref: 0123abcd", text)
            self.assertIn("ref: ${{ github.event.pull_request.head.sha }}", text)
            self.assertIn("os: [ubuntu-latest, windows-latest]", text)
            self.assertIn("python -B trust-tools/trust/scripts/gate.py check project", text)
            with self.assertRaises(ValueError):
                gate.install(tmp, "main; rm -rf /")


if __name__ == "__main__":
    unittest.main()
