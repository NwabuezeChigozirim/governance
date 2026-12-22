#!/usr/bin/env python3
"""Trust's hook adapter for Claude Code and Cursor.

    python3 trust_hook.py <host> <event>     the host's payload on stdin, the answer on stdout

host   claude | cursor
event  prompt         the owner sent a message: record it when it is `/approve`
       tool           the agent is about to use a tool: refuse it when it would write an
                      approval record, run this hook, or send an `/approve` message itself,
                      or edit a file outside plan/ before any slice contract is frozen,
                      or change a frozen contract or a receipt by hand
       session-start  (Claude Code) mark the agent's shell, so a session the agent starts
                      from it can't approve

Only the owner's own message creates an approval. The agent can read the records but
never write one. This is a guard on the agent's tool calls, not a sandbox: it reads what a
command names and does not run anything to find out more.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
from typing import Any

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import approvals  # noqa: E402

MAX_PAYLOAD = 1024 * 1024
READ_TOOLS = {"read", "readfile", "read_file", "glob", "grep", "ls", "list_dir", "listdir", "search",
              "semanticsearch", "codebase_search", "readlints", "read_lints", "webfetch", "websearch"}
WRITE_TOOLS = {"write", "edit", "multiedit", "notebookedit", "strreplace", "str_replace", "delete", "deletefile",
               "delete_file", "edit_file", "search_replace", "apply_patch", "create_file", "writefile", "write_file"}
SHELL_WRITERS = {"mkdir", "touch", "cp", "mv", "rm", "rmdir", "tee", "ln", "install", "truncate", "dd",
                 "new-item", "set-content", "add-content", "out-file", "remove-item", "copy-item", "move-item"}
READ_ONLY = {"grep", "egrep", "fgrep", "cat", "head", "tail", "ls", "wc"}
APPROVE = re.compile(r"/(?:trust:)?approve(?![\w-])", re.I)
RECEIPTS = Path("plan") / "receipts"
GUARDED = ("approvals.jsonl", ".git/trust", "trust_hook", approvals.AGENT_SHELL.lower())

NO_CONTRACT = ("Trust: no slice contract is frozen yet, so only files under plan/ can change, whether by a file tool "
               "or a command. Write the slice's contract in plan/contracts/<slice>.json, show it to the owner, and "
               "ask them to type /approve <slice> (for example /approve S1.1). Then retry. Don't look for another "
               "way to change the files.")
FROZEN = ("Trust: this slice's contract is frozen: the owner approved it exactly as it is, so it can't change. "
          "If it needs to change, tell the owner what and why. They decide whether a new version is drafted "
          "and approved.")
RECEIPT = ("Trust: a receipt is written only by running the slice's checks, never by hand. Run them with "
           "`python3 \"{script}\" run <slice>` and commit the receipt it writes.")
NOT_YOURS = ("Trust: only the owner approves, by typing /approve as their own message. "
             "Show the owner what needs approving and ask them to type it. Do not try again another way.")


def root_of(host: str, payload: dict[str, Any]) -> Path:
    roots = payload.get("workspace_roots") if isinstance(payload.get("workspace_roots"), list) else []
    env = "CLAUDE_PROJECT_DIR" if host == "claude" else "CURSOR_PROJECT_DIR"
    for candidate in (payload.get("cwd"), os.environ.get(env), *roots, os.getcwd()):
        if isinstance(candidate, str) and candidate and Path(candidate).is_dir():
            return approvals.project_root(candidate)
    return approvals.project_root(".")


def tool_parts(payload: dict[str, Any]) -> tuple[str, str, list[str]]:
    """The tool's name, its shell command if any, and every path it names."""
    nested = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    tool = str(payload.get("tool_name") or "")
    command = next((str(item["command"]) for item in (nested, payload) if isinstance(item.get("command"), str)), "")
    paths = [str(value) for item in (nested, payload) for key, value in item.items()
             if isinstance(value, str) and value and (key.endswith("path") or key in ("target_file", "file", "path"))
             and key != "transcript_path"]
    return tool, command, paths


def inside(path: str, folder: Path, root: Path) -> bool:
    target = Path(path)
    target = target if target.is_absolute() else root / target
    try:
        target.resolve().relative_to(folder.resolve())
        return True
    except (OSError, ValueError):
        return False


def segments(command: str) -> list[str]:
    return [part.strip() for part in re.split(r"\|\|?|&&?|;|\n", command) if part.strip()]


def first_word(segment: str) -> str:
    word = segment.split()[0].strip("\"'") if segment.split() else ""
    return Path(word.replace("\\", "/")).name.lower()


def read_only(command: str) -> bool:
    """Whether every part of the command only reads: a known reading tool and no redirection."""
    return ">" not in command and "`" not in command and "$(" not in command and \
        all(first_word(part) in READ_ONLY for part in segments(command))


def shell_writes(command: str) -> list[str] | None:
    """The paths a command plainly writes, or None when it writes something this check can't place.
    An empty list means it writes nothing that can be seen."""
    targets: list[str] = []
    for target in re.findall(r"(?<![0-9&])>>?\s*([^\s;&|]+)", command):
        if target not in ("/dev/null", "nul", "NUL") and not target.startswith("&"):
            targets.append(target.strip("\"'"))
    for part in segments(command):
        words = [w.strip("\"'") for w in part.split()]
        name = first_word(part)
        in_place = name in ("sed", "perl") and any(w.startswith("-i") for w in words[1:])
        if name in SHELL_WRITERS or in_place:
            operands = [w for w in words[1:] if not w.startswith("-")]
            if in_place and name == "sed":
                operands = operands[1:]
            if not operands:
                return None
            targets.extend(operands)
        elif name in ("python", "python3", "py", "node", "ruby", "perl", "bash", "sh", "pwsh", "powershell") and \
                re.search(r"(\s-c\s|\s-e\s|-command)", " " + part.lower() + " ") and \
                re.search(r"open\(|write|unlink|remove|mkdir|rename|>", part):
            return None
    return targets


def touches_frozen(root: Path, path: str) -> bool:
    """Whether a path is a frozen contract, or the folder that holds the contracts."""
    contracts = root / approvals.CONTRACTS
    if not inside(path, contracts, root):
        return False
    frozen = approvals.frozen_contracts(root)
    target = (Path(path) if Path(path).is_absolute() else root / path).resolve()
    return target == contracts.resolve() and bool(frozen) or \
        any(target == (contracts / f"{sid}.json").resolve() for sid in frozen)


def receipt_message() -> str:
    return RECEIPT.format(script=HERE.parent / "scripts" / "receipt.py")


def refusal(root: Path, payload: dict[str, Any]) -> str | None:
    """Why this tool call must not run, or None to leave it to the host's own checks."""
    tool, command, paths = tool_parts(payload)
    folder = approvals.records_dir(root)
    if tool.lower() not in READ_TOOLS and any(inside(path, folder, root) for path in paths):
        return "Trust: the approval records are written only when the owner sends /approve. " \
               "You can read them, never change them."
    if tool.lower() in WRITE_TOOLS and (root / approvals.PLAN).is_file():
        if any(touches_frozen(root, p) for p in paths):
            return FROZEN
        if any(inside(p, root / RECEIPTS, root) for p in paths):
            return receipt_message()
        outside = [p for p in paths if inside(p, root, root) and not inside(p, root / "plan", root)
                   and not inside(p, folder, root)]
        if outside and not approvals.frozen_contracts(root):
            return NO_CONTRACT
    if command and (root / approvals.PLAN).is_file():
        writes = shell_writes(command)
        cwd = Path(str((payload.get("tool_input") or {}).get("cwd") or payload.get("cwd") or root))
        base = cwd if cwd.is_absolute() else root / cwd
        placed = None if writes is None else [w if Path(w).is_absolute() else str(base / w) for w in writes]
        if placed and any(touches_frozen(root, w) for w in placed):
            return FROZEN
        if placed and any(inside(w, root / RECEIPTS, root) for w in placed):
            return receipt_message()
        risky = placed is None or any(inside(w, root, root) and not inside(w, root / "plan", root) for w in placed)
        if risky and not approvals.frozen_contracts(root):
            return NO_CONTRACT
    if command and not read_only(command):
        text = command.replace("\\", "/").lower()
        if any(mark in text for mark in GUARDED) or folder.resolve().as_posix().lower() in text:
            return "Trust: this command touches the approval records or the hook that writes them. " + NOT_YOURS
        if APPROVE.search(command):
            return "Trust: a message you write can't approve, so don't send /approve from a command. " + NOT_YOURS
    return None


def answer(host: str, event: str, payload: dict[str, Any]) -> dict[str, Any]:
    if event == "session-start":
        target = os.environ.get("CLAUDE_ENV_FILE")
        if host == "claude" and target:
            with open(target, "a", encoding="utf-8") as handle:
                handle.write(f"export {approvals.AGENT_SHELL}=1\n")
        return {}
    root = root_of(host, payload)
    if event == "prompt":
        try:
            item = approvals.record(root, host, payload)
        except approvals.Refused as exc:
            reason = f"Trust didn't record this approval: {exc}."
            return {"decision": "block", "reason": reason} if host == "claude" else \
                   {"continue": False, "user_message": reason}
        if host == "cursor":
            return {"continue": True}
        if item is None:
            return {}
        what = item["subject"] or "nothing named"
        return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext":
                f"Trust recorded the owner's approval ({what}) at {item['at']}, from the message they typed. "
                f"Check it with `python3 \"{HERE.parent / 'scripts' / 'approvals.py'}\" list` and confirm it to them "
                "in one line. You never record or repeat an approval yourself."}}
    if event == "tool":
        reason = refusal(root, payload)
        return deny(host, reason) if reason else {}
    return {}


def deny(host: str, reason: str) -> dict[str, Any]:
    if host == "claude":
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": reason}}
    return {"permission": "deny", "user_message": reason, "agent_message": reason}


def main(argv: list[str]) -> int:
    host, event = (argv + ["", ""])[:2]
    raw = sys.stdin.buffer.read(MAX_PAYLOAD + 1)
    try:
        if len(raw) > MAX_PAYLOAD:
            raise ValueError("payload too large")
        payload = json.loads(raw.decode("utf-8")) if raw.strip() else {}
        if not isinstance(payload, dict):
            raise ValueError("payload must be an object")
        result = answer(host, event, payload) if host in approvals.HOSTS else {}
    except Exception:
        # A broken hook must not let a write to the records through, and must not block every
        # tool everywhere either. A broken prompt hook records nothing.
        risky = event == "tool" and any(mark.encode() in raw.lower() for mark in (*GUARDED, "approve"))
        result = deny(host, "Trust: the hook could not check this action. Repair the plugin and retry.") \
            if risky else ({"continue": True} if host == "cursor" and event == "prompt" else {})
    print(json.dumps(result, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
