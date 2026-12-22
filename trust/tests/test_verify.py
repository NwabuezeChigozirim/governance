"""S3.3 (BLD-04): a second agent checks the same code in a clean checkout and records pass or fail.

The author's repository is built as in test_receipt; the separate check runs in a fresh clone.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TRUST = Path(__file__).resolve().parents[1]
SCRIPT = TRUST / "scripts" / "verify.py"
sys.path.insert(0, str(TRUST / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import receipt as receiptlib  # noqa: E402
import verify as verifylib  # noqa: E402
from test_receipt import PASSES, PY, Slice  # noqa: E402

NEEDS_LOCAL = PY + ' -c "import os, sys; sys.exit(0 if os.path.exists(\'local.txt\') else 1)"'


class Checker(Slice):
    """A second folder for the separate check's fresh clone. Helpers only, no tests."""

    def setUp(self) -> None:
        super().setUp()
        self.other_tmp = tempfile.TemporaryDirectory()
        self.clone = Path(self.other_tmp.name).resolve() / "clone"

    def tearDown(self) -> None:
        self.other_tmp.cleanup()
        super().tearDown()

    def proven(self, test: str = PASSES) -> None:
        """The author's side: frozen contract, committed code, receipt run and committed."""
        self.freeze(test=test)
        self.commit()
        self.assertTrue(receiptlib.run(self.root, "S1.2")["passed"])
        self.commit("receipt")

    def fresh_clone(self) -> Path:
        done = subprocess.run(["git", "clone", "-q", str(self.root), str(self.clone)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        for key, value in (("user.email", "checker@example.com"), ("user.name", "Checker")):
            subprocess.run(["git", "-C", str(self.clone), "config", key, value], check=True)
        return self.clone


class SeparateCheck(Checker):
    def test_a_clean_checkout_records_a_pass(self) -> None:
        self.proven()
        clone = self.fresh_clone()
        verdict = verifylib.run(clone, "S1.2")
        self.assertEqual(verdict["verdict"], "pass")
        self.assertEqual(verdict["code"], receiptlib.read_receipt(self.root, "S1.2")["code"])
        self.assertEqual([r["result"] for r in verdict["results"]], ["pass", "pass", "shown"])
        self.assertTrue((clone / "plan/receipts/S1.2.check.json").is_file())
        self.assertEqual(verifylib.state(clone, "S1.2")[0], "pass")

    def test_code_that_only_passes_in_the_authors_checkout_records_a_fail(self) -> None:
        (self.root / ".gitignore").write_text("local.txt\n", encoding="utf-8")
        (self.root / "local.txt").write_text("only here\n", encoding="utf-8")
        self.proven(test=NEEDS_LOCAL)
        clone = self.fresh_clone()
        verdict = verifylib.run(clone, "S1.2")
        self.assertEqual(verdict["verdict"], "fail")
        self.assertEqual([r["result"] for r in verdict["results"]], ["fail", "fail", "shown"])
        status, reason = verifylib.state(clone, "S1.2")
        self.assertEqual((status, reason), ("fail", "the separate check failed (T1, T2)"))

    def test_the_authors_own_checkout_is_refused(self) -> None:
        self.proven()
        with self.assertRaisesRegex(verifylib.VerifyError, "this is the checkout the author's checks ran in"):
            verifylib.run(self.root, "S1.2")
        self.assertFalse((self.root / "plan/receipts/S1.2.check.json").exists())

    def test_a_different_code_version_is_refused(self) -> None:
        self.proven()
        clone = self.fresh_clone()
        (clone / "app.txt").write_text("ok, but different\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(clone), "commit", "-qam", "other"], check=True)
        with self.assertRaisesRegex(verifylib.VerifyError, "a different version of the code"):
            verifylib.run(clone, "S1.2")

    def test_a_checkout_with_leftovers_is_refused(self) -> None:
        self.proven()
        clone = self.fresh_clone()
        (clone / "build.log").write_text("left over\n", encoding="utf-8")
        with self.assertRaisesRegex(verifylib.VerifyError, r"isn't clean \(build.log\)"):
            verifylib.run(clone, "S1.2")

    def test_no_receipt_no_check(self) -> None:
        self.freeze()
        self.commit()
        clone = self.fresh_clone()
        with self.assertRaisesRegex(verifylib.VerifyError, "there's no receipt for S1.2 here"):
            verifylib.run(clone, "S1.2")

    def test_new_code_makes_the_verdict_stale(self) -> None:
        self.proven()
        clone = self.fresh_clone()
        verifylib.run(clone, "S1.2")
        subprocess.run(["git", "-C", str(clone), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(clone), "commit", "-qm", "verdict"], check=True)
        self.assertEqual(verifylib.state(clone, "S1.2")[0], "pass")
        (clone / "app.txt").write_text("ok, more\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(clone), "commit", "-qam", "more"], check=True)
        self.assertEqual(verifylib.state(clone, "S1.2"),
                         ("stale", "the code changed after the separate check, so it must be checked again"))

    def test_command_line(self) -> None:
        self.proven()
        clone = self.fresh_clone()
        done = subprocess.run([sys.executable, str(SCRIPT), "run", "S1.2"], capture_output=True, text=True,
                              cwd=clone, env=self.env, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Separate check for S1.2: PASS", done.stdout)
        done = subprocess.run([sys.executable, str(SCRIPT), "run", "S1.2"], capture_output=True, text=True,
                              cwd=self.root, env=self.env, timeout=120)
        self.assertEqual(done.returncode, 1)
        self.assertIn("Refused: this is the checkout the author's checks ran in", done.stderr)
        done = subprocess.run([sys.executable, str(SCRIPT), "show", "S1.2"], capture_output=True, text=True,
                              cwd=clone, env=self.env, timeout=120)
        self.assertIn("The separate check passed on commit", done.stdout)
        data = json.loads((clone / "plan/receipts/S1.2.check.json").read_text(encoding="utf-8"))
        self.assertEqual(data["verdict"], "pass")


if __name__ == "__main__":
    unittest.main()
