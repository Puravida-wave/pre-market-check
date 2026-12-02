# Escalation draft — Execution desk

**To:** Execution desk
**Subject:** AAPL.OQ position break +1000 shares and unapproved restriction, plus missing data items

## What we checked

Pre-market checks 2 (Positions), 2b (Manual trades), 6b (Risk instructions), 1 (Close prices), and 0 (Trading hours) for scenario practice, trading date 2026-11-04.

## What we found

### 1. AAPL.OQ position break (F-T2)

- Extractor and bookings both show 42,000 shares; epsilon shows 41,000 — break +1,000 shares, USD 231,870 (`position_extractor.csv:5`, `position_epsilon.csv:5`, `position_bookings.csv:5`)
- Manual trade MT-0004514 is Buy 5,000 AAPL.OQ, no CA reference (`manual_trades_check.csv:4`) — the trade quantity (5,000) does not match the break (1,000)

### 2. AAPL.OQ restriction not approved (F-13)

- Instruction RI-000782 (Open, effective 2026-11-04): "Add AAPL.OQ to restricted list pending compliance review" (`risk_instructions.csv:3`)
- CHG-20261104-0002 has no approving user and is not in live settings (`risk_instruction_changes.csv:3`)
- AAPL.OQ is currently unrestricted and tradeable

### 3. Reuters close missing for AAPL.OQ (F-09)

- QTG 231.87, Bloomberg 231.87, Reuters empty (`close_price_check.csv:5`)
- Two sources agree; three-way validation cannot complete

### 4. Missing trading hours (F-06, F-07)

- No XNYS row in trading_hours.csv, but XNAS (same engine) opens at 14:30Z (`trading_hours.csv:4`)
- No XHKG row — may be a holiday

## What we think

**Position break:** Epsilon may have failed to book a 1,000-share portion. The manual trade does not explain the break.

**Restriction:** The compliance request was submitted but never approved, so AAPL.OQ is unrestricted despite the RISK-1043 instruction.

## What we need from you

1. Investigate the 1,000-share epsilon shortfall for dpfmId 00034567 (AAPL.OQ)
2. Escalate to compliance (dchen) to approve or close instruction RI-000782 before trading
3. Confirm Reuters feed status for AAPL.OQ
4. Confirm XNYS and XHKG trading status for 2026-11-04

## When we recheck

15 minutes. Looking for: epsilon position updated, restriction instruction resolved, Reuters price populated, trading_hours rows confirmed.
