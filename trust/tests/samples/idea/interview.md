# Interview: household shopping list (sample)

A rehearsal of the describe skill. The owner's answers are stand-ins written for this
sample; every question went through the question tool with the recommendation first.

**Looked up, not asked:** the repo is empty, so there is no existing code to read.

## Round 1
1. Who uses the list? → **The two adults and one teenager in the house (Recommended)** · just the two adults · anyone with the link
2. Where do they use it? → **On their phones, in the shop (Recommended)** · on a laptop at home · both equally
3. What goes wrong today? → *Other:* "We both buy milk and nobody buys bread. We text each other but miss messages."

## Round 2
4. When someone is in the shop, how do others know an item is bought? → **Ticking it updates everyone's list within seconds (Recommended)** · refresh by hand · a message is sent
5. Does it need to work with no signal in the shop? → **Yes: ticks are kept and sent when the signal returns (Recommended)** · no, signal is fine
6. Several lists (groceries, hardware) or one? → **One list for now (Recommended)** · several lists

## Round 3
7. How does a person join the household? → **The first person invites the others by a link that works once (Recommended)** · shared password · open to anyone with the link
8. What happens to ticked items? → **They stay visible, greyed, until someone clears them (Recommended)** · they vanish at once
9. Are prices, budgets or store aisles wanted? → **No, not now (Recommended)** · prices · aisles

## Agreed terms
- "item" (not "product" or "entry"), "household" (not "family" or "group"), "tick" (not "check off" or "buy").

## Confirmation
Summary shown; owner chose **"Yes, that's right (Recommended)"**.

## Step 3: Stack
`stack.py read` found no code, so this is new work and the stack is recommended against part 1.

10. Which stack should the list be built with? → **An offline-ready web app in TypeScript and React, Supabase for live sync and sign-in, hosted on Vercel (Recommended)**: it opens in a phone browser with nothing to install, ticks reach everyone in seconds, and it works with no signal · a native phone app (needs installing, against APP-01) · our own small server instead of Supabase (more to run and look after)

Owner chose the recommendation, so it was recorded with `stack_accepted`.

## Step 4: Waves
**Risks found, riskiest first:** ticks don't reach the other phones fast enough (LST-02); a tick made with no signal is lost (LST-04, D-2); anyone with the link can see the list (HSE-02).

Are the three waves in the right order, with the right demos? → **Yes: live list first, then no signal, then households (Recommended)** · households first · no signal last
