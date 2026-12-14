---
description: Start Trust. Describe what you want to build and get a plan you can read before anything is built.
argument-hint: "[your idea, or the path to a document that describes it]"
---

# /start

The owner typed: $ARGUMENTS

1. Find out where things stand: run `python ../scripts/where.py plan/plan.json` (the script is in the Trust package, one folder up from this file). Run it from the root of the owner's repo.
2. **If a plan already exists**, don't start over. Do what `/next` does: tell the owner where they are and carry on with the skill it names.
3. **Otherwise** follow the `describe` skill from its first step. Use what the owner typed as the idea, or as the path to their document. If they typed nothing, ask them through the question tool what they want to build.

## Every message on the path

- Open with the step line from `where.py`, for example `Step 1 of 5 · Describe`.
- End with its two lines: `You:` what the owner must do now, or "Nothing", and `Next:` what happens next.
- Run `where.py` again whenever the step may have changed, and use what it prints, not your memory.
- Every question to the owner goes through the question tool, with your recommendation first.
- During steps 1 to 4, nothing is read from or written to GitHub.
