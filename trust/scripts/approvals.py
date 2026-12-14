#!/usr/bin/env python3
"""The owner's approvals, recorded the moment the owner sends `/approve`.

Only the host's prompt hook calls `record`, with the message the owner typed. The agent
never runs an approval step: it can read the records but not write them, and the hook
adapter blocks its attempts (see trust/hooks/trust_hook.py).

A record says what was approved (the words after `/approve`), when, in which host and
session, and the host's id for the message. The same message is recorded once, however
often its payload arrives.

`/approve plan` also records the exact version of `plan/plan.json` as it stood when the
owner sent the message. Any later change to the plan makes that approval stale until the
owner approves again. A plan that fails its check can't be approved.

`/approve S1.1` freezes that slice's contract, `plan/contracts/S1.1.json`, at the version
it had when the owner sent the message. A contract that changes afterwards is no longer
frozen. Until some contract is frozen, the hook keeps the agent from editing files outside
`plan/` in a project that has a Trust plan.

Records live in the repository's Git folder (`.git/trust/approvals.jsonl`), which is never
committed and which the hook guards. A folder without Git uses `.trust/approvals.jsonl`.

    python approvals.py list [repo]      the records, one per line
    python approvals.py list [repo] --json
    python approvals.py plan [repo]      whether the plan's approval is current, stale or missing
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contract as contractlib  # noqa: E402
import plan as planlib  # noqa: E402

FILE = "approvals.jsonl"
COMMAND = re.compile(r"\A\s*/(?:trust:)?approve(?![\w-])[ \t]*([^\r\n]*)")
AGENT_SHELL = "TRUST_AGENT_SHELL"
HOSTS = ("claude", "cursor")
PLAN = Path("plan") / "plan.json"
CONTRACTS = Path("plan") / "contracts"
SLICE = re.compile(r"\AS\d+\.\d+\Z")


class Refused(Exception):
    """An approval that must not be recorded, with the reason in plain words."""


def project_root(start: str | os.PathLike) -> Path:
    """The nearest folder at or above `start` that holds `.git` or `plan/plan.json`, else `start`."""
    here = Path(start).resolve()
    for folder in (here, *here.parents):
        if (folder / ".git").exists() or (folder / "plan" / "plan.json").is_file():
            return folder
    return here


def records_dir(root: str | os.PathLike) -> Path:
    """Where the records live: `<git common dir>/trust`, or `.trust` when there is no Git."""
    root = Path(root)
    git = root / ".git"
    if git.is_dir():
        return git / "trust"
    if git.is_file():
        # A worktree: `.git` names its own folder, whose `commondir` names the shared one.
        text = git.read_text(encoding="utf-8", errors="replace").strip()
        if text.startswith("gitdir:"):
            own = Path(text[len("gitdir:"):].strip())
            own = own if own.is_absolute() else (root / own)
            common = own / "commondir"
            if common.is_file():
                shared = Path(common.read_text(encoding="utf-8").strip())
                return ((shared if shared.is_absolute() else own / shared).resolve()) / "trust"
            return own.resolve() / "trust"
    return root / ".trust"


def records_file(root: str | os.PathLike) -> Path:
    return records_dir(root) / FILE


def subject(prompt: str) -> str | None:
    """The words after `/approve` on the first line, or None when the message isn't `/approve`."""
    match = COMMAND.match(prompt or "")
    if not match:
        return None
    return " ".join(match.group(1).split())


def message_id(host: str, payload: dict[str, Any]) -> str:
    """The host's id for this one message. Claude Code sends `prompt_id`, Cursor `generation_id`.
    Without one, the session, the text and the transcript's size so far stand in for it."""
    for key in ("prompt_id", "generation_id", "message_id"):
        value = payload.get(key)
        if isinstance(value, str) and value:
            return f"{host}:{value}"
    size = ""
    transcript = payload.get("transcript_path")
    if isinstance(transcript, str) and transcript:
        try:
            size = str(Path(transcript).stat().st_size)
        except OSError:
            size = "missing"
    basis = "\0".join([host, session(payload), str(payload.get("prompt") or ""), size])
    return f"{host}:sha256:{hashlib.sha256(basis.encode()).hexdigest()}"


def session(payload: dict[str, Any]) -> str:
    return str(payload.get("session_id") or payload.get("conversation_id") or "")


def read(root: str | os.PathLike) -> list[dict[str, Any]]:
    """Every record, oldest first. A damaged line is skipped, not trusted."""
    path = records_file(root)
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict) and isinstance(item.get("subject"), str):
            out.append(item)
    return out


def fingerprint(data: Any) -> str:
    """Any change to the content changes it; reformatting the file doesn't."""
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def plan_version(plan: dict[str, Any]) -> str:
    """The plan's fingerprint."""
    return fingerprint(plan)


def contract_version(root: str | os.PathLike, slice_id: str) -> str | None:
    """The fingerprint of a slice's contract file, or None when there's no readable contract."""
    path = Path(root) / CONTRACTS / f"{slice_id}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return fingerprint(data) if isinstance(data, dict) else None


def contract_to_approve(root: Path, slice_id: str) -> dict[str, Any]:
    """The version of a slice's contract an `/approve <slice>` sent now would freeze, or Refused.
    A contract must pass its check against the plan's card before it can be frozen."""
    version = contract_version(root, slice_id)
    if version is None:
        raise Refused(f"there's no readable contract for {slice_id} in "
                      f"{(CONTRACTS / (slice_id + '.json')).as_posix()} yet")
    try:
        plan = planlib.load(Path(root) / PLAN)
    except planlib.PlanError as exc:
        raise Refused(f"the plan can't be read, so the contract can't be checked ({exc})") from exc
    state, _ = plan_approval(root, plan)
    if state != "current":
        raise Refused("the plan isn't approved yet, so no contract can be frozen. Approve the plan first "
                      "with /approve plan" if state == "missing" else
                      "the plan changed after you approved it, so no contract can be frozen until you "
                      "approve this version with /approve plan")
    contract = json.loads((Path(root) / CONTRACTS / f"{slice_id}.json").read_text(encoding="utf-8"))
    if contract.get("slice") != slice_id:
        raise Refused(f"the contract in {slice_id}.json is for {contract.get('slice')!r}, not {slice_id}")
    problems = contractlib.check(plan, contract)
    if problems:
        raise Refused(f"the contract for {slice_id} isn't complete ({len(problems)} "
                      f"problem{'' if len(problems) == 1 else 's'}), starting with: {problems[0]}")
    return {"slice": slice_id, "version": version}


def frozen_contracts(root: str | os.PathLike) -> list[str]:
    """Slices whose latest contract approval names the contract exactly as it is now."""
    latest: dict[str, str] = {}
    for item in read(root):
        if isinstance(item.get("contract"), dict):
            latest[str(item["contract"].get("slice"))] = str(item["contract"].get("version"))
    return sorted(sid for sid, version in latest.items() if contract_version(root, sid) == version)


def plan_root(path: str | os.PathLike) -> Path:
    """The project a plan file belongs to: the folder above `plan/`, else the file's own folder."""
    folder = Path(path).resolve().parent
    return folder.parent if folder.name == "plan" else folder


def approving_plan(words: str) -> bool:
    return words.split()[:1] == ["plan"]


def plan_to_approve(root: Path) -> dict[str, Any]:
    """The version of the plan an `/approve plan` sent now would approve, or Refused."""
    path = Path(root) / PLAN
    if not path.is_file():
        raise Refused("there's no plan to approve yet")
    try:
        plan = planlib.load(path)
    except planlib.PlanError as exc:
        raise Refused(f"the plan file can't be read ({exc})") from exc
    if not planlib.has_part2(plan):
        raise Refused("the plan has no waves and slices yet, so there's nothing to approve")
    problems = planlib.check(plan, path.parent)
    if problems:
        raise Refused(f"the plan has {len(problems)} problem{'' if len(problems) == 1 else 's'} to fix first, "
                      f"starting with: {problems[0]}")
    return {"version": plan_version(plan), "revision": plan.get("revision"), "summary": planlib.summary(plan)}


def plan_approval(root: str | os.PathLike, plan: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    """("current" | "stale" | "missing", the latest plan approval). Current means it names
    exactly this version of the plan."""
    latest = next((item for item in reversed(read(root))
                   if approving_plan(item["subject"]) and isinstance(item.get("plan"), dict)), None)
    if latest is None:
        return "missing", None
    return ("current" if latest["plan"].get("version") == plan_version(plan) else "stale"), latest


def record(root: str | os.PathLike, host: str, payload: dict[str, Any],
           env: dict[str, str] | None = None, now: datetime | None = None) -> dict[str, Any] | None:
    """Record the approval in the owner's message. Returns the new record, or None when the
    message isn't `/approve` or was already recorded. Raises Refused when it must not count."""
    if host not in HOSTS:
        raise Refused(f"{host} isn't a host Trust knows")
    words = subject(str(payload.get("prompt") or ""))
    if words is None:
        return None
    env = os.environ if env is None else env
    if env.get(AGENT_SHELL):
        raise Refused("this session was started from an agent's shell, so its messages were written by "
                      "the agent, not typed by you")
    ident = message_id(host, payload)
    if any(item.get("message") == ident for item in read(root)):
        return None
    shown = plan_to_approve(Path(root)) if approving_plan(words) else None
    first = words.split()[0] if words else ""
    contract = contract_to_approve(Path(root), first) if SLICE.match(first) else None
    item = {
        "subject": words,
        "at": (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "host": host,
        "session": session(payload),
        "message": ident,
    }
    if shown:
        item["plan"] = shown
    if contract:
        item["contract"] = contract
    path = records_file(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n")
    return item


def describe(item: dict[str, Any]) -> str:
    what = item["subject"] or "(nothing named)"
    if isinstance(item.get("plan"), dict):
        what += f" (revision {item['plan'].get('revision')}, {item['plan'].get('version', '')[:15]})"
    if isinstance(item.get("contract"), dict):
        what += f" (contract {item['contract'].get('version', '')[:15]})"
    return f"{item['at']} · {what} · {item['host']}"


def main(argv: list[str]) -> int:
    args = [a for a in argv if a != "--json"]
    if not args or args[0] not in ("list", "plan") or len(args) > 2:
        print("usage: approvals.py list|plan [repo] [--json]", file=sys.stderr)
        return 2
    root = project_root(args[1] if len(args) == 2 else ".")
    if args[0] == "plan":
        path = root / PLAN
        try:
            state, item = plan_approval(root, planlib.load(path))
        except planlib.PlanError as exc:
            print(f"The plan can't be read: {exc}", file=sys.stderr)
            return 1
        if "--json" in argv:
            print(json.dumps({"state": state, "approval": item}, indent=2, ensure_ascii=False))
        elif state == "current":
            print(f"Approved: you approved this exact plan at {item['at']}.")
        elif state == "stale":
            print(f"Stale: the plan changed after you approved it at {item['at']}. Read it again and type /approve plan.")
        else:
            print("Not approved yet. Read the plan and type /approve plan.")
        return 0 if state == "current" else 3
    items = read(root)
    if "--json" in argv:
        print(json.dumps(items, indent=2, ensure_ascii=False))
    elif not items:
        print("No approvals recorded yet. You approve by typing /approve as your own message.")
    else:
        for item in items:
            print(describe(item))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
