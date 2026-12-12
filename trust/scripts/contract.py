#!/usr/bin/env python3
"""A slice's contract, made from its card in the plan.

The card's tests and acceptance evidence become the contract's criteria, one per
sentence, word for word. The agent then gives each criterion the command that proves it.
The owner freezes the contract by typing `/approve <slice>`. Trust records the
contract's exact version, and the hook keeps the agent from changing a frozen contract.

A contract is checked before it can be frozen:
- it names a slice in the plan, and the card hasn't changed since the contract was drafted;
- every criterion on the card is in the contract, word for word, and nothing was dropped;
- every criterion has a command. A test criterion needs a command that runs. Evidence may
  instead say how it is shown, starting with "show:".

    python contract.py draft [plan/plan.json] <slice>   write plan/contracts/<slice>.json
    python contract.py check [plan/plan.json] <slice>   list the problems, exit 1 if any
    python contract.py show  [plan/plan.json] <slice>   the contract as the owner reads it
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plan as planlib  # noqa: E402

FORMAT = 1
DEFAULT_PLAN = Path("plan") / "plan.json"
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9`\"'(])")
SHOW = "show:"


class ContractError(Exception):
    pass


def card_of(plan: dict, slice_id: str) -> dict:
    for wave in plan.get("waves", []):
        for card in wave.get("slices", []):
            if card.get("id") == slice_id:
                return card
    raise ContractError(f"The plan has no slice {slice_id}.")


def card_version(card: dict) -> str:
    text = json.dumps(card, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE.split(" ".join(str(text or "").split())) if part.strip()]


def criteria_from_card(card: dict) -> list[dict[str, str]]:
    """The card's criteria: each sentence of its tests, then each of its acceptance evidence."""
    out = []
    for kind, key, prefix in (("test", "tests", "T"), ("evidence", "evidence", "E")):
        for n, text in enumerate(sentences(card.get(key, "")), 1):
            out.append({"id": f"{prefix}{n}", "kind": kind, "text": text})
    return out


def draft(plan: dict, slice_id: str) -> dict[str, Any]:
    card = card_of(plan, slice_id)
    return {
        "format": FORMAT,
        "slice": slice_id,
        "name": card.get("name", ""),
        "goal": card.get("outcome", ""),
        "serves": list(card.get("serves", [])),
        "card": card_version(card),
        "criteria": [dict(item, command="") for item in criteria_from_card(card)],
    }


def check(plan: dict, contract: Any) -> list[str]:
    """Every reason this contract can't be frozen yet, in plain words."""
    if not isinstance(contract, dict):
        return ["The contract isn't a JSON object."]
    problems: list[str] = []
    if contract.get("format") != FORMAT:
        problems.append(f"The contract says format {contract.get('format')!r}; Trust reads format {FORMAT}.")
    sid = str(contract.get("slice") or "")
    try:
        card = card_of(plan, sid)
    except ContractError as exc:
        return problems + [str(exc)]
    if contract.get("card") != card_version(card):
        problems.append(f"Slice {sid}'s card changed after this contract was drafted. Draft it again.")
    if contract.get("goal") != card.get("outcome"):
        problems.append(f"The contract's goal isn't {sid}'s outcome from the card.")
    items = contract.get("criteria")
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        return problems + ["The contract's criteria must be a list."]
    have = [(i.get("kind"), i.get("text")) for i in items]
    for want in criteria_from_card(card):
        if (want["kind"], want["text"]) not in have:
            problems.append(f"Card criterion {want['id']} is missing from the contract: \"{want['text']}\"")
    for item in items:
        label = item.get("id") or item.get("text") or "?"
        command = str(item.get("command") or "").strip()
        if not command:
            problems.append(f"Criterion {label} has no command that proves it.")
        elif item.get("kind") == "test" and command.lower().startswith(SHOW):
            problems.append(f"Criterion {label} is a test, so it needs a command that runs, not \"show:\".")
    ids = [i.get("id") for i in items]
    if len(set(ids)) != len(ids):
        problems.append("Two criteria share an id.")
    return problems


def render(contract: dict) -> str:
    lines = [f"# Contract for {contract.get('slice')} {contract.get('name', '')}".rstrip(), "",
             f"**Goal.** {contract.get('goal', '')}", "",
             f"**Serves.** {', '.join(contract.get('serves', [])) or '—'}", "",
             "| # | What must be true | How it's proven |", "|---|---|---|"]
    for item in contract.get("criteria", []):
        cell = lambda value: str(value or "—").replace("|", "\\|").replace("\n", " ")  # noqa: E731
        command = str(item.get("command") or "")
        how = command[len(SHOW):].strip() if command.lower().startswith(SHOW) else f"`{command}`" if command else "—"
        lines.append(f"| {cell(item.get('id'))} | {cell(item.get('text'))} | {cell(how)} |")
    return "\n".join(lines) + "\n"


def path_for(plan_path: Path, slice_id: str) -> Path:
    return plan_path.resolve().parent / "contracts" / f"{slice_id}.json"


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    if len(argv) not in (2, 3) or argv[0] not in ("draft", "check", "show"):
        print("usage: contract.py draft|check|show [plan/plan.json] <slice>", file=sys.stderr)
        return 2
    verb, plan_path, sid = argv[0], Path(argv[1] if len(argv) == 3 else DEFAULT_PLAN), argv[-1]
    try:
        plan = planlib.load(plan_path)
        target = path_for(plan_path, sid)
        if verb == "draft":
            if target.exists():
                print(f"{target.as_posix()} already exists. Trust doesn't overwrite a contract.", file=sys.stderr)
                return 1
            contract = draft(plan, sid)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(contract, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"Drafted {target.as_posix()} with {len(contract['criteria'])} criteria from {sid}'s card. "
                  "Give each one the command that proves it.")
            return 0
        contract = json.loads(target.read_text(encoding="utf-8"))
    except (planlib.PlanError, ContractError) as exc:
        print(exc, file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"The contract for {sid} can't be read: {exc}", file=sys.stderr)
        return 1
    if verb == "show":
        print(render(contract), end="")
        return 0
    problems = check(plan, contract)
    for problem in problems:
        print(problem)
    if not problems:
        print(f"The contract for {sid} is complete. The owner freezes it by typing /approve {sid}.")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
