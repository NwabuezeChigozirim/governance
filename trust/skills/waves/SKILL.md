---
name: waves
description: "Step 4 of Trust: draft part 2 of the plan. Group the requirements into waves, each a capability the owner can watch, ordered by risk, and cut each wave into vertical slices of one session and one pull request, with tests and acceptance evidence written before any code."
---

# Waves

Turn part 1 and the stack into part 2: how the work will be built. Part 1 must pass the check and the stack must be recorded first.

The plan lives in `plan/plan.json`. The script is `scripts/plan.py` in the Trust package. Nothing goes to GitHub in this step.

## Every message

Open every message with the step line that `python scripts/where.py plan/plan.json` prints, and end with its `You:` and `Next:` lines. Run it again whenever the step may have changed. Nothing is read from or written to GitHub before the plan is approved.

## 1. Find the risks

List what could sink this project that hasn't been proven yet. Read part 1, the stack, the owner set-up items and the testing decisions. Typical risks: the core idea doesn't work, a hard requirement (offline, speed, a rule that must never break) can't be met, an outside service won't behave, the owner can't judge what they're shown.

## 2. Draft the waves

A wave delivers **one capability the owner can watch**. Order the waves by risk, within what each depends on: the riskiest unproven thing goes first.

For each wave write:

| Key | What goes in it |
|---|---|
| `id`, `name` | `W1`, `W2`… and the capability in the owner's words |
| `risk` | The risk this wave removes, in one sentence |
| `why_now` | Why it comes at this point and not later |
| `exit_demo` | **Exactly one** scene a non-developer can watch and judge: what they do, what they see. Not a test report |
| `hands_over` | What later waves build on |
| `defers` | `[{"what", "to": "<later wave>"}]`: what this wave deliberately leaves, and which wave picks it up. Empty list if nothing |
| `needs` | Earlier waves this one builds on. Empty list for the first |
| `owner_setup` | Optional: what the owner must set up before this wave can finish |

## 3. Cut each wave into slices

A slice **works end to end** (a thin cut through every layer, not one layer at a time) and **fits one session and one pull request**. If it can't be built and proven in one sitting, split it.

For each slice write:

| Key | What goes in it |
|---|---|
| `id`, `name` | `S<wave>.<n>`, for example `S2.3`, and a short name |
| `outcome` | What becomes usable when it's done |
| `serves` | The requirement IDs it serves. Every requirement must be served by some slice |
| `depends_on` | Earlier slices only. Empty list if none. A slice from another wave means this wave must list that wave under `needs` |
| `tests` | The tests that will prove it, written now, before any code |
| `evidence` | The acceptance evidence the owner will see: output, a screenshot, a recording |
| `kind` and `unlocks` | Only for a slice that delivers nothing usable by itself (set-up, plumbing): `"kind": "infrastructure"` and what it unlocks |

Keep slices in build order inside each wave.

## 4. Check it

Run `python scripts/plan.py check plan/plan.json`. It proves every requirement is served, every wave has one demo, a reason, a risk and a hand-over, and every dependency points backwards. Fix every problem it names and run it again until it passes.

## 5. Show the owner

Render the plan with `python scripts/plan.py render plan/plan.json overview` and walk the owner through it: the waves, why each comes when it does, and each exit demo. Ask through the question tool, recommendation first, whether the order and the demos are right. Change what they ask for, check again, and show it again.

Approving the plan is the owner's own step: when they're happy, they type `/approve plan` as their own message, and Trust records that exact version of the plan. Don't ask for the approval through the question tool and never record it yourself. If the plan changes afterwards, `where.py` says the approval is stale, and the owner reads it again and types `/approve plan` again.
