# Escalation draft — Platform Support

**To:** Platform Support
**Subject:** Critical XLON feed alert, XTKS feed degraded with APAC forecast breach, XPAR feed/data missing

## What we checked

Pre-market checks 5 (Admiral alerts), 11 (Feed health), 12 (Desires and forecasts), and 0 (Trading hours) for scenario practice, trading date 2026-11-04.

## What we found

### 1. XLON_MD_Primary critical feed alert (F-12)

- Critical feed alert raised at 07:42:18Z, not acknowledged (`alerts_check.csv:2`, level: Critical, acknowledged: False)
- XLON opens at 08:00Z, after the alert
- Feed heartbeat is currently 1.00 (`feed_health_check.csv:2`), suggesting recovery

### 2. XTKS feed degraded + APAC forecasts breached (F-T5)

- XTKS heartbeat is 0.62, below the 0.9 threshold (`feed_health_check.csv:5`, heartbeat_rate: 0.62)
- XTKS traded from 00:00Z to 06:30Z and is closed now (`trading_hours.csv:6`), site TY3 (`feed_health_check.csv:5`)
- APAC PROD forecasts breach all three limits (`forecast_desire_check.csv:4`):
  - GoodPercentage 91.4 (threshold 95.0)
  - MissingForecast 14 (limit 10)
  - ProportionOfAlphasWithBadForecasts 0.068 (limit 0.05)
- XTKS did not trade on 3 Nov (Culture Day) (`context/handover.md:7`)

### 3. XPAR missing from trading hours and feed dead (F-08)

- No XPAR row in trading_hours.csv for 2026-11-04
- XPAR feed heartbeat is 0.00 (`feed_health_check.csv:6`)
- ENG-001 serves XPAR and is live (`iota_engines.csv:2`); XLON and XETR on the same engine are healthy
- 4 Nov 2026 is not a standard French public holiday

## What we think

**XLON:** The alert may reflect a transient pre-open blip that has since resolved — heartbeat is now 1.00.

**XTKS:** The return from a Tokyo holiday (Culture Day, 3 Nov) may have caused feed instability. The degraded feed is the likely upstream cause of the APAC forecast quality breach.

**XPAR:** More likely a data-publication failure than a holiday, given that XLON and XETR (same engine) are healthy.

## What we need from you

1. Investigate and acknowledge the XLON_MD_Primary critical alert — XLON opens at 08:00Z
2. Investigate the XTKS feed degradation at site TY3
3. Confirm whether XPAR is closed on 2026-11-04 or whether this is a feed/data failure

## When we recheck

15 minutes. Looking for: XLON alert acknowledged, XTKS heartbeat >= 0.9, XPAR status confirmed.
