"""Work out where the owner is on the path, from the plan file alone.

`/next` runs this in any chat, new or old, so it never depends on chat memory.
During planning (steps 1 to 4) it reads only the local plan file and the owner's
approval records: nothing on GitHub is read or written.

    python where.py [plan/plan.json] [--json]

It prints the step line, the `You:` and `Next:` lines that close every message,
and the skill the agent should carry on with.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import approvals  # noqa: E402
import plan as planlib  # noqa: E402

STEPS = {
    1: "Describe",
    2: "Plan, part 1: What we're building",
    3: "Stack",
    4: "Plan, part 2: How we'll build it",
    5: "Build, wave by wave",
}
DEFAULT_PLAN = Path("plan") / "plan.json"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def where(path: Path) -> dict:
    """The position on the path: step, detail, what the owner does, what happens next, and the skill to use."""
    if not path.is_file():
        return _at(1, None, "describe",
                   "Tell Trust what you want to build, in your own words, or point it at a document that describes it.",
                   "An interview until nothing is assumed. Then part 1 of the plan is written for you to read.")
    try:
        plan = planlib.load(path)
    except planlib.PlanError as exc:
        return _at(1, "the plan file can't be read", "describe", "Nothing.",
                   f"Trust repairs the plan file first. {exc}")
    base = path.resolve().parent

    part1 = planlib.check_part1(plan, base)
    if part1:
        return _at(1, f"{_plural(len(part1), 'gap')} left in part 1", "describe",
                   "Answer the questions Trust asks.",
                   "Once nothing is assumed, part 1 is written for you to read.")
    if not planlib._text(plan.get("part1_confirmed")):
        return _at(2, f"{_plural(len(planlib.requirement_ids(plan)), 'requirement')}", "describe",
                   "Read part 1 and say whether it's right. Correct anything that isn't.",
                   "Once you confirm it, the stack is chosen.")

    if not plan.get("stack"):
        return _at(3, None, "stack",
                   "Nothing, unless this is new work. Then you accept or change the recommended stack.",
                   "The stack is recorded, then part 2 is drafted: the waves and slices.")
    stack = planlib.check_stack(plan)
    if stack:
        waiting = any("isn't accepted yet" in p for p in stack)
        return _at(3, "waiting for you" if waiting else f"{_plural(len(stack), 'problem')} to fix", "stack",
                   "Accept or change the recommended stack." if waiting else "Nothing.",
                   "The stack is recorded, then part 2 is drafted: the waves and slices.")

    if not planlib.has_part2(plan):
        return _at(4, "drafting", "waves", "Nothing yet.",
                   "Waves and slices are drafted and checked, then shown to you.")
    problems = planlib.check(plan, base)
    if problems:
        return _at(4, f"drafting, {_plural(len(problems), 'problem')} to fix", "waves", "Nothing yet.",
                   "The check is made to pass, then the plan is shown to you.")
    state, _ = approvals.plan_approval(approvals.plan_root(path), plan)
    if state == "stale":
        return _at(4, "the plan changed after you approved it", "waves",
                   "Read the plan again. If it's right, type /approve plan.",
                   "Nothing is built until you approve this version.")
    if state == "missing":
        return _at(4, f"plan ready: {planlib.summary(plan)}", "waves",
                   "Read the plan. If it's right, type /approve plan.",
                   "Approving puts the plan on GitHub, and wave 1 waits for your go.")
    first = plan["waves"][0]["id"]
    return _at(5, f"plan approved, {first} waiting for your go", "none",
               f"Type /approve go {first} when you're ready for it to start.",
               f"{first}'s slices are built and proven one at a time.")


def _at(step: int, detail: str | None, skill: str, you: str, next_: str) -> dict:
    line = f"Step {step} of 5 · {STEPS[step]}" + (f" · {detail}" if detail else "")
    return {"step": step, "line": line, "you": you, "next": next_, "skill": skill}


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    as_json = "--json" in argv
    args = [a for a in argv if a != "--json"]
    if len(args) > 1:
        print("usage: where.py [plan/plan.json] [--json]", file=sys.stderr)
        return 2
    position = where(Path(args[0]) if args else DEFAULT_PLAN)
    if as_json:
        print(json.dumps(position, ensure_ascii=False))
    else:
        print(position["line"])
        print(f"You: {position['you']}")
        print(f"Next: {position['next']}")
        print(f"Skill: {position['skill']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
