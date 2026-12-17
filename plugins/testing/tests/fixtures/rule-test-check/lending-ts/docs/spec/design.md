# Shelf lending service: design

Shelf lends books from a neighbourhood library to its members. There are two roles: member and librarian.
This document is the source of truth for what the service must do.

## 1. Accounts

Only a librarian can delete a member account. A member who tries gets `FORBIDDEN`.

Deleting a member account deletes that member's reservations and no one else's.

When a member account is deleted, the member's loan history is kept for 30 days and then purged, so that late returns can still be matched to the member.

A member's public profile, as other members see it, shows the name only. The email address and phone number are never included.

## 2. Loans

A member sees only their own loans in `GET /loans`.

A book that is already on loan cannot be lent again until it is returned.

Returning a book closes its loan and records the return date.

A member with an overdue loan can borrow one book at a time.

## 3. Reservations

A member can cancel only their own reservations. Cancelling someone else's reservation is refused with `FORBIDDEN`.

When a reserved book is back on the shelf, the reservation shows a hold end date 3 days later.

## 4. Export

Librarians can download a CSV of all members. The CSV never includes phone numbers.

## 5. Structure and operations

Code under `src/domain` never imports from `src/http`. Permission checks live in the domain, so every entry point goes through them.

All traffic is encrypted in transit. TLS ends at the hosting platform's proxy, in front of this service.

Any change to the loan limit needs the head librarian's written approval before it is released.

## 6. Limits

| Limit | Value |
|---|---|
| Loans per member | 5 |
| Reservation hold | 3 days |

Error codes are upper-case words joined by underscores, such as `LIMIT_REACHED`.
