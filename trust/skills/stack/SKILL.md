---
name: stack
description: "Step 3 of Trust: record what the project is built with. Existing code has its stack read from the repo with nothing asked; new work gets a recommendation with alternatives, judged against part 1, that the owner accepts or changes."
---

# Stack

Record the stack in the plan before part 2 is drafted, because the waves and slices depend on it. Part 1 must already pass the check and be confirmed by the owner.

The plan lives in `plan/plan.json`. The script is `scripts/stack.py` in the Trust package.

## Every message

Open every message with the step line that `python scripts/where.py plan/plan.json` prints, and end with its `You:` and `Next:` lines. Run it again whenever the step may have changed. Nothing is read from or written to GitHub before the plan is approved.

## 1. Read the repo first

Run `python scripts/stack.py read .`

- **It lists a stack:** this is existing code. Record it with `python scripts/stack.py record . plan/plan.json` and tell the owner in one short line what was found. Ask nothing: the code already decided. Only if the reading is plainly wrong or incomplete (for example a language it doesn't know) fix the entries in `plan/plan.json` by hand, keeping `"stack_origin": "read"`.
- **It says there's no code yet:** this is new work. Go on to step 2.

## 2. Recommend a stack for new work

Read part 1: the requirements, decisions, owner set-up items and testing decisions. Choose what to build with so that each of them can be met, and prefer what the owner already knows and uses.

- Cover at least the language, where it runs, where data lives, and how it's tested. Add a choice only when part 1 needs it.
- For each main choice, weigh one or two real alternatives and say why the recommendation fits part 1 better. Name the requirement it serves.
- Ask the owner **through the question tool**, recommendation first and marked "(Recommended)", with each alternative as an option and what it would mean. Plain language: say what each choice does for them, not just its name.
- If the owner changes a choice, record theirs, not yours.

## 3. Record it

In `plan/plan.json`:

| Key | What goes in it |
|---|---|
| `stack` | `[{"choice", "decision", "why", "alternatives"}]`. `why` names the part 1 need it serves. `alternatives` lists what was weighed; leave it out for choices nobody weighed |
| `stack_origin` | `"recommended"` for new work, `"read"` for existing code |
| `stack_accepted` | For a recommended stack: the date the owner accepted it, as `YYYY-MM-DD` |

## 4. Check it

Run `python scripts/plan.py check plan/plan.json` until it passes, then show the owner the stack with `python scripts/plan.py render plan/plan.json`.
