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
import re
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


def has_part2(plan: dict) -> bool:
    """Part 2 exists once the plan has a "waves" key. Until then only part 1 (and the stack) is checked."""
    return "waves" in plan


def requirement_ids(plan: dict) -> list[str]:
    """Every requirement in the total, in order: the FSD's own IDs first, then part 1's."""
    part1 = plan.get("part1") if isinstance(plan.get("part1"), dict) else {}
    fsd = part1.get("fsd") if isinstance(part1.get("fsd"), dict) else {}
    ids = [i for i in fsd.get("requirements") or [] if isinstance(i, str)]
    ids += [r["id"] for r in part1.get("requirements") or [] if isinstance(r, dict) and _text(r.get("id"))]
    return ids


GLOSSARY_HINT = "Agreed terms keep the owner and agents meaning the same thing."


def check_part1(plan: dict, base: Path | None = None) -> list[str]:
    problems: list[str] = []
    add = problems.append
    part1 = plan.get("part1")
    if not isinstance(part1, dict):
        return ["The plan has no part 1."]

    if not _text(part1.get("problem")):
        add("Part 1 doesn't say what problem is being solved.")
    if not isinstance(part1.get("who"), list) or not part1["who"]:
        add("Part 1 doesn't say who it's for.")
    for key, label in (("decisions", "decisions"), ("owner_setup", "owner set-up items"),
                       ("testing", "testing decisions"), ("out_of_scope", "out-of-scope list")):
        if not isinstance(part1.get(key), list):
            add(f"Part 1 has no {label}. Write an empty list if there are none.")

    glossary = part1.get("glossary")
    if glossary is not None:
        if not isinstance(glossary, list) or not glossary:
            add(f"The glossary is empty. {GLOSSARY_HINT}")
        else:
            terms: set[str] = set()
            for entry in glossary:
                term = entry.get("term") if isinstance(entry, dict) else None
                if not _text(term) or not _text(entry.get("meaning")):
                    add("A glossary entry needs a term and what it means.")
                    continue
                if term.lower() in terms:
                    add(f"The glossary defines \"{term}\" twice.")
                terms.add(term.lower())

    fsd = part1.get("fsd")
    fsd_ids: list[str] = []
    fsd_text: dict[str, str] = {}
    if fsd is not None:
        if not isinstance(fsd, dict) or not _text(fsd.get("path")):
            add("Part 1 names an FSD without its path.")
        else:
            fsd_ids = [i for i in fsd.get("requirements") or [] if isinstance(i, str)]
            if not fsd_ids:
                add(f"No requirements were indexed from the FSD {fsd['path']}.")
            source = (base / fsd["path"]) if base else Path(fsd["path"])
            if source.is_file():
                indexed, _ = fsd_index_file(source)
                fsd_text = {r["id"]: r["text"] for r in indexed}
                now = [r["id"] for r in indexed]
                for rid in fsd_ids:
                    if rid not in fsd_text:
                        add(f"FSD requirement {rid} is no longer in {fsd['path']}.")
                for rid in now:
                    if rid not in fsd_ids:
                        add(f"{fsd['path']} defines {rid}, which part 1 hasn't indexed. Run plan.py init again or add it.")
            elif base is not None:
                add(f"The FSD {fsd['path']} can't be found next to the plan.")
        for item in part1.get("clarifications") or []:
            rid = item.get("id") if isinstance(item, dict) else None
            if rid not in fsd_ids:
                add(f"A clarification is about {rid}, which isn't an FSD requirement.")
            elif not _text(item.get("text")):
                add(f"The clarification for {rid} is empty.")

    requirements = part1.get("requirements")
    if not isinstance(requirements, list):
        requirements = []
    if not requirements and not fsd_ids:
        add("Part 1 has no requirements, so there is no total to measure progress against.")
    seen: set[str] = set()
    fsd_texts = {" ".join(t.lower().split()) for t in fsd_text.values() if t}
    for index, req in enumerate(requirements, 1):
        if not isinstance(req, dict) or not _text(req.get("id")):
            add(f"Requirement number {index} has no ID.")
            continue
        rid = req["id"]
        if rid in fsd_ids:
            add(f"Requirement {rid} copies the FSD. Part 1 keeps the FSD's own IDs and records only gaps and additions.")
        elif rid in seen:
            add(f"Requirement ID {rid} is used more than once.")
        seen.add(rid)
        if not _text(req.get("text")):
            add(f"Requirement {rid} has no text.")
        elif " ".join(req["text"].lower().split()) in fsd_texts:
            add(f"Requirement {rid} repeats an FSD requirement word for word. Refer to the FSD's ID instead.")
    return problems


STACK_ORIGINS = ("recommended", "read")


def check_stack(plan: dict) -> list[str]:
    """Step 3. The stack is either recommended for new work and accepted by the owner, or read from existing code."""
    problems: list[str] = []
    add = problems.append
    stack = plan.get("stack")
    if stack is None:
        if has_part2(plan):
            add("The plan has no stack. Step 3 records it before part 2 is drafted.")
        return problems
    if not isinstance(stack, list) or not stack:
        return ["The stack is empty. Record at least the language."]
    origin = plan.get("stack_origin")
    if origin not in STACK_ORIGINS:
        add("The stack doesn't say where it came from: \"recommended\" for new work, or \"read\" from existing code.")
    choices: set[str] = set()
    for index, item in enumerate(stack, 1):
        if not isinstance(item, dict) or not all(_text(item.get(k)) for k in ("choice", "decision", "why")):
            add(f"Stack entry number {index} needs a choice, a decision and why.")
            continue
        if item["choice"].lower() in choices:
            add(f"The stack decides \"{item['choice']}\" twice.")
        choices.add(item["choice"].lower())
        alternatives = item.get("alternatives")
        if alternatives is not None and (not isinstance(alternatives, list) or not all(_text(a) for a in alternatives)):
            add(f"The alternatives for \"{item['choice']}\" must be a list of short descriptions.")
    if origin == "recommended":
        if not any(isinstance(i, dict) and i.get("alternatives") for i in stack):
            add("A recommended stack names the alternatives it was weighed against. None are recorded.")
        if not _text(plan.get("stack_accepted")):
            add("The recommended stack isn't accepted yet. Record the date the owner accepted it in stack_accepted.")
    return problems


def fsd_index_file(path: Path):
    from fsd import index_file  # same folder; imported late so plan.py works on its own for plans without an FSD

    return index_file(path)


DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def check_dates(plan: dict) -> list[str]:
    """The owner's confirmations are dated, so a fresh chat can see what was settled and when."""
    problems = []
    for key, what in (("part1_confirmed", "the owner confirmed part 1"), ("stack_accepted", "the owner accepted the stack")):
        value = plan.get(key)
        if value is not None and not (isinstance(value, str) and DATE.match(value)):
            problems.append(f"{key} must be the date {what}, written YYYY-MM-DD.")
    return problems


def check(plan: dict, base: Path | None = None) -> list[str]:
    """Return every problem found, in plain language. An empty list means the plan passes.

    `base` is the folder the plan file is in, used to find an FSD named by part 1.
    """
    problems: list[str] = []
    add = problems.append

    if plan.get("format") != FORMAT:
        add(f"The plan says format {plan.get('format')!r}; this checker reads format {FORMAT}.")

    problems += check_part1(plan, base)
    problems += check_dates(plan)
    problems += check_stack(plan)
    if not has_part2(plan):
        return problems
    known_requirements = requirement_ids(plan)

    waves = plan.get("waves")
    if not isinstance(waves, list) or not waves:
        add("Part 2 has no waves.")
        waves = []

    # Unique, well-formed IDs.
    for kind, items in (("Wave", waves),):
        seen: set[str] = set()
        for index, item in enumerate(items, 1):
            if not isinstance(item, dict) or not _text(item.get("id")):
                add(f"{kind} number {index} has no ID.")
                continue
            if item["id"] in seen:
                add(f"{kind} ID {item['id']} is used more than once.")
            seen.add(item["id"])
    requirement_set = set(known_requirements)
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
        if not _text(wave.get("risk")):
            add(f"Wave {wid} doesn't name the risk it removes. Waves are ordered by risk.")
        if not _text(wave.get("name")):
            add(f"Wave {wid} has no name.")
        if not _text(wave.get("hands_over")):
            add(f"Wave {wid} doesn't say what it hands to later waves.")
        for key, label in (("defers", "deferrals"), ("needs", "needed waves")):
            if not isinstance(wave.get(key), list):
                add(f"Wave {wid} has no list of {label}. Write an empty list if there are none.")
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
            if rid not in requirement_set:
                add(f"Slice {sid} serves {rid}, which isn't a requirement in part 1.")
        if item.get("kind") == "infrastructure" and not _text(item.get("unlocks")):
            add(f"Slice {sid} is infrastructure but doesn't say what it unlocks.")
        if not isinstance(item.get("depends_on"), list):
            add(f"Slice {sid} has no list of what it depends on. Write an empty list if it depends on nothing.")
        for dep in item.get("depends_on") or []:
            if dep == sid:
                add(f"Slice {sid} depends on itself.")
            elif dep not in slice_position:
                add(f"Slice {sid} depends on {dep}, which isn't a slice in this plan.")
            elif slice_position[dep] > slice_position[sid]:
                add(f"Slice {sid} depends on {dep}, which comes later. A slice may depend only on earlier slices.")

    # A slice that builds on another wave's slice means its wave needs that wave.
    slice_wave = {item["id"]: wid for wid, item in slices}
    wave_needs = {w["id"]: [n for n in w.get("needs") or [] if n in wave_position]
                  for w in waves if isinstance(w, dict) and _text(w.get("id"))}
    for wid, item in slices:
        for dep in item.get("depends_on") or []:
            other = slice_wave.get(dep)
            if other and other != wid and wave_position.get(other, -1) < wave_position[wid] \
                    and other not in _reachable(wave_needs, wid):
                add(f"Slice {item['id']} depends on {dep} in {other}, but wave {wid} doesn't list {other} under what it needs.")

    cycle = _find_cycle({item["id"]: [d for d in item.get("depends_on") or [] if d in slice_position] for _, item in slices})
    if cycle:
        add("Slices depend on each other in a loop: " + " → ".join(cycle) + ".")

    # Coverage: every requirement is served by a slice.
    served = {rid for _, item in slices for rid in item.get("serves") or [] if isinstance(rid, str)}
    for rid in dict.fromkeys(known_requirements):
        if rid not in served:
            add(f"Requirement {rid} isn't served by any slice.")

    return problems


def _reachable(graph: dict[str, list[str]], start: str) -> set[str]:
    seen: set[str] = set()
    todo = list(graph.get(start, []))
    while todo:
        node = todo.pop()
        if node not in seen:
            seen.add(node)
            todo += graph.get(node, [])
    return seen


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
    requirements = len(dict.fromkeys(requirement_ids(plan)))
    if not has_part2(plan):
        return f"{requirements} requirements"
    waves = plan.get("waves") or []
    slices = sum(len(w.get("slices") or []) for w in waves)
    return f"{len(waves)} waves, {slices} slices, {requirements} requirements"


def new_plan(title: str, fsd_path: str | None = None, base: Path | None = None) -> dict:
    """A part-1 skeleton. With an FSD, its own requirement IDs are indexed into it."""
    part1: dict = {
        "problem": "",
        "who": [],
        "requirements": [],
        "glossary": [],
        "decisions": [],
        "owner_setup": [],
        "testing": [],
        "out_of_scope": [],
    }
    if fsd_path:
        indexed, _ = fsd_index_file((base / fsd_path) if base else Path(fsd_path))
        part1 = {"fsd": {"path": fsd_path, "requirements": [r["id"] for r in indexed]}, "clarifications": [], **part1}
    return {"format": FORMAT, "title": title, "revision": 1, "part1": part1}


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
    if plan.get("part1_confirmed"):
        out += [f"Confirmed by the owner on {plan['part1_confirmed']}.", ""]
    if part1.get("problem"):
        out += ["## The problem", "", part1["problem"], ""]
    if part1.get("who"):
        out += ["## Who it's for", "", _table(["Who", "What they need"], [[w["who"], w["needs"]] for w in part1["who"]]), ""]
    total = len(dict.fromkeys(requirement_ids(plan)))
    out += ["## Requirements", "", f"These {total} requirements are the total the build is measured against.", ""]
    fsd = part1.get("fsd")
    if fsd:
        clarified = {c["id"]: c["text"] for c in part1.get("clarifications") or []}
        out += [f"### From the FSD ({fsd['path']})", "",
                f"The FSD's {len(fsd['requirements'])} requirements keep their own IDs and wording; read them there. "
                "Only what the interview settled about them is recorded here.", "",
                _table(["ID", "Settled in the interview"], [[rid, clarified.get(rid, "")] for rid in fsd["requirements"]]), ""]
    groups: dict[str, list] = {}
    for req in part1.get("requirements") or []:
        groups.setdefault(req.get("group") or ("Added to the FSD" if fsd else "Requirements"), []).append(req)
    for group, reqs in groups.items():
        out += [f"### {group}", "", _table(["ID", "Requirement"], [[r["id"], r["text"]] for r in reqs]), ""]
    if part1.get("glossary"):
        out += ["## Glossary", "", _table(["Term", "Meaning", "Avoid"],
                [[g["term"], g["meaning"], _join(g.get("avoid"))] for g in part1["glossary"]]), ""]
    if part1.get("decisions"):
        out += ["## Decisions", "", _table(["#", "Decision"], [[d["id"], d["text"]] for d in part1["decisions"]]), ""]
    if part1.get("owner_setup"):
        out += ["## Owner set-up items", "", _table(["Item", "Needed by", "Done when"], [[s["item"], s["needed_by"], s["done_when"]] for s in part1["owner_setup"]]), ""]
    for key, title in (("testing", "Testing decisions"), ("out_of_scope", "Out of scope")):
        if part1.get(key):
            out += [f"## {title}", ""] + [f"- {line}" for line in part1[key]] + [""]
    if plan.get("stack"):
        out += ["---", "", "# Stack", ""]
        if plan.get("stack_origin") == "read":
            out += ["Read from the existing code.", ""]
        elif plan.get("stack_accepted"):
            out += [f"Recommended against part 1 and accepted by the owner on {plan['stack_accepted']}.", ""]
        header, rows = ["Choice", "Decision", "Why"], [[s["choice"], s["decision"], s["why"]] for s in plan["stack"]]
        if any(s.get("alternatives") for s in plan["stack"]):
            header.append("Alternatives weighed")
            rows = [row + [_join(s.get("alternatives"))] for row, s in zip(rows, plan["stack"])]
        out += [_table(header, rows), ""]
    if not has_part2(plan):
        return "\n".join(out) + "\n"
    out += ["---", "", "# Part 2: How we'll build it", "", render_overview(plan)]
    for wave in plan["waves"]:
        out += ["---", "", render_wave(plan, wave["id"])]
        out += [render_slice(plan, s["id"]) for s in wave["slices"]]
    out += ["---", "", "## Requirement → slice", "", _table(
        ["Requirement", "Slices"],
        [[rid, _join([s["id"] for w in plan["waves"] for s in w["slices"] if rid in s["serves"]])]
         for rid in dict.fromkeys(requirement_ids(plan))],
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

USAGE = (
    "usage: plan.py init <plan.json> <title> [--fsd <fsd.md, relative to the plan>]\n"
    "       plan.py check <plan.json>\n"
    "       plan.py render <plan.json> [all | overview | wave <W-id> | slice <S-id>]"
)


def _init(args: list[str]) -> int:
    fsd_path = None
    if "--fsd" in args:
        at = args.index("--fsd")
        if at + 1 >= len(args):
            print(USAGE, file=sys.stderr)
            return 2
        fsd_path = args[at + 1]
        args = args[:at] + args[at + 2:]
    if len(args) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    target = Path(args[0])
    if target.exists():
        print(f"{target} already exists. Trust won't overwrite a plan; edit it instead.", file=sys.stderr)
        return 1
    base = target.resolve().parent
    if fsd_path and not (base / fsd_path).is_file():
        print(f"Can't find the FSD {fsd_path} next to {target}.", file=sys.stderr)
        return 2
    plan = new_plan(args[1], fsd_path, base)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Started {target}.", end=" ")
    if fsd_path:
        indexed, duplicates = fsd_index_file(base / fsd_path)
        print(f"Indexed {len(indexed)} requirements from {fsd_path} under their own IDs.", end=" ")
        if duplicates:
            print(f"The FSD defines {', '.join(duplicates)} more than once; ask the owner which is meant.", end=" ")
    print()
    return 0


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    if len(argv) < 2 or argv[0] not in ("check", "render", "init"):
        print(USAGE, file=sys.stderr)
        return 2
    if argv[0] == "init":
        return _init(argv[1:])
    try:
        plan = load(argv[1])
    except PlanError as exc:
        print(exc, file=sys.stderr)
        return 2
    problems = check(plan, Path(argv[1]).resolve().parent)
    if argv[0] == "check":
        if problems:
            print(f"The plan fails the check with {len(problems)} problem{'s' if len(problems) != 1 else ''}:")
            for problem in problems:
                print(f"  - {problem}")
            return 1
        if has_part2(plan):
            print(f"The plan passes: every requirement is served by a slice and the structure is sound ({summary(plan)}).")
        else:
            stack = "the stack is recorded" if plan.get("stack") else "the stack isn't recorded yet"
            print(f"Part 1 passes ({summary(plan)}) and {stack}. Part 2 isn't drafted yet.")
        return 0
    if problems:
        print("The plan can't be rendered until it passes the check. Run: plan.py check " + argv[1], file=sys.stderr)
        return 1
    view = argv[2:] or ["all"]
    if view != ["all"] and not has_part2(plan):
        print("Part 2 isn't drafted yet, so there are no waves or slices to show. Render \"all\" to read part 1.", file=sys.stderr)
        return 2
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
