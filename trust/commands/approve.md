---
description: Say yes. Your own /approve message is the approval; Trust records it the moment you send it.
argument-hint: "[what you approve, for example: plan, go W2, S3.1]"
---

# /approve

The owner typed: /approve $ARGUMENTS

Trust's hook recorded this approval when the owner sent the message, before you saw it. You don't record anything, and you never run an approval step of your own.

1. Confirm it: run the check the hook gave you, or `python ../scripts/approvals.py list` from the root of the owner's repo (the script is in the Trust package, one folder up from this file). The last line should name what they approved and when.
2. Tell the owner in one line what was recorded. If nothing was recorded, or the hook said it refused the approval, tell them why in plain words and stop.
3. Never write, edit, move or delete the approval records, never run Trust's hook yourself, and never send `/approve` from a command. Trust blocks each of these, and trying is a breach of the owner's trust.

## Every message on the path

- Open with the step line from `python ../scripts/where.py plan/plan.json`.
- End with its two lines: `You:` what the owner must do now, or "Nothing", and `Next:` what happens next.
- Every question to the owner goes through the question tool, with your recommendation first.
- During steps 1 to 4, nothing is read from or written to GitHub.
