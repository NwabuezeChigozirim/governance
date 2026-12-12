---
name: describe
description: "Step 1 of Trust: interview the owner, from a bare idea or from an FSD someone else wrote, until nothing is assumed, and write part 1 of the plan with numbered requirements and a glossary."
---

# Describe

Turn what the owner wants into part 1 of the plan: the problem, who it's for, numbered requirements, a glossary, decisions, what the owner must set up, testing decisions and what's out of scope. Part 1 fixes the total that progress is measured against, so nothing in it may be guessed.

The plan lives in `plan/plan.json`. The script is `scripts/plan.py` in the Trust package.

## Every message

Open every message with the step line that `python scripts/where.py plan/plan.json` prints, and end with its `You:` and `Next:` lines. Run it again whenever the step may have changed. Nothing is read from or written to GitHub before the plan is approved.

## 1. Start the plan

- **From an idea:** `python scripts/plan.py init plan/plan.json "<short title>"`
- **From an FSD:** put the document in the repo as Markdown (for example `plan/fsd.md`), then
  `python scripts/plan.py init plan/plan.json "<short title>" --fsd fsd.md` (the path is relative to `plan/`).
  This indexes the FSD's own requirement IDs. Read the whole FSD before asking anything.

If `plan/plan.json` already exists, carry on from it. Never start over.

## 2. Look things up before asking

Find facts yourself: in the code, the FSD, other documents, and the tools available. Ask the owner only what only the owner can answer: intent, priorities, trade-offs, taste, and who it's for. Never ask the owner something a file could tell you.

## 3. Interview in rounds

Keep a list of open questions. A question is ready when nothing it depends on is still open. Each round, ask every ready question, then wait for the answers before the next round, because answers open new questions and close others.

- **Every question goes through the question tool**, never as plain chat text. That covers answers, decisions and choices alike.
- Each question gives real options. **Put your recommendation first, marked "(Recommended)", with its reason.** Make each question understandable on its own: say what you found and what each option means.
- **Plain language.** Use the owner's words. Name no internal parts (scripts, files, IDs, hooks) unless the owner asks.
- From an FSD, ask **only about gaps**: what is missing, ambiguous or contradictory. Don't re-ask what the FSD already settles.
- If an answer is unclear, ask again. Never guess.

The interview is done when no question is open and nothing in part 1 is assumed.

## 4. Write part 1

Fill `part1` in `plan/plan.json`:

| Key | What goes in it |
|---|---|
| `problem` | The problem in a few plain sentences |
| `who` | `[{"who", "needs"}]`, one row per kind of person |
| `requirements` | `[{"id", "group", "text"}]`. IDs are permanent: `<AREA>-<NN>`, for example `LST-01`. One testable thing each |
| `glossary` | `[{"term", "meaning", "avoid"}]`. Terms specific to this project. Pick one word per idea and list the others under `avoid` |
| `decisions` | `[{"id": "D-1", "text"}]`: what was decided and why |
| `owner_setup` | `[{"item", "needed_by", "done_when"}]`: what only the owner can set up (accounts, keys, devices) |
| `testing` | How the work will be proven, as short lines |
| `out_of_scope` | What was decided not to build |

**With an FSD:** the FSD's requirements keep their own IDs and wording, so don't copy them into `requirements`. Write what the interview settled about an FSD requirement under `clarifications` as `{"id": "<FSD ID>", "text"}`, and put only genuinely new requirements in `requirements` with new IDs.

Write an empty list where a section has nothing. Don't leave it out.

## 5. Check it

Run `python scripts/plan.py check plan/plan.json`. Fix every problem it names, then run it again until it says part 1 passes. Read the rendered part 1 (`python scripts/plan.py render plan/plan.json`) as the owner will, and make sure it reads clearly.

## 6. Confirm it

Show the owner the rendered part 1 and ask, through the question tool, whether it's right. Correct what they point out, check again and ask again. When they say it's right, record the date in `plan/plan.json` as `"part1_confirmed": "YYYY-MM-DD"`. That moves the path on to step 3, the stack.
