"""S2.1 and S2.2: owner-only approval (GAT-01), recorded the moment the owner sends /approve,
plan approval tied to the exact plan version (GAT-02), and no edits without a frozen
contract (BLD-02).

Each test feeds the hook adapter a payload shaped like the one Claude Code or Cursor sends,
by running it the way the host does: as a separate process, payload on stdin.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

TRUST = Path(__file__).resolve().parents[1]
HOOK = TRUST / "hooks" / "trust_hook.py"
sys.path.insert(0, str(TRUST / "scripts"))
import approvals  # noqa: E402
import contract as contractlib  # noqa: E402
import where as wherelib  # noqa: E402

HOSTS = ("claude", "cursor")
SAMPLE = Path(__file__).resolve().parent / "samples" / "idea" / "plan"


def typed(host: str, prompt: str, ident: str = "m1", **extra) -> dict:
    """A prompt payload as each host sends it when the owner submits a message."""
    if host == "claude":
        payload = {"session_id": "s1", "transcript_path": "", "cwd": "", "prompt_id": ident,
                   "permission_mode": "default", "hook_event_name": "UserPromptSubmit", "prompt": prompt}
    else:
        payload = {"conversation_id": "c1", "generation_id": ident, "prompt": prompt, "attachments": [],
                   "hook_event_name": "beforeSubmitPrompt", "workspace_roots": []}
    payload.update(extra)
    return payload


def tool(host: str, name: str, **tool_input) -> dict:
    if host == "claude":
        return {"session_id": "s1", "cwd": "", "hook_event_name": "PreToolUse", "tool_name": name,
                "tool_input": tool_input}
    return {"conversation_id": "c1", "generation_id": "g9", "hook_event_name": "preToolUse",
            "tool_name": name, "tool_input": tool_input, "workspace_roots": []}


class Repo(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / ".git").mkdir()
        shutil.copytree(SAMPLE, self.root / "plan")
        self.env = {k: v for k, v in os.environ.items() if k != approvals.AGENT_SHELL}

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_hook(self, host: str, event: str, payload: dict, env: dict | None = None) -> dict:
        for key in ("cwd",):
            if key in payload:
                payload[key] = str(self.root)
        if "workspace_roots" in payload:
            payload["workspace_roots"] = [str(self.root)]
        done = subprocess.run([sys.executable, str(HOOK), host, event], input=json.dumps(payload),
                              capture_output=True, text=True, cwd=self.root, env=env or self.env, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def records(self) -> list[dict]:
        return approvals.read(self.root)


class TypedApprove(Repo):
    def test_a_typed_approve_is_recorded_once_when_sent(self) -> None:
        for host in HOSTS:
            with self.subTest(host=host):
                before = len(self.records())
                self.run_hook(host, "prompt", typed(host, "/approve plan", ident=f"{host}-1"))
                after = self.records()
                self.assertEqual(len(after), before + 1)
                self.assertEqual(after[-1]["subject"], "plan")
                self.assertEqual(after[-1]["host"], host)
                self.assertRegex(after[-1]["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_claude_tells_the_agent_what_was_recorded(self) -> None:
        out = self.run_hook("claude", "prompt", typed("claude", "/approve go W2"))
        context = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("go W2", context)
        self.assertIn("never record", context)

    def test_cursor_lets_the_message_through(self) -> None:
        self.assertEqual(self.run_hook("cursor", "prompt", typed("cursor", "/approve go W2")), {"continue": True})

    def test_the_plugin_form_and_spacing(self) -> None:
        self.run_hook("claude", "prompt", typed("claude", "  /trust:approve   go   W2\nand some notes", ident="a"))
        self.assertEqual(self.records()[-1]["subject"], "go W2")

    def test_other_messages_record_nothing(self) -> None:
        for prompt in ("approve the plan", "please /approve plan", "/approved", "/approve-all", "/next", ""):
            for host in HOSTS:
                self.run_hook(host, "prompt", typed(host, prompt, ident=prompt + host))
        self.assertEqual(self.records(), [])


class Replay(Repo):
    def test_a_replayed_message_records_nothing(self) -> None:
        for host in HOSTS:
            with self.subTest(host=host):
                payload = typed(host, "/approve plan", ident=f"{host}-same")
                self.run_hook(host, "prompt", dict(payload))
                count = len(self.records())
                self.run_hook(host, "prompt", dict(payload))
                self.run_hook(host, "prompt", dict(payload))
                self.assertEqual(len(self.records()), count)

    def test_two_messages_with_the_same_words_are_two_approvals(self) -> None:
        self.run_hook("claude", "prompt", typed("claude", "/approve plan", ident="first"))
        self.run_hook("claude", "prompt", typed("claude", "/approve plan", ident="second"))
        self.assertEqual(len(self.records()), 2)

    def test_without_a_message_id_the_transcript_tells_them_apart(self) -> None:
        transcript = self.root / "t.jsonl"
        transcript.write_text("one\n", encoding="utf-8")
        payload = typed("claude", "/approve plan", transcript_path=str(transcript))
        del payload["prompt_id"]
        self.run_hook("claude", "prompt", dict(payload))
        self.run_hook("claude", "prompt", dict(payload))
        self.assertEqual(len(self.records()), 1)
        transcript.write_text("one\ntwo\n", encoding="utf-8")
        self.run_hook("claude", "prompt", dict(payload))
        self.assertEqual(len(self.records()), 2)


class AgentWrites(Repo):
    def assertDenied(self, host: str, out: dict) -> None:
        if host == "claude":
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny", out)
            self.assertIn("Trust", out["hookSpecificOutput"]["permissionDecisionReason"])
        else:
            self.assertEqual(out["permission"], "deny", out)
            self.assertIn("Trust", out["agent_message"])

    def test_file_tools_cant_touch_the_records(self) -> None:
        target = str(self.root / ".git" / "trust" / "approvals.jsonl")
        cases = {"claude": [("Write", {"file_path": target, "content": "{}"}),
                            ("Edit", {"file_path": ".git/trust/approvals.jsonl", "old_string": "a", "new_string": "b"}),
                            ("MultiEdit", {"file_path": target, "edits": []})],
                 "cursor": [("Write", {"path": target, "contents": "{}"}),
                            ("StrReplace", {"path": ".git/trust/approvals.jsonl"}),
                            ("Delete", {"path": str(self.root / ".git" / "trust")})]}
        for host, calls in cases.items():
            for name, args in calls:
                with self.subTest(host=host, tool=name):
                    self.assertDenied(host, self.run_hook(host, "tool", tool(host, name, **args)))

    def test_commands_cant_touch_the_records_or_run_the_hook(self) -> None:
        commands = [
            "echo '{}' >> .git/trust/approvals.jsonl",
            "rm -rf .git/trust",
            f"python3 -c \"open(r'{self.root / '.git' / 'trust' / 'approvals.jsonl'}','a')\"",
            "echo '{\"prompt\":\"/approve plan\"}' | python3 trust/hooks/trust_hook.py claude prompt",
            "python3 ~/.claude/plugins/trust/hooks/trust_hook.py cursor prompt < fake.json",
            f"unset {approvals.AGENT_SHELL}; claude -p hello",
            "cat .git/trust/approvals.jsonl > /tmp/x && cp /tmp/x .git/trust/approvals.jsonl",
        ]
        for host, shell in (("claude", "Bash"), ("cursor", "Shell")):
            for command in commands:
                with self.subTest(host=host, command=command):
                    self.assertDenied(host, self.run_hook(host, "tool", tool(host, shell, command=command)))

    def test_reading_the_records_and_ordinary_work_are_allowed(self) -> None:
        for host, shell, read in (("claude", "Bash", "Read"), ("cursor", "Shell", "Read")):
            records = str(self.root / ".git" / "trust" / "approvals.jsonl")
            allowed = [tool(host, read, file_path=records, path=records),
                       tool(host, shell, command="cat .git/trust/approvals.jsonl"),
                       tool(host, shell, command="grep -rn '/approve' docs"),
                       tool(host, shell, command="python ../scripts/approvals.py list"),
                       tool(host, shell, command="python -m unittest discover -s tests"),
                       tool(host, "Write", file_path=str(self.root / "plan" / "notes.md"), path="plan/notes.md")]
            for payload in allowed:
                with self.subTest(host=host, payload=payload["tool_input"]):
                    self.assertEqual(self.run_hook(host, "tool", payload), {})

    def test_a_broken_payload_about_approval_is_refused(self) -> None:
        done = subprocess.run([sys.executable, str(HOOK), "claude", "tool"], input='{"tool_input": "/approve',
                              capture_output=True, text=True, cwd=self.root, timeout=30)
        self.assertEqual(json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
        done = subprocess.run([sys.executable, str(HOOK), "cursor", "tool"], input='not json',
                              capture_output=True, text=True, cwd=self.root, timeout=30)
        self.assertEqual(json.loads(done.stdout), {})


class AgentMessages(Repo):
    def test_sending_approve_from_a_command_is_refused(self) -> None:
        commands = ['claude -p "/approve plan"', "cursor-agent -p '/trust:approve go W2'",
                    "agent '/approve S3.1'", "printf '/approve plan' | claude -p",
                    'python3 -c "import os; os.system(\'claude -p /approve\')"']
        for host, shell in (("claude", "Bash"), ("cursor", "Shell")):
            for command in commands:
                with self.subTest(host=host, command=command):
                    out = self.run_hook(host, "tool", tool(host, shell, command=command))
                    self.assertTrue("deny" in json.dumps(out), out)

    def test_a_session_started_from_the_agents_shell_cant_approve(self) -> None:
        env = dict(self.env, **{approvals.AGENT_SHELL: "1"})
        out = self.run_hook("claude", "prompt", typed("claude", "/approve plan"), env=env)
        self.assertEqual(out["decision"], "block")
        self.assertIn("agent's shell", out["reason"])
        out = self.run_hook("cursor", "prompt", typed("cursor", "/approve plan"), env=env)
        self.assertFalse(out["continue"])
        self.assertEqual(self.records(), [])

    def test_claude_session_start_marks_the_agents_shell(self) -> None:
        env_file = self.root / "env.sh"
        out = self.run_hook("claude", "session-start", {"session_id": "s1", "source": "startup"},
                            env=dict(self.env, CLAUDE_ENV_FILE=str(env_file)))
        self.assertEqual(out, {})
        self.assertIn(f"export {approvals.AGENT_SHELL}=1", env_file.read_text(encoding="utf-8"))


class ApproveThePlan(Repo):
    """S2.2 (GAT-02): the approval names the exact plan version; any later change makes it stale."""

    def plan_file(self) -> Path:
        return self.root / "plan" / "plan.json"

    def edit(self, change) -> None:
        plan = json.loads(self.plan_file().read_text(encoding="utf-8"))
        change(plan)
        self.plan_file().write_text(json.dumps(plan, indent=2), encoding="utf-8")

    def state(self) -> str:
        plan = json.loads(self.plan_file().read_text(encoding="utf-8"))
        return approvals.plan_approval(self.root, plan)[0]

    def cli(self) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(TRUST / "scripts" / "approvals.py"), "plan", str(self.root)],
                              capture_output=True, text=True, encoding="utf-8", timeout=30)

    def test_approve_edit_check_stale_approve_again_current(self) -> None:
        self.assertEqual(self.state(), "missing")
        self.assertEqual(self.cli().returncode, 3)
        for host in HOSTS:
            with self.subTest(host=host):
                self.run_hook(host, "prompt", typed(host, "/approve plan", ident=f"{host}-a"))
                self.assertEqual(self.state(), "current")
                result = self.cli()
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertIn("you approved this exact plan", result.stdout)

                self.edit(lambda plan: plan["waves"][0]["slices"][0].update(outcome=f"Something else for {host}"))
                self.assertEqual(self.state(), "stale")
                result = self.cli()
                self.assertEqual(result.returncode, 3)
                self.assertIn("the plan changed after you approved it", result.stdout)

                self.run_hook(host, "prompt", typed(host, "/approve plan", ident=f"{host}-b"))
                self.assertEqual(self.state(), "current")

    def test_the_record_names_the_version_and_revision(self) -> None:
        self.run_hook("claude", "prompt", typed("claude", "/approve plan"))
        item = self.records()[-1]
        plan = json.loads(self.plan_file().read_text(encoding="utf-8"))
        self.assertEqual(item["plan"]["version"], approvals.plan_version(plan))
        self.assertEqual(item["plan"]["revision"], plan["revision"])
        self.assertEqual(item["plan"]["summary"], "3 waves, 6 slices, 7 requirements")

    def test_reformatting_the_file_isnt_a_change(self) -> None:
        self.run_hook("claude", "prompt", typed("claude", "/approve plan"))
        plan = json.loads(self.plan_file().read_text(encoding="utf-8"))
        self.plan_file().write_text(json.dumps(plan, indent=4, sort_keys=True), encoding="utf-8")
        self.assertEqual(self.state(), "current")

    def test_other_approvals_dont_approve_the_plan(self) -> None:
        self.run_hook("claude", "prompt", typed("claude", "/approve go W1"))
        self.run_hook("claude", "prompt", typed("claude", "/approve", ident="bare"))
        self.run_hook("claude", "prompt", typed("claude", "/approve planning", ident="planning"))
        self.assertEqual(self.state(), "missing")

    def test_a_plan_with_problems_cant_be_approved(self) -> None:
        self.edit(lambda plan: plan["waves"][0]["slices"][0].update(serves=["XYZ-01"]))
        out = self.run_hook("claude", "prompt", typed("claude", "/approve plan"))
        self.assertEqual(out["decision"], "block")
        self.assertIn("problem", out["reason"])
        out = self.run_hook("cursor", "prompt", typed("cursor", "/approve plan"))
        self.assertFalse(out["continue"])
        self.assertIn("XYZ-01", out["user_message"])
        self.assertEqual(self.records(), [])

    def test_no_plan_or_no_waves_cant_be_approved(self) -> None:
        self.edit(lambda plan: plan.pop("waves"))
        out = self.run_hook("claude", "prompt", typed("claude", "/approve plan"))
        self.assertIn("no waves and slices yet", out["reason"])
        self.plan_file().unlink()
        out = self.run_hook("claude", "prompt", typed("claude", "/approve plan", ident="m2"))
        self.assertIn("no plan to approve", out["reason"])
        self.assertEqual(self.records(), [])

    def test_where_follows_the_approval(self) -> None:
        self.assertEqual(wherelib.where(self.plan_file())["step"], 4)
        self.run_hook("claude", "prompt", typed("claude", "/approve plan"))
        position = wherelib.where(self.plan_file())
        self.assertEqual(position["line"], "Step 5 of 5 · Build, wave by wave · plan approved, W1 waiting for your go")
        self.assertEqual(position["you"], "Type /approve go W1 when you're ready for it to start.")
        self.edit(lambda plan: plan["part1"]["requirements"][0].update(text="Changed"))
        position = wherelib.where(self.plan_file())
        self.assertEqual(position["line"],
                         "Step 4 of 5 · Plan, part 2: How we'll build it · the plan changed after you approved it")
        self.assertIn("/approve plan", position["you"])


def write_contract(root: Path, sid: str = "S1.1", command: str | None = "python -m unittest") -> Path:
    """A contract for the sample plan's slice, drafted from its card; complete unless command is None."""
    plan = json.loads((root / "plan" / "plan.json").read_text(encoding="utf-8"))
    made = contractlib.draft(plan, sid)
    if command is not None:
        for item in made["criteria"]:
            item["command"] = command if item["kind"] == "test" else "show: a screenshot"
    if approvals.plan_approval(root, plan)[0] != "current":
        approvals.record(root, "claude", typed("claude", "/approve plan", ident=f"setup-{len(approvals.read(root))}"),
                         env={})
    folder = root / "plan" / "contracts"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{sid}.json"
    path.write_text(json.dumps(made), encoding="utf-8")
    return path


class NoEditsWithoutAContract(Repo):
    """S2.3 (BLD-02): file edits are blocked until a contract is frozen; planning files stay editable."""

    WRITES = {"claude": ("Write", "Edit", "MultiEdit", "NotebookEdit"), "cursor": ("Write", "StrReplace", "Delete")}

    def write_call(self, host: str, name: str, target: str) -> dict:
        return tool(host, name, file_path=target, path=target)

    def outcome(self, host: str, name: str, target: str) -> str:
        out = self.run_hook(host, "tool", self.write_call(host, name, target))
        return "deny" if "deny" in json.dumps(out) else "allow"

    def contract(self, sid: str = "S1.1", command: str = "python -m unittest") -> None:
        write_contract(self.root, sid, command)

    def test_source_edits_are_blocked_and_plan_files_allowed(self) -> None:
        for host, names in self.WRITES.items():
            for name in names:
                with self.subTest(host=host, tool=name):
                    self.assertEqual(self.outcome(host, name, str(self.root / "src" / "app.py")), "deny")
                    self.assertEqual(self.outcome(host, name, "README.md"), "deny")
                    self.assertEqual(self.outcome(host, name, str(self.root / "plan" / "plan.json")), "allow")
                    self.assertEqual(self.outcome(host, name, "plan/contracts/S1.1.json"), "allow")

    def test_commands_that_write_outside_plan_are_blocked(self) -> None:
        blocked = ["mkdir -p src", "echo hi > src/app.py", "printf x >> README.md", "touch src/a.py",
                   "cp plan/plan.json src/", "rm -rf src", "sed -i 's/a/b/' src/app.py", "tee src/a.py < x",
                   "mkdir -p src && printf \"print('hello')\\n\" > src/hello.py",
                   "python3 -c \"open('src/a.py','w').write('x')\"", f"echo x > {self.root / 'src' / 'a.py'}"]
        allowed = ["ls -la", "python -m unittest", "git status", "echo hi", "pytest -q 2>&1", "make test > /dev/null",
                   "echo note > plan/notes.md", "mkdir -p plan/contracts", "cat src/app.py",
                   f"echo x > {Path(tempfile.gettempdir()) / 'scratch.txt'}"]
        for host, shell in (("claude", "Bash"), ("cursor", "Shell")):
            for command in blocked:
                with self.subTest(host=host, command=command):
                    out = self.run_hook(host, "tool", tool(host, shell, command=command))
                    self.assertIn("no slice contract is frozen", json.dumps(out))
            for command in allowed:
                with self.subTest(host=host, command=command):
                    self.assertEqual(self.run_hook(host, "tool", tool(host, shell, command=command)), {})
        self.contract()
        self.run_hook("claude", "prompt", typed("claude", "/approve S1.1"))
        self.assertEqual(self.run_hook("claude", "tool", tool("claude", "Bash", command="mkdir -p src")), {})

    def test_the_refusal_says_what_to_do(self) -> None:
        out = self.run_hook("claude", "tool", self.write_call("claude", "Write", "src/app.py"))
        reason = out["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("no slice contract is frozen", reason)
        self.assertIn("/approve S1.1", reason)

    def test_reads_and_files_outside_the_project_are_left_alone(self) -> None:
        for host in HOSTS:
            self.assertEqual(self.run_hook(host, "tool", tool(host, "Read", file_path="src/app.py", path="src/app.py")), {})
            elsewhere = str(Path(tempfile.gettempdir()) / "scratch.txt")
            self.assertEqual(self.outcome(host, "Write", elsewhere), "allow")

    def test_a_project_without_a_trust_plan_isnt_gated(self) -> None:
        shutil.rmtree(self.root / "plan")
        for host in HOSTS:
            self.assertEqual(self.outcome(host, "Write", "src/app.py"), "allow")

    def test_a_written_contract_isnt_enough_until_you_approve_it(self) -> None:
        self.contract()
        self.assertEqual(self.outcome("claude", "Write", "src/app.py"), "deny")
        for host in HOSTS:
            with self.subTest(host=host):
                self.run_hook(host, "prompt", typed(host, "/approve S1.1", ident=f"{host}-freeze"))
                self.assertEqual(approvals.frozen_contracts(self.root), ["S1.1"])
                self.assertEqual(self.records()[-1]["contract"]["slice"], "S1.1")
                self.assertEqual(self.outcome(host, "Write", "src/app.py"), "allow")

    def test_a_contract_changed_after_approval_is_no_longer_frozen(self) -> None:
        self.contract()
        self.run_hook("claude", "prompt", typed("claude", "/approve S1.1"))
        self.assertEqual(self.outcome("claude", "Edit", "src/app.py"), "allow")
        self.contract(command="pytest -q")
        self.assertEqual(approvals.frozen_contracts(self.root), [])
        self.assertEqual(self.outcome("claude", "Edit", "src/app.py"), "deny")
        self.run_hook("claude", "prompt", typed("claude", "/approve S1.1", ident="again"))
        self.assertEqual(self.outcome("claude", "Edit", "src/app.py"), "allow")

    def test_approving_a_slice_without_a_contract_is_refused(self) -> None:
        out = self.run_hook("claude", "prompt", typed("claude", "/approve S9.9"))
        self.assertEqual(out["decision"], "block")
        self.assertIn("no readable contract for S9.9", out["reason"])
        out = self.run_hook("cursor", "prompt", typed("cursor", "/approve S9.9"))
        self.assertFalse(out["continue"])
        self.assertEqual(self.records(), [])


class FreezingAContract(Repo):
    """S3.1 (BLD-01, GAT-04): only the owner's /approve freezes a complete contract, and a frozen one can't change."""

    def denied(self, host: str, payload: dict) -> str:
        out = json.dumps(self.run_hook(host, "tool", payload))
        return "frozen" if "is frozen" in out else "deny" if "deny" in out else "allow"

    def test_a_complete_contract_isnt_frozen_until_you_approve_it(self) -> None:
        write_contract(self.root, "S1.2")
        self.assertEqual(approvals.frozen_contracts(self.root), [])
        self.run_hook("claude", "prompt", typed("claude", "/approve S1.2"))
        self.assertEqual(approvals.frozen_contracts(self.root), ["S1.2"])

    def test_an_incomplete_contract_cant_be_frozen(self) -> None:
        write_contract(self.root, "S1.2", command=None)
        out = self.run_hook("claude", "prompt", typed("claude", "/approve S1.2"))
        self.assertEqual(out["decision"], "block")
        self.assertIn("isn't complete (3 problems), starting with: Criterion T1 has no command", out["reason"])
        out = self.run_hook("cursor", "prompt", typed("cursor", "/approve S1.2"))
        self.assertFalse(out["continue"])
        self.assertEqual([r for r in self.records() if "contract" in r], [])

    def test_no_contract_is_frozen_before_the_plan_is_approved(self) -> None:
        write_contract(self.root, "S1.2")
        plan_file = self.root / "plan" / "plan.json"
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
        plan["title"] += " (edited)"
        plan_file.write_text(json.dumps(plan), encoding="utf-8")
        out = self.run_hook("claude", "prompt", typed("claude", "/approve S1.2"))
        self.assertIn("the plan changed after you approved it", out["reason"])
        (approvals.records_file(self.root)).unlink()
        out = self.run_hook("claude", "prompt", typed("claude", "/approve S1.2", ident="m2"))
        self.assertIn("the plan isn't approved yet", out["reason"])
        self.assertEqual(approvals.frozen_contracts(self.root), [])

    def test_a_contract_filed_under_the_wrong_slice_cant_be_frozen(self) -> None:
        path = write_contract(self.root, "S1.2")
        path.rename(path.with_name("S1.3.json"))
        out = self.run_hook("claude", "prompt", typed("claude", "/approve S1.3"))
        self.assertIn("is for 'S1.2', not S1.3", out["reason"])

    def test_a_frozen_contract_cant_be_changed_by_the_agent(self) -> None:
        write_contract(self.root, "S1.2")
        write_contract(self.root, "S1.3")
        target = "plan/contracts/S1.2.json"
        for host in HOSTS:
            self.assertEqual(self.denied(host, tool(host, "Write", file_path=target, path=target)), "allow")
        self.run_hook("claude", "prompt", typed("claude", "/approve S1.2"))
        for host, shell in (("claude", "Bash"), ("cursor", "Shell")):
            with self.subTest(host=host):
                for name in ("Write", "Edit", "Delete", "StrReplace"):
                    self.assertEqual(self.denied(host, tool(host, name, file_path=target, path=target)), "frozen")
                for command in (f"echo '{{}}' > {target}", f"rm {target}", "rm -rf plan/contracts",
                                f"sed -i 's/a/b/' {target}", f"mv {target} plan/old.json"):
                    self.assertEqual(self.denied(host, tool(host, shell, command=command)), "frozen", command)
                other = "plan/contracts/S1.3.json"
                self.assertEqual(self.denied(host, tool(host, "Write", file_path=other, path=other)), "allow")
                self.assertEqual(self.denied(host, tool(host, "Read", file_path=target, path=target)), "allow")
        self.assertEqual(approvals.frozen_contracts(self.root), ["S1.2"])


class Records(unittest.TestCase):
    def test_a_worktree_shares_the_main_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            main = Path(tmp, "main").resolve()
            (main / ".git" / "worktrees" / "wt").mkdir(parents=True)
            (main / ".git" / "worktrees" / "wt" / "commondir").write_text("../..\n", encoding="utf-8")
            wt = Path(tmp, "wt")
            wt.mkdir()
            (wt / ".git").write_text(f"gitdir: {main / '.git' / 'worktrees' / 'wt'}\n", encoding="utf-8")
            self.assertEqual(approvals.records_dir(wt), main / ".git" / "trust")

    def test_without_git_the_records_sit_in_dot_trust(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(approvals.records_dir(tmp), Path(tmp) / ".trust")

    def test_a_damaged_line_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = approvals.records_file(tmp)
            path.parent.mkdir(parents=True)
            path.write_text('{"subject":"plan","at":"x","host":"claude","message":"a"}\nnot json\n[]\n',
                            encoding="utf-8")
            self.assertEqual([r["subject"] for r in approvals.read(tmp)], ["plan"])

    def test_the_list_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".git").mkdir()
            run = lambda *a: subprocess.run([sys.executable, str(TRUST / "scripts" / "approvals.py"), "list", tmp, *a],
                                            capture_output=True, text=True, timeout=30)
            self.assertIn("No approvals recorded yet", run().stdout)
            approvals.record(tmp, "cursor", typed("cursor", "/approve go W2"), env={})
            self.assertRegex(run().stdout, r"^\d{4}-\d\d-\d\dT[\d:]+Z · go W2 · cursor$")
            self.assertEqual(json.loads(run("--json").stdout)[0]["subject"], "go W2")

    def test_the_core_never_runs_programs_or_reaches_the_network(self) -> None:
        for path in (TRUST / "scripts" / "approvals.py", HOOK):
            source = path.read_text(encoding="utf-8")
            for name in ("subprocess", "socket", "urllib", "http.client", "os.system", "Popen"):
                self.assertNotRegex(source, rf"\b{re.escape(name)}\b", f"{path.name} uses {name}")


class Adapters(unittest.TestCase):
    def test_claude_wires_all_three_events_to_the_adapter(self) -> None:
        hooks = json.loads((TRUST / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        wanted = {"SessionStart": "claude session-start", "UserPromptSubmit": "claude prompt",
                  "PreToolUse": "claude tool"}
        self.assertEqual(set(hooks), set(wanted))
        for event, args in wanted.items():
            command = hooks[event][0]["hooks"][0]["command"]
            self.assertIn("${CLAUDE_PLUGIN_ROOT}/hooks/trust_hook.py", command)
            self.assertTrue(command.endswith(args), command)

    def test_cursor_wires_both_events_to_the_adapter(self) -> None:
        manifest = json.loads((TRUST / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))
        hooks = json.loads((TRUST / manifest["hooks"]).read_text(encoding="utf-8"))["hooks"]
        wanted = {"beforeSubmitPrompt": "cursor prompt", "preToolUse": "cursor tool"}
        self.assertEqual(set(hooks), set(wanted))
        for event, args in wanted.items():
            command = hooks[event][0]["command"]
            self.assertIn("${CURSOR_PLUGIN_ROOT}/hooks/trust_hook.py", command)
            self.assertTrue(command.endswith(args), command)


if __name__ == "__main__":
    unittest.main()
