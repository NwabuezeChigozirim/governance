# Functional specification: Meeting room booking

Prepared by the facilities team for the Lagos office (12 people, 3 meeting rooms).

## 1. Purpose

Staff book meeting rooms on a shared spreadsheet today. Double bookings happen
every week, and nobody can see from their desk whether a room is free.

## 2. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | A staff member can see every room's bookings for today and the next 14 days | Must |
| FR-02 | A staff member can book a free room for a time slot | Must |
| FR-03 | The system refuses a booking that overlaps an existing one in the same room | Must |
| FR-04 | A staff member can cancel their own booking | Must |
| FR-05 | The office manager can cancel any booking | Should |
| FR-06 | Each room shows its capacity and equipment | Could |

Booking rules follow FR-03: no overlaps. See also FR-02 for the slot length.

## 3. Non-functional requirements

- **NFR-01**: Pages load in under two seconds on the office Wi-Fi.
- **NFR-02**: Staff sign in with their existing company Google accounts.
