# Plan: Meeting room booking

Revision 1. Generated from the plan's JSON; edit that, not this file.

---

# Part 1: What we're building

Confirmed by the owner on 2026-12-12.

## The problem

Staff book the three meeting rooms on a shared spreadsheet. Double bookings happen every week and nobody can see from their desk whether a room is free.

## Who it's for

| Who | What they need |
|---|---|
| Staff (12 people) | See which rooms are free and book or cancel their own bookings |
| Office manager | Set up rooms and cancel any booking |

## Requirements

These 10 requirements are the total the build is measured against.

### From the FSD (fsd.md)

The FSD's 8 requirements keep their own IDs and wording; read them there. Only what the interview settled about them is recorded here.

| ID | Settled in the interview |
|---|---|
| FR-01 | — |
| FR-02 | Slots are 30-minute steps, from 30 minutes up to 4 hours |
| FR-03 | — |
| FR-04 | — |
| FR-05 | In this release, with one office manager role |
| FR-06 | In this release; capacity and equipment are text the office manager sets |
| NFR-01 | — |
| NFR-02 | — |

### Added to the FSD

| ID | Requirement |
|---|---|
| ADD-01 | The office manager can add a room and edit its name, capacity and equipment |
| ADD-02 | When someone else cancels a booking, the person who made it gets an email |

## Glossary

| Term | Meaning | Avoid |
|---|---|---|
| Booking | One room held by one person for one slot | reservation, meeting |
| Slot | A start time and length in 30-minute steps | — |
| Office manager | The one person who sets up rooms and can cancel any booking | admin |

## Decisions

| # | Decision |
|---|---|
| D-1 | The FSD's 'Should' and 'Could' requirements are both in this release |

## Owner set-up items

| Item | Needed by | Done when |
|---|---|---|
| A Google sign-in set up for the company's accounts | The first demo | A staff member can sign in |
| An email account the app can send from | ADD-02 | A test email arrives |

## Testing decisions

- Two people booking the same slot at once: one succeeds, one is refused
- Page load timed on the office Wi-Fi

## Out of scope

- Recurring bookings
- Rooms in other offices

---

# Stack

Recommended against part 1 and accepted by the owner on 2026-12-12.

| Choice | Decision | Why | Alternatives weighed |
|---|---|---|---|
| App | A web app in TypeScript with Next.js | Staff check rooms from their desks in a browser (FR-01), and pages render on the server to load fast (NFR-01) | Keep a shared spreadsheet with scripts, A plain HTML site with a small Python server |
| Data and sign-in | Supabase: a hosted Postgres database with Google sign-in | The database refuses overlapping bookings itself (FR-03), and Google sign-in uses the company accounts (NFR-02) | Firebase, Our own server and database |
| Email | Resend, sending from the account the owner sets up | Cancellation emails (ADD-02) | — |
| Tests | Vitest for the code, Playwright for two people booking at once | The testing decisions ask for two simultaneous bookings and a timed page load | — |

---

# Part 2: How we'll build it

## Overview

3 waves and 7 slices covering all 2 requirements.

| Wave | Capability you'll watch | Why now (the risk it removes) | Exit demo | Slices |
|---|---|---|---|---|
| W1 | Book a room without clashes | Double bookings are the problem. If two people can still take the same slot, the app fails at its one job | Two people try to book Room A at 10:00 at the same moment. One gets it, the other is told it's taken. Both see the booking on the 14-day view, and the page opens in under two seconds on the office Wi-Fi. | 3 |
| W2 | Signed in as yourself | Company Google sign-in depends on a set-up outside the app that might not behave | A staff member signs in with their company Google account and books a room. A personal Gmail account is refused. They cancel their own booking, but can't cancel a colleague's. | 2 |
| W3 | The office manager runs the rooms | The manager can't set up rooms or fix mistakes without a developer | The office manager adds "Room D, 6 seats, screen" and staff see it with its details. The manager cancels a staff member's booking, and that staff member gets an email saying so. | 2 |

## Dependency graph

```mermaid
graph LR
  W1 --> W2
  W2 --> W3
```

| Wave | Needs |
|---|---|
| W1 | — |
| W2 | W1 |
| W3 | W2 |

---

## W1 · Book a room without clashes

**Why now.** The overlap rule is the reason for the app and the hardest thing to get right under two people booking at once, so it is proven first.

**Exit demo.** Two people try to book Room A at 10:00 at the same moment. One gets it, the other is told it's taken. Both see the booking on the 14-day view, and the page opens in under two seconds on the office Wi-Fi.

**Hands over.** The rooms, the bookings and the overlap rule that every later wave uses.
**Defers.** Signing in with company Google accounts → W2. The office manager's room set-up and cancellations → W3.

| Slice | Outcome | Serves | Depends on |
|---|---|---|---|
| S1.1 See the rooms' bookings | Anyone in the office sees every room's bookings for today and the next 14 days | FR-01, NFR-01 | — |
| S1.2 Book a slot | A staff member books a free room for a 30-minute to 4-hour slot | FR-02 | S1.1 |
| S1.3 No overlaps | A booking that overlaps another in the same room is refused, even when two arrive at once | FR-03 | S1.2 |

### S1.1 See the rooms' bookings

Wave W1 · Book a room without clashes

**Outcome.** Anyone in the office sees every room's bookings for today and the next 14 days

**Serves.** FR-01, NFR-01

**Depends on.** —

**Tests.** The view lists the three rooms and 15 days of bookings. Page load timed under two seconds

**Acceptance evidence.** The 14-day view (screenshot) and the timed load

### S1.2 Book a slot

Wave W1 · Book a room without clashes

**Outcome.** A staff member books a free room for a 30-minute to 4-hour slot

**Serves.** FR-02

**Depends on.** S1.1

**Tests.** Valid slots book and show on the view. A 15-minute or 5-hour slot is refused

**Acceptance evidence.** A booking made and shown on the view

### S1.3 No overlaps

Wave W1 · Book a room without clashes

**Outcome.** A booking that overlaps another in the same room is refused, even when two arrive at once

**Serves.** FR-03

**Depends on.** S1.2

**Tests.** Overlaps refused. Two simultaneous bookings for one slot: exactly one succeeds

**Acceptance evidence.** A recording of the two-people demo

---

## W2 · Signed in as yourself

**Why now.** Cancelling your own booking needs to know who you are. Sign-in comes before anything that depends on identity.

**Exit demo.** A staff member signs in with their company Google account and books a room. A personal Gmail account is refused. They cancel their own booking, but can't cancel a colleague's.

**Hands over.** Signed-in staff and booking ownership.
**Defers.** The office manager cancelling any booking → W3.
**Your set-up.** A Google sign-in set up for the company's accounts

| Slice | Outcome | Serves | Depends on |
|---|---|---|---|
| S2.1 Sign in with Google | Staff sign in with their company Google accounts. Other accounts are refused | NFR-02 | S1.1 |
| S2.2 Cancel your own booking | A staff member cancels their own booking, and only their own | FR-04 | S2.1, S1.2 |

### S2.1 Sign in with Google

Wave W2 · Signed in as yourself

**Outcome.** Staff sign in with their company Google accounts. Other accounts are refused

**Serves.** NFR-02

**Depends on.** S1.1

**Tests.** A company account signs in. A personal account is refused. Bookings record who made them

**Acceptance evidence.** Signing in, and a personal account refused

### S2.2 Cancel your own booking

Wave W2 · Signed in as yourself

**Outcome.** A staff member cancels their own booking, and only their own

**Serves.** FR-04

**Depends on.** S2.1, S1.2

**Tests.** The owner of a booking can cancel it. Anyone else is refused

**Acceptance evidence.** Cancelling your own booking, and a colleague's refused

---

## W3 · The office manager runs the rooms

**Why now.** With booking and identity proven, the manager's tools come last: they build on both.

**Exit demo.** The office manager adds "Room D, 6 seats, screen" and staff see it with its details. The manager cancels a staff member's booking, and that staff member gets an email saying so.

**Hands over.** The finished first release.
**Defers.** —
**Your set-up.** An email account the app can send from

| Slice | Outcome | Serves | Depends on |
|---|---|---|---|
| S3.1 Manage rooms | The office manager adds rooms and edits their name, capacity and equipment, and staff see them | ADD-01, FR-06 | S2.1 |
| S3.2 Manager cancels, owner is told | The office manager cancels any booking, and the person who made it gets an email | FR-05, ADD-02 | S2.2 |

### S3.1 Manage rooms

Wave W3 · The office manager runs the rooms

**Outcome.** The office manager adds rooms and edits their name, capacity and equipment, and staff see them

**Serves.** ADD-01, FR-06

**Depends on.** S2.1

**Tests.** Only the manager can add or edit a room. Each room shows its capacity and equipment

**Acceptance evidence.** A new room with its details on the view

### S3.2 Manager cancels, owner is told

Wave W3 · The office manager runs the rooms

**Outcome.** The office manager cancels any booking, and the person who made it gets an email

**Serves.** FR-05, ADD-02

**Depends on.** S2.2

**Tests.** The manager can cancel anyone's booking. The booking's owner gets one email. Cancelling your own sends none

**Acceptance evidence.** The cancellation and the email that arrived

---

## Requirement → slice

| Requirement | Slices |
|---|---|
| FR-01 | S1.1 |
| FR-02 | S1.2 |
| FR-03 | S1.3 |
| FR-04 | S2.2 |
| FR-05 | S3.2 |
| FR-06 | S3.1 |
| NFR-01 | S1.1 |
| NFR-02 | S2.1 |
| ADD-01 | S3.1 |
| ADD-02 | S3.2 |
