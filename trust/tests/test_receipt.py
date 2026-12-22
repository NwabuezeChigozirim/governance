"""S3.2 (BLD-03): every check runs on the final code, and the receipt names exactly which code passed.

Each test builds a small Git repository with the sample plan, freezes a slice's contract the
way the owner does, and runs the slice's checks through receipt.py.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

TRUST = Path(__file__).resolve().parents[1]
SCRIPT = TRUST / "scripts" / "receipt.py"
HOOK = TRUST / "hooks" / "trust_hook.py"
sys.path.insert(0, str(TRUST / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import approvals  # noqa: E402
import receipt as receiptlib  # noqa: E402
from test_approvals import SAMPLE, tool, typed  # noqa: E402

PY = f'"{sys.executable}"'
PASSES = PY + ' -c "import sys; sys.exit(0 if open(\'app.txt\').read().startswith(\'ok\') else 1)"'
FAILS = PY + ' -c "import sys; print(\'not yet\'); sys.exit(1)"'


class Slice(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.env = {k: v for k, v in os.environ.items() if k != approvals.AGENT_SHELL}
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        self.git("config", "core.autocrlf", "false")
        shutil.copytree(SAMPLE, self.root / "plan")
        (self.root / "app.txt").write_text("ok\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def git(self, *args: str) -> str:
        done = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def commit(self, message: str = "work") -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD").strip()

    def approve(self, text: str) -> None:
        ident = f"m{len(approvals.read(self.root))}"
        approvals.record(self.root, "claude", typed("claude", text, ident=ident), env={})

    def freeze(self, sid: str = "S1.2", test: str = PASSES) -> None:
        """Draft the contract from the card, give each criterion a command, approve plan and contract."""
        import contract as contractlib
        plan = json.loads((self.root / "plan" / "plan.json").read_text(encoding="utf-8"))
        made = contractlib.draft(plan, sid)
        for item in made["criteria"]:
            item["command"] = test if item["kind"] == "test" else "show: two browsers side by side"
        folder = self.root / "plan" / "contracts"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{sid}.json").write_text(json.dumps(made, indent=2), encoding="utf-8")
        self.approve("/approve plan")
        self.approve(f"/approve {sid}")
        self.assertIn(sid, approvals.frozen_contracts(self.root))

    def cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                              cwd=self.root, env=self.env, timeout=120)


class Receipts(Slice):
    def test_the_receipt_names_the_exact_code_that_passed(self) -> None:
        self.freeze()
        head = self.commit()
        made = receiptlib.run(self.root, "S1.2")
        self.assertTrue(made["passed"])
        self.assertEqual(made["commit"], head)
        self.assertEqual(made["code"], receiptlib.code_version(self.root))
        self.assertEqual(made["contract"], approvals.contract_version(self.root, "S1.2"))
        self.assertEqual([r["result"] for r in made["results"]], ["pass", "pass", "shown"])
        self.assertEqual(json.loads((self.root / "plan/receipts/S1.2.json").read_text(encoding="utf-8")), made)
        self.assertEqual(receiptlib.state(self.root, "S1.2")[0], "proven")

    def test_committing_the_receipt_keeps_it_matching(self) -> None:
        self.freeze()
        self.commit()
        receiptlib.run(self.root, "S1.2")
        self.commit("receipt")
        self.assertEqual(receiptlib.state(self.root, "S1.2")[0], "proven")
        self.assertIn("is proven: every check passed", receiptlib.close(self.root, "S1.2"))

    def test_editing_after_a_check_makes_the_receipt_stale(self) -> None:
        self.freeze()
        self.commit()
        receiptlib.run(self.root, "S1.2")
        (self.root / "app.txt").write_text("ok, and more\n", encoding="utf-8")
        status, reason = receiptlib.state(self.root, "S1.2")
        self.assertEqual(status, "stale")
        self.assertIn("app.txt", reason)
        self.commit("more")
        status, reason = receiptlib.state(self.root, "S1.2")
        self.assertEqual((status, reason.split(",")[0]), ("stale", "the code changed after the checks ran"))
        with self.assertRaisesRegex(receiptlib.ReceiptError, "can't close: the code changed"):
            receiptlib.close(self.root, "S1.2")
        receiptlib.run(self.root, "S1.2")
        self.assertEqual(receiptlib.state(self.root, "S1.2")[0], "proven")

    def test_a_changed_contract_makes_the_receipt_stale(self) -> None:
        self.freeze()
        self.commit()
        receiptlib.run(self.root, "S1.2")
        path = self.root / "plan/contracts/S1.2.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["criteria"][0]["command"] = "echo changed"
        path.write_text(json.dumps(data), encoding="utf-8")
        self.commit("contract edit")
        status, reason = receiptlib.state(self.root, "S1.2")
        self.assertEqual(status, "stale")
        self.assertIn("contract changed after the checks ran", reason)

    def test_closing_with_a_failing_check_is_refused(self) -> None:
        self.freeze(test=FAILS)
        self.commit()
        made = receiptlib.run(self.root, "S1.2")
        self.assertFalse(made["passed"])
        self.assertEqual(made["results"][0]["exit"], 1)
        self.assertIn("not yet", made["results"][0]["output"])
        self.assertEqual(receiptlib.state(self.root, "S1.2")[0], "failing")
        with self.assertRaisesRegex(receiptlib.ReceiptError, r"can't close: 2 checks failed \(T1, T2\)"):
            receiptlib.close(self.root, "S1.2")

    def test_a_missing_receipt_cant_close(self) -> None:
        self.freeze()
        self.commit()
        with self.assertRaisesRegex(receiptlib.ReceiptError, "no receipt for S1.2 yet"):
            receiptlib.close(self.root, "S1.2")

    def test_checks_run_only_on_committed_code(self) -> None:
        self.freeze()
        self.commit()
        (self.root / "new.txt").write_text("draft\n", encoding="utf-8")
        with self.assertRaisesRegex(receiptlib.ReceiptError, r"aren't committed \(new.txt\)"):
            receiptlib.run(self.root, "S1.2")
        self.assertFalse((self.root / "plan/receipts/S1.2.json").exists())

    def test_checks_need_a_frozen_contract(self) -> None:
        self.freeze()
        self.commit()
        with self.assertRaisesRegex(receiptlib.ReceiptError, "S1.1's contract isn't frozen"):
            receiptlib.run(self.root, "S1.1")

    def test_the_fingerprint_ignores_line_endings_in_the_checkout(self) -> None:
        self.git("config", "core.autocrlf", "true")
        self.freeze()
        self.commit()
        before = receiptlib.code_version(self.root)
        (self.root / "app.txt").unlink()
        self.git("checkout", "--", "app.txt")
        self.assertEqual(receiptlib.code_version(self.root), before)


class CommandLine(Slice):
    def test_run_close_and_show(self) -> None:
        self.freeze()
        self.commit()
        done = self.cli("run", "S1.2")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Receipt for S1.2: passed", done.stdout)
        self.assertIn("Wrote plan/receipts/S1.2.json", done.stdout)
        done = self.cli("close", "S1.2")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("S1.2 is proven", done.stdout)
        self.assertIn("Every check passed", self.cli("show", "S1.2").stdout)

    def test_a_failing_run_and_a_refused_close_exit_1(self) -> None:
        self.freeze(test=FAILS)
        self.commit()
        self.assertEqual(self.cli("run", "S1.2").returncode, 1)
        done = self.cli("close", "S1.2")
        self.assertEqual(done.returncode, 1)
        self.assertIn("Refused: S1.2 can't close: 2 checks failed", done.stderr)


class HandWrittenReceipts(Slice):
    def hook(self, host: str, payload: dict) -> str:
        if "cwd" in payload:
            payload["cwd"] = str(self.root)
        if "workspace_roots" in payload:
            payload["workspace_roots"] = [str(self.root)]
        done = subprocess.run([sys.executable, str(HOOK), host, "tool"], input=json.dumps(payload),
                              capture_output=True, text=True, cwd=self.root, env=self.env, timeout=30)
        return done.stdout

    def test_the_agent_cant_write_a_receipt_by_hand(self) -> None:
        self.freeze()
        for host in ("claude", "cursor"):
            with self.subTest(host=host):
                name = "Write" if host == "claude" else "edit_file"
                out = self.hook(host, tool(host, name, file_path=str(self.root / "plan/receipts/S1.2.json"),
                                           content="{}"))
                self.assertIn("a receipt is written only by running the slice's checks", out)
                out = self.hook(host, tool(host, "Bash" if host == "claude" else "Shell",
                                           command="echo {} > plan/receipts/S1.2.json"))
                self.assertIn("a receipt is written only by running the slice's checks", out)
                out = self.hook(host, tool(host, "Bash" if host == "claude" else "Shell",
                                           command=f'python3 "{SCRIPT}" run S1.2'))
                self.assertNotIn("deny", out)


if __name__ == "__main__":
    unittest.main()
