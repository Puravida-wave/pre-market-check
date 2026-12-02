# Escalation draft — Forecasting support

**To:** Forecasting support
**Subject:** ALPHA_REV_02 stale and degraded, ALPHA_CARRY_04 missing, ALPHA_VOL_03 EU dropped

## What we checked

Pre-market checks 9 (Alpha strength), 13 (Alpha status), and 5 (Admiral alerts) for scenario practice, trading date 2026-11-04.

## What we found

### 1. ALPHA_REV_02 stale with uninstructed strength drop (F-T1)

- EU strength dropped from 0.58 to 0.31, change 0.27 — exceeds 0.1 max (`alpha_strength_current.csv:4`, strength: 0.31; `alpha_strength_previous.csv:4`, strength: 0.58)
- Status is Stale (`alpha_status_check.csv:3`, StalenessInfo.Status: Stale)
- Warning alert (Alpha) raised at 07:05:47Z, unacknowledged (`alerts_check.csv:4`)
- No alpha strength changes were instructed for today (`context/releases.md:12`, `context/handover.md:11`)

### 2. ALPHA_CARRY_04 APAC empty strength and Unknown status (F-T4)

- Current strength is empty, previous was 0.36 (`alpha_strength_current.csv:7`, strength: ""; `alpha_strength_previous.csv:8`, strength: 0.36)
- Status is Unknown (`alpha_status_check.csv:5`, StalenessInfo.Status: Unknown)
- XTKS did not trade on 3 Nov (Culture Day) (`context/handover.md:7`)

### 3. ALPHA_VOL_03 EU missing from current file (F-14)

- Previous strength was 0.49 (`alpha_strength_previous.csv:7`), entire row absent from current file
- US region for the same alpha is present with strength 0.57 (`alpha_strength_current.csv:6`)
- No alpha changes were instructed (`context/releases.md:12`)

## What we think

**ALPHA_REV_02:** The Stale status indicates the alpha failed to refresh, causing strength degradation. All three signals (strength drop, stale status, warning alert) are consistent.

**ALPHA_CARRY_04:** May depend on XTKS data. The holiday on 3 Nov could have prevented the alpha from computing for the 4 Nov session.

**ALPHA_VOL_03 EU:** The row absence (not just an empty value) suggests a data-delivery or extraction issue, not an intentional decommission — the US region for the same alpha is present.

## What we need from you

1. Investigate why ALPHA_REV_02 is Stale and whether the strength drop is a data issue or genuine model degradation. Acknowledge the Warning alert.
2. Confirm whether ALPHA_CARRY_04 failed to compute due to stale XTKS inputs after the holiday
3. Confirm whether ALPHA_VOL_03 EU was dropped in the current extract or intentionally removed

## When we recheck

30 minutes. Looking for: ALPHA_REV_02 status Fresh with stable strength, ALPHA_CARRY_04 strength repopulated, ALPHA_VOL_03 EU row restored.
