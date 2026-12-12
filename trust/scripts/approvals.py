#!/usr/bin/env python3
"""The owner's approvals, recorded the moment the owner sends `/approve`.

Only the host's prompt hook calls `record`, with the message the owner typed. The agent
never runs an approval step: it can read the records but not write them, and the hook
adapter blocks its attempts (see trust/hooks/trust_hook.py).

A record says what was approved (the words after `/approve`), when, in which host and
session, and the host's id for the message. The same message is recorded once, however
often its payload arrives.

Records live in the repository's Git folder (`.git/trust/approvals.jsonl`), which is never
committed and which the hook guards. A folder without Git uses `.trust/approvals.jsonl`.

    python approvals.py list [repo]      the records, one per line
    python approvals.py list [repo] --json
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

FILE = "approvals.jsonl"
COMMAND = re.compile(r"\A\s*/(?:trust:)?approve(?![\w-])[ \t]*([^\r\n]*)")
AGENT_SHELL = "TRUST_AGENT_SHELL"
HOSTS = ("claude", "cursor")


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
    item = {
        "subject": words,
        "at": (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "host": host,
        "session": session(payload),
        "message": ident,
    }
    path = records_file(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n")
    return item


def describe(item: dict[str, Any]) -> str:
    what = item["subject"] or "(nothing named)"
    return f"{item['at']} · {what} · {item['host']}"


def main(argv: list[str]) -> int:
    args = [a for a in argv if a != "--json"]
    if not args or args[0] != "list" or len(args) > 2:
        print(__doc__.strip().splitlines()[-2].strip(), file=sys.stderr)
        return 2
    root = project_root(args[1] if len(args) == 2 else ".")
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
