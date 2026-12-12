# Interview: meeting room booking (sample)

A rehearsal of the describe skill from an FSD. The owner's answers are stand-ins written
for this sample. The FSD was read in full first and its 8 requirements indexed under their
own IDs. Only gaps were asked about, each through the question tool with the recommendation first.

**Looked up, not asked:** 12 staff and 3 rooms (FSD §1); sign-in is company Google
accounts (NFR-02); no overlaps (FR-03).

## Round 1 (gaps in the FSD)
1. FR-02 says "a time slot" but no length is given (§2 points to FR-02 for it). → **30-minute steps, up to 4 hours (Recommended)** · 15-minute steps · any length
2. FR-05 is "Should". Is the office manager role in this release? → **Yes, one office manager role (Recommended)** · later
3. FR-06 is "Could". Build it now? → **Yes, capacity and equipment as text set by the office manager (Recommended)** · leave it out

## Round 2 (follow-ups)
4. Who sets up the rooms? The FSD doesn't say. → **The office manager adds and edits rooms (Recommended)** · fixed in the code
5. Should people be told about changes to their booking? → **Email the person when someone else cancels their booking (Recommended)** · no emails · email every change
6. Recurring bookings (every Monday)? → **Not now (Recommended)** · yes

## Agreed terms
- "booking" (not "reservation" or "meeting"), "room", "slot" (a 30-minute step), "office manager" (not "admin").

## Confirmation
Summary shown; owner chose **"Yes, that's right (Recommended)"**.

## Step 3: Stack
`stack.py read` found no code, so this is new work and the stack is recommended against part 1 and the FSD.

Which stack should the booking app be built with? → **A Next.js web app in TypeScript, Supabase for the database and Google sign-in, Resend for email (Recommended)**: the database itself refuses overlapping bookings, and staff sign in with their company accounts · keep the spreadsheet and add scripts (can't stop two people booking at once) · our own server and database (more to run and look after)

Owner chose the recommendation, so it was recorded with `stack_accepted`.

## Step 4: Waves
**Risks found, riskiest first:** two people can still take the same slot (FR-03); company Google sign-in depends on a set-up outside the app (NFR-02); the manager can't run the rooms without a developer.

Are the three waves in the right order, with the right demos? → **Yes: clashes first, then sign-in, then the manager's tools (Recommended)** · sign-in first · manager's tools first
