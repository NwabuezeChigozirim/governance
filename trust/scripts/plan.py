"""Check a Trust plan and render it as Markdown.

The plan's data lives in one strict JSON file. This script proves the plan is
complete and well formed, and generates the Markdown people read from it, so
the two never disagree.

    python plan.py check  <plan.json>
    python plan.py render <plan.json> [all | overview | wave <W-id> | slice <S-id>]

`check` exits 0 when the plan passes, 1 when it has problems, 2 when the file
can't be read. `render` refuses to render a plan that fails the check.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

FORMAT = 1


class PlanError(Exception):
    """The plan file can't be read at all."""


def load(path: str | Path) -> dict:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise PlanError(f"Can't read the plan file {path}: {exc.strerror or exc}.") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise PlanError(f"The plan file {path} isn't valid JSON (line {exc.lineno}: {exc.msg}).") from exc
    if not isinstance(data, dict):
        raise PlanError(f"The plan file {path} must hold one JSON object.")
    return data


# --------------------------------------------------------------------------- check


def _text(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _ids(items) -> list[str]:
    return [item.get("id") for item in items if isinstance(item, dict)]


def check(plan: dict) -> list[str]:
    """Return every problem found, in plain language. An empty list means the plan passes."""
    problems: list[str] = []
    add = problems.append

    if plan.get("format") != FORMAT:
        add(f"The plan says format {plan.get('format')!r}; this checker reads format {FORMAT}.")

    part1 = plan.get("part1")
    if not isinstance(part1, dict):
        add("The plan has no part 1.")
        part1 = {}
    requirements = part1.get("requirements")
    if not isinstance(requirements, list) or not requirements:
        add("Part 1 has no requirements, so there is no total to measure progress against.")
        requirements = []

    waves = plan.get("waves")
    if not isinstance(waves, list) or not waves:
        add("Part 2 has no waves.")
        waves = []

    # Unique, well-formed IDs.
    for kind, items in (("Requirement", requirements), ("Wave", waves)):
        seen: set[str] = set()
        for index, item in enumerate(items, 1):
            if not isinstance(item, dict) or not _text(item.get("id")):
                add(f"{kind} number {index} has no ID.")
                continue
            if item["id"] in seen:
                add(f"{kind} ID {item['id']} is used more than once.")
            seen.add(item["id"])
    for req in requirements:
        if isinstance(req, dict) and _text(req.get("id")) and not _text(req.get("text")):
            add(f"Requirement {req['id']} has no text.")

    requirement_ids = {r["id"] for r in requirements if isinstance(r, dict) and _text(r.get("id"))}
    wave_ids = [w["id"] for w in waves if isinstance(w, dict) and _text(w.get("id"))]
    wave_position = {wid: i for i, wid in enumerate(wave_ids)}

    # Slices in plan order, with the wave each belongs to.
    slices: list[tuple[str, dict]] = []
    seen_slices: set[str] = set()
    for wave in waves:
        if not isinstance(wave, dict) or not _text(wave.get("id")):
            continue
        wid = wave["id"]
        wave_slices = wave.get("slices")
        if not isinstance(wave_slices, list) or not wave_slices:
            add(f"Wave {wid} has no slices. Every wave needs at least one.")
            wave_slices = []
        for index, item in enumerate(wave_slices, 1):
            if not isinstance(item, dict) or not _text(item.get("id")):
                add(f"Slice number {index} in wave {wid} has no ID.")
                continue
            if item["id"] in seen_slices:
                add(f"Slice ID {item['id']} is used more than once.")
                continue
            seen_slices.add(item["id"])
            slices.append((wid, item))

    # Waves: one exit demo, a reason, real deferrals, dependencies only on earlier waves.
    for wave in waves:
        if not isinstance(wave, dict) or not _text(wave.get("id")):
            continue
        wid = wave["id"]
        demo = wave.get("exit_demo")
        if isinstance(demo, list):
            add(f"Wave {wid} has {len(demo)} exit demos. A wave needs exactly one.")
        elif not _text(demo):
            add(f"Wave {wid} has no exit demo. A wave needs exactly one.")
        if not _text(wave.get("why_now")):
            add(f"Wave {wid} doesn't say why it comes now.")
        if not _text(wave.get("name")):
            add(f"Wave {wid} has no name.")
        for deferral in wave.get("defers") or []:
            target = deferral.get("to") if isinstance(deferral, dict) else None
            what = deferral.get("what", "something") if isinstance(deferral, dict) else "something"
            if target not in wave_position:
                add(f"Wave {wid} defers \"{what}\" to {target}, which isn't a wave in this plan.")
            elif wave_position[target] <= wave_position[wid]:
                add(f"Wave {wid} defers \"{what}\" to {target}, which doesn't come after it.")
        for need in wave.get("needs") or []:
            if need not in wave_position:
                add(f"Wave {wid} needs {need}, which isn't a wave in this plan.")
            elif wave_position[need] >= wave_position[wid]:
                add(f"Wave {wid} needs {need}, which doesn't come before it.")

    # Slices: complete cards, known requirements, dependencies only on earlier slices.
    slice_position = {item["id"]: i for i, (_, item) in enumerate(slices)}
    for wid, item in slices:
        sid = item["id"]
        for field, label in (("name", "name"), ("outcome", "outcome"), ("tests", "tests"), ("evidence", "acceptance evidence")):
            if not _text(item.get(field)):
                add(f"Slice {sid} has no {label}.")
        serves = item.get("serves")
        if not isinstance(serves, list) or not serves:
            add(f"Slice {sid} serves no requirement.")
            serves = []
        for rid in serves:
            if rid not in requirement_ids:
                add(f"Slice {sid} serves {rid}, which isn't a requirement in part 1.")
        for dep in item.get("depends_on") or []:
            if dep == sid:
                add(f"Slice {sid} depends on itself.")
            elif dep not in slice_position:
                add(f"Slice {sid} depends on {dep}, which isn't a slice in this plan.")
            elif slice_position[dep] > slice_position[sid]:
                add(f"Slice {sid} depends on {dep}, which comes later. A slice may depend only on earlier slices.")

    cycle = _find_cycle({item["id"]: [d for d in item.get("depends_on") or [] if d in slice_position] for _, item in slices})
    if cycle:
        add("Slices depend on each other in a loop: " + " → ".join(cycle) + ".")

    # Coverage: every requirement is served by a slice.
    served = {rid for _, item in slices for rid in item.get("serves") or [] if isinstance(rid, str)}
    for req in requirements:
        if isinstance(req, dict) and req.get("id") in requirement_ids and req["id"] not in served:
            add(f"Requirement {req['id']} isn't served by any slice.")

    return problems


def _find_cycle(graph: dict[str, list[str]]) -> list[str] | None:
    WHITE, GREY, BLACK = 0, 1, 2
    colour = {node: WHITE for node in graph}
    stack: list[str] = []

    def visit(node: str) -> list[str] | None:
        colour[node] = GREY
        stack.append(node)
        for nxt in graph.get(node, []):
            if colour.get(nxt) == GREY:
                return stack[stack.index(nxt):] + [nxt]
            if colour.get(nxt) == WHITE:
                found = visit(nxt)
                if found:
                    return found
        stack.pop()
        colour[node] = BLACK
        return None

    for node in graph:
        if colour[node] == WHITE:
            found = visit(node)
            if found:
                return found
    return None


def summary(plan: dict) -> str:
    waves = plan.get("waves") or []
    slices = sum(len(w.get("slices") or []) for w in waves)
    requirements = len((plan.get("part1") or {}).get("requirements") or [])
    return f"{len(waves)} waves, {slices} slices, {requirements} requirements"


# --------------------------------------------------------------------------- render


def _cell(text) -> str:
    return str(text if text not in (None, "") else "—").replace("|", "\\|").replace("\n", " ")


def _table(header: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(_cell(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def _join(items) -> str:
    return ", ".join(items) if items else "—"


def _deferrals(wave: dict) -> str:
    defers = wave.get("defers") or []
    return " ".join(f"{d['what']} → {d['to']}." for d in defers) if defers else "—"


def render_overview(plan: dict) -> str:
    waves = plan["waves"]
    slices = sum(len(w["slices"]) for w in waves)
    requirements = len(plan["part1"]["requirements"])
    out = [
        "## Overview",
        "",
        f"{len(waves)} waves and {slices} slices covering all {requirements} requirements.",
        "",
        _table(
            ["Wave", "Capability you'll watch", "Why now (the risk it removes)", "Exit demo", "Slices"],
            [[w["id"], w["name"], w.get("risk") or w["why_now"], w["exit_demo"], len(w["slices"])] for w in waves],
        ),
        "",
        "## Dependency graph",
        "",
        "```mermaid",
        "graph LR",
    ]
    edges = [(need, w["id"]) for w in waves for need in w.get("needs") or []]
    linked = {node for edge in edges for node in edge}
    out += [f"  {a} --> {b}" for a, b in edges] + [f"  {w['id']}" for w in waves if w["id"] not in linked]
    out += ["```", "", _table(["Wave", "Needs"], [[w["id"], _join(w.get("needs"))] for w in waves])]
    return "\n".join(out) + "\n"


def render_wave(plan: dict, wid: str) -> str:
    wave = _find_wave(plan, wid)
    out = [
        f"## {wave['id']} · {wave['name']}",
        "",
        f"**Why now.** {wave['why_now']}",
        "",
        f"**Exit demo.** {wave['exit_demo']}",
        "",
        f"**Hands over.** {wave.get('hands_over') or '—'}",
        f"**Defers.** {_deferrals(wave)}",
    ]
    if wave.get("owner_setup"):
        out.append(f"**Your set-up.** {wave['owner_setup']}")
    out += [
        "",
        _table(
            ["Slice", "Outcome", "Serves", "Depends on"],
            [[f"{s['id']} {s['name']}", s["outcome"], _join(s["serves"]), _join(s.get("depends_on"))] for s in wave["slices"]],
        ),
    ]
    return "\n".join(out) + "\n"


def render_slice(plan: dict, sid: str) -> str:
    wave, item = _find_slice(plan, sid)
    out = [
        f"### {item['id']} {item['name']}",
        "",
        f"Wave {wave['id']} · {wave['name']}",
        "",
        f"**Outcome.** {item['outcome']}",
        "",
        f"**Serves.** {_join(item['serves'])}",
        "",
        f"**Depends on.** {_join(item.get('depends_on'))}",
        "",
    ]
    if item.get("unlocks"):
        out += [f"**Unlocks.** {item['unlocks']}", ""]
    out += [f"**Tests.** {item['tests']}", "", f"**Acceptance evidence.** {item['evidence']}"]
    return "\n".join(out) + "\n"


def render_all(plan: dict) -> str:
    part1 = plan["part1"]
    out = [f"# Plan: {plan.get('title', 'Untitled')}", "", f"Revision {plan.get('revision', '—')}. Generated from the plan's JSON; edit that, not this file.", ""]
    out += ["---", "", "# Part 1: What we're building", ""]
    if part1.get("problem"):
        out += ["## The problem", "", part1["problem"], ""]
    if part1.get("who"):
        out += ["## Who it's for", "", _table(["Who", "What they need"], [[w["who"], w["needs"]] for w in part1["who"]]), ""]
    out += ["## Requirements", "", f"These {len(part1['requirements'])} requirements are the total the build is measured against.", ""]
    groups: dict[str, list] = {}
    for req in part1["requirements"]:
        groups.setdefault(req.get("group") or "Requirements", []).append(req)
    for group, reqs in groups.items():
        out += [f"### {group}", "", _table(["ID", "Requirement"], [[r["id"], r["text"]] for r in reqs]), ""]
    if part1.get("decisions"):
        out += ["## Decisions", "", _table(["#", "Decision"], [[d["id"], d["text"]] for d in part1["decisions"]]), ""]
    if part1.get("owner_setup"):
        out += ["## Owner set-up items", "", _table(["Item", "Needed by", "Done when"], [[s["item"], s["needed_by"], s["done_when"]] for s in part1["owner_setup"]]), ""]
    for key, title in (("testing", "Testing decisions"), ("out_of_scope", "Out of scope")):
        if part1.get(key):
            out += [f"## {title}", ""] + [f"- {line}" for line in part1[key]] + [""]
    if plan.get("stack"):
        out += ["---", "", "# Stack", "", _table(["Choice", "Decision", "Why"], [[s["choice"], s["decision"], s["why"]] for s in plan["stack"]]), ""]
    out += ["---", "", "# Part 2: How we'll build it", "", render_overview(plan)]
    for wave in plan["waves"]:
        out += ["---", "", render_wave(plan, wave["id"])]
        out += [render_slice(plan, s["id"]) for s in wave["slices"]]
    out += ["---", "", "## Requirement → slice", "", _table(
        ["Requirement", "Slices"],
        [[r["id"], _join([s["id"] for w in plan["waves"] for s in w["slices"] if r["id"] in s["serves"]])] for r in part1["requirements"]],
    )]
    return "\n".join(out) + "\n"


def _find_wave(plan: dict, wid: str) -> dict:
    for wave in plan["waves"]:
        if wave["id"] == wid:
            return wave
    raise KeyError(f"There is no wave {wid} in this plan. Waves: {_join([w['id'] for w in plan['waves']])}.")


def _find_slice(plan: dict, sid: str) -> tuple[dict, dict]:
    for wave in plan["waves"]:
        for item in wave["slices"]:
            if item["id"] == sid:
                return wave, item
    raise KeyError(f"There is no slice {sid} in this plan.")


# --------------------------------------------------------------------------- command line

USAGE = "usage: plan.py check <plan.json>\n       plan.py render <plan.json> [all | overview | wave <W-id> | slice <S-id>]"


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    if len(argv) < 2 or argv[0] not in ("check", "render"):
        print(USAGE, file=sys.stderr)
        return 2
    try:
        plan = load(argv[1])
    except PlanError as exc:
        print(exc, file=sys.stderr)
        return 2
    problems = check(plan)
    if argv[0] == "check":
        if problems:
            print(f"The plan fails the check with {len(problems)} problem{'s' if len(problems) != 1 else ''}:")
            for problem in problems:
                print(f"  - {problem}")
            return 1
        print(f"The plan passes: every requirement is served by a slice and the structure is sound ({summary(plan)}).")
        return 0
    if problems:
        print("The plan can't be rendered until it passes the check. Run: plan.py check " + argv[1], file=sys.stderr)
        return 1
    view = argv[2:] or ["all"]
    try:
        if view == ["all"]:
            text = render_all(plan)
        elif view == ["overview"]:
            text = render_overview(plan)
        elif len(view) == 2 and view[0] == "wave":
            text = render_wave(plan, view[1])
        elif len(view) == 2 and view[0] == "slice":
            text = render_slice(plan, view[1])
        else:
            print(USAGE, file=sys.stderr)
            return 2
    except KeyError as exc:
        print(exc.args[0], file=sys.stderr)
        return 2
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
