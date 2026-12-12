---
description: Carry on with Trust from wherever things stand, in this chat or a new one.
---

# /next

Work out where things stand from the files, never from this chat's memory. Run `python ../scripts/where.py plan/plan.json` from the root of the owner's repo (the script is in the Trust package, one folder up from this file). It reads only the local plan file.

Then:

1. Tell the owner where they are in one or two plain sentences, opening with the step line it printed.
2. Carry on with the skill it names (`describe`, `stack` or `waves`), from where that skill left off. Read the plan file to see what's already done; don't redo it.
3. End with the `You:` and `Next:` lines it printed, updated if your work moved the step on.

## Every message on the path

- Open with the step line from `where.py`, for example `Step 3 of 5 · Stack`.
- End with its two lines: `You:` what the owner must do now, or "Nothing", and `Next:` what happens next.
- Run `where.py` again whenever the step may have changed, and use what it prints, not your memory.
- Every question to the owner goes through the question tool, with your recommendation first.
- During steps 1 to 4, nothing is read from or written to GitHub.
