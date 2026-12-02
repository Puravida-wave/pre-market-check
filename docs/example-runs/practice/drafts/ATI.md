# Escalation draft — ATI

**To:** ATI
**Subject:** ENG-003 order-router down: not due yet, New York opens at 14:30Z, no failover engine

## What we checked

Pre-market check 10 (Iota and market access) and check 5 (Admiral alerts) for scenario practice, trading date 2026-11-04.

## What we found

- ENG-003 (iota-us-primary) is live and serves XNAS and XNYS (`iota_engines.csv:4`, is_live: True, exchange_ids: XNAS;XNYS)
- The order-router service on ENG-003 is not running (`iota_services.csv:8`, is_running: False)
- A Critical engine alert for ENG-003 was raised at 07:28:11Z and is not acknowledged (`alerts_check.csv:6`, level: Critical, acknowledged: False)
- No other engine covers XNAS or XNYS — ENG-003 is the only US engine (`iota_engines.csv` has no second US engine)
- XNAS opens at 14:30Z, so its connections are not due yet (`trading_hours.csv:4`)

## What we think

**Hypothesis:** The Critical alert is likely caused by the order-router being down. The alert timestamp (07:28Z) and the service state are consistent. This was not planned — the handover states "No planned maintenance on Iota engines today" (`context/handover.md:15`).

## What we need from you

1. Restore the ENG-003 order-router service before New York opens at 14:30Z
2. Acknowledge the Critical engine alert with root cause
3. Confirm whether XNYS is affected (no trading_hours row available for XNYS)

## When we recheck

15 minutes, and again before 14:30Z. If the order-router is still down then, it blocks US trading. Looking for: iota_services.csv showing ENG-003 order-router is_running True and the alert acknowledged.
