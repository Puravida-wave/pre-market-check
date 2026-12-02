# Escalation draft — Broker

**To:** Broker (J.P. Morgan, Goldman Sachs, UBS)
**Subject:** UBS borrow response delayed, and two partial approvals with no limit set to judge them by

## What we checked

Pre-market check 3 (Borrow) for scenario practice, trading date 2026-11-04.

## What we found

### 1. J.P. Morgan approved part of the request, and no limit is set (F-10)

- Requested borrow: 76,500,000 USD (`borrow_check.csv:4`, RequestedBorrowDollars: 76500000)
- Approved borrow: 61,200,000 USD (`borrow_check.csv:4`, ApprovedBorrowDollars: 61200000)
- Approval ratio: 0.800. The desk has not set a limit, so there is no verdict yet
- J.P. Morgan responded with a non-empty amount — this is a broker-side decision, not a missing response

### 2. Goldman Sachs approved part of the request, and no limit is set (F-10G)

- Requested borrow: 125,000,000 USD (`borrow_check.csv:2`, RequestedBorrowDollars: 125000000)
- Approved borrow: 118,500,000 USD (`borrow_check.csv:2`, ApprovedBorrowDollars: 118500000)
- Approval ratio: 0.948. The desk has not set a limit, so there is no verdict yet

### 3. UBS borrow response delayed (F-11)

- Requested borrow: 42,000,000 USD (`borrow_check.csv:5`, RequestedBorrowDollars: 42000000)
- Approved borrow: empty (`borrow_check.csv:5`, ApprovedBorrowDollars: "")
- UBS called at 06:40Z to report their borrow response file is delayed, expected by 08:15Z (`context/handover.md:20`)

## What we think

**J.P. Morgan and Goldman Sachs:** Whether the reduced approvals matter depends on the limit the desk sets. Until then there is no verdict, and no context notes explain the shortfalls.

**UBS:** The delay is broker-acknowledged and expected to resolve by 08:15Z.

## What we need from you

1. J.P. Morgan: Why is the approved borrow below the request, and can the rest be approved?
2. Goldman Sachs: Can the rest of the request be approved?
3. UBS: Confirm that the borrow response file will arrive by 08:15Z as communicated

## When we recheck

- J.P. Morgan and Goldman Sachs: once a person has set the borrow limit. Looking for: an approved amount that meets it, or an explanation.
- UBS: 08:15Z. Looking for: an approved amount. Escalate if not received by then.
