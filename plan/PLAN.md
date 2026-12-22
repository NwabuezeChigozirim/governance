# Plan: Household shopping list

Revision 1. Generated from the plan's JSON; edit that, not this file.

---

# Part 1: What we're building

Confirmed by the owner on 2026-12-12.

## The problem

The household shops without a shared view of what is needed. Two people buy the same thing and nobody buys another, and text messages about it get missed.

## Who it's for

| Who | What they need |
|---|---|
| Household members (two adults and a teenager) | See what's needed and tick what they've bought, on their phone in the shop |

## Requirements

These 7 requirements are the total the build is measured against.

### The list

| ID | Requirement |
|---|---|
| LST-01 | A household member can add an item to the household's one shared list |
| LST-02 | Ticking an item shows it as bought on every member's list within 5 seconds when online |
| LST-03 | Ticked items stay visible, greyed, until a member clears them |
| LST-04 | Items added or ticked with no signal are kept and sent when the signal returns |

### The household

| ID | Requirement |
|---|---|
| HSE-01 | The first member creates the household and invites others with a link that works once |
| HSE-02 | Only members of a household can see or change its list |

### The app

| ID | Requirement |
|---|---|
| APP-01 | The list works in a phone's web browser without installing anything |

## Glossary

| Term | Meaning | Avoid |
|---|---|---|
| Item | One thing to buy, written as the member typed it | product, entry |
| Household | The people who share one list | family, group |
| Tick | Marking an item as bought | check off, buy |

## Decisions

| # | Decision |
|---|---|
| D-1 | One list per household for now; several lists can come later |
| D-2 | Works offline in the shop, because signal there is poor |

## Owner set-up items

| Item | Needed by | Done when |
|---|---|---|
| A place to host the app | The first demo on a phone | The app opens on each member's phone |

## Testing decisions

- Two browsers tick the same list and each sees the other's change
- A tick made offline arrives when the connection returns

## Out of scope

- Prices and budgets
- Store aisles
- Several lists

---

# Stack

Recommended against part 1 and accepted by the owner on 2026-12-12.

| Choice | Decision | Why | Alternatives weighed |
|---|---|---|---|
| App | A web page that installs to the phone's home screen and works offline (a progressive web app), in TypeScript with React | Opens in any phone browser with nothing to install (APP-01) and keeps ticks made with no signal (LST-04, D-2) | A native phone app, A plain web page with no offline support |
| Sync and sign-in | Supabase: a hosted database that pushes changes to every open list, with sign-in and per-household access rules | Ticks reach every member within seconds (LST-02) and only members see their list (HSE-02), with no server to run | Firebase, Our own small server |
| Hosting | Vercel's free tier | The owner's set-up item: one place to host it, with a link each member opens | — |
| Tests | Vitest for the code, Playwright to drive two browsers on one list | The testing decisions ask for two browsers seeing each other's ticks, and a tick made offline arriving later | — |

---

# Part 2: How we'll build it

## Overview

3 waves and 6 slices covering all 7 requirements.

| Wave | Capability you'll watch | Why now (the risk it removes) | Exit demo | Slices |
|---|---|---|---|---|
| W9 | One list, shared live | Ticks might not reach the other phones fast enough to stop double buying, which is the whole point | Two of you open the link on your phones. One adds "milk" and it appears on the other phone. The other ticks it, and within seconds it shows greyed on the first phone. Clear it, and it's gone from both. | 3 |
| W10 | Works with no signal | Signal in the shop is poor. A tick lost there brings back the double buying | Put one phone in aeroplane mode, tick "bread" and add "eggs". The other phone shows no change. Turn the signal back on, and both changes appear on the other phone. | 1 |
| W11 | Only our household | Anyone with the link could see or change the list | The first member creates the household and sends an invite link. The teenager joins with it. The same link used again is refused. Someone signed in from another household sees nothing of your list. | 2 |

## Dependency graph

```mermaid
graph LR
  W9 --> W10
  W9 --> W11
```

| Wave | Needs |
|---|---|
| W9 | — |
| W10 | W9 |
| W11 | W9 |

---

## W9 · One list, shared live

**Why now.** If live sharing doesn't work in the shop, nothing else is worth building. It is proven first, on real phones.

**Exit demo.** Two of you open the link on your phones. One adds "milk" and it appears on the other phone. The other ticks it, and within seconds it shows greyed on the first phone. Clear it, and it's gone from both.

**Hands over.** The hosted app, the shared list and live updates that the later waves build on.
**Defers.** Working with no signal → W10. Households, invites and sign-in → W11.
**Your set-up.** A place to host the app, so it opens on each phone

| Slice | Outcome | Serves | Depends on |
|---|---|---|---|
| S9.1 Hosted app on the phone | The list page opens from a link in a phone's browser, with nothing to install | APP-01 | — |
| S9.2 Add an item | A member adds an item and it is on the one shared list | LST-01 | S9.1 |
| S9.3 Tick and clear, live | Ticking shows the item greyed on every open list within 5 seconds, until someone clears it | LST-02, LST-03 | S9.2 |

### S9.1 Hosted app on the phone

Wave W9 · One list, shared live

**Outcome.** The list page opens from a link in a phone's browser, with nothing to install

**Serves.** APP-01

**Depends on.** —

**Unlocks.** Every later slice ships to the same link the household uses

**Tests.** The page loads in a phone-sized browser. A deploy check opens the hosted link

**Acceptance evidence.** The link opening on a phone (screenshot)

### S9.2 Add an item

Wave W9 · One list, shared live

**Outcome.** A member adds an item and it is on the one shared list

**Serves.** LST-01

**Depends on.** S9.1

**Tests.** Adding an item stores it and shows it. Two browsers see the same list

**Acceptance evidence.** Two browsers showing the same added item

### S9.3 Tick and clear, live

Wave W9 · One list, shared live

**Outcome.** Ticking shows the item greyed on every open list within 5 seconds, until someone clears it

**Serves.** LST-02, LST-03

**Depends on.** S9.2

**Tests.** Two browsers: a tick in one shows greyed in the other within 5 seconds. Clearing removes it from both

**Acceptance evidence.** A recording of two phones, tick to greyed, with the time

---

## W10 · Works with no signal

**Why now.** Offline is the household's main condition (D-2), and it is the hardest part technically, so it comes straight after live sharing works.

**Exit demo.** Put one phone in aeroplane mode, tick "bread" and add "eggs". The other phone shows no change. Turn the signal back on, and both changes appear on the other phone.

**Hands over.** An offline-safe list that the household features build on.
**Defers.** —

| Slice | Outcome | Serves | Depends on |
|---|---|---|---|
| S10.1 Keep changes made offline | Items added or ticked with no signal are kept and sent when the signal returns | LST-04 | S9.3 |

### S10.1 Keep changes made offline

Wave W10 · Works with no signal

**Outcome.** Items added or ticked with no signal are kept and sent when the signal returns

**Serves.** LST-04

**Depends on.** S9.3

**Tests.** A browser taken offline adds and ticks. Back online, the other browser receives both. Nothing is lost on reload while offline

**Acceptance evidence.** A recording: aeroplane mode, changes, signal back, changes arrive

---

## W11 · Only our household

**Why now.** Until now the list is open to anyone with the link. This wave closes it before real use, once the list itself is proven.

**Exit demo.** The first member creates the household and sends an invite link. The teenager joins with it. The same link used again is refused. Someone signed in from another household sees nothing of your list.

**Hands over.** A private, shared, offline-safe list: the finished first release.
**Defers.** —

| Slice | Outcome | Serves | Depends on |
|---|---|---|---|
| S11.1 Create a household and invite | The first member creates the household and invites others with a link that works once | HSE-01 | S9.2 |
| S11.2 Members only | Only members can see or change their household's list | HSE-02 | S11.1 |

### S11.1 Create a household and invite

Wave W11 · Only our household

**Outcome.** The first member creates the household and invites others with a link that works once

**Serves.** HSE-01

**Depends on.** S9.2

**Tests.** Creating a household makes its list. An invite link joins once and is refused the second time

**Acceptance evidence.** Joining with a link, then the same link refused

### S11.2 Members only

Wave W11 · Only our household

**Outcome.** Only members can see or change their household's list

**Serves.** HSE-02

**Depends on.** S11.1

**Tests.** A non-member is refused reading and changing the list, in the app and directly against the data

**Acceptance evidence.** The refusal shown to a non-member

---

## Requirement → slice

| Requirement | Slices |
|---|---|
| LST-01 | S9.2 |
| LST-02 | S9.3 |
| LST-03 | S9.3 |
| LST-04 | S10.1 |
| HSE-01 | S11.1 |
| HSE-02 | S11.2 |
| APP-01 | S9.1 |
