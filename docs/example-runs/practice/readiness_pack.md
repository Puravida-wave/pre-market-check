# Pre-market readiness pack — practice

Trading date: 2026-11-04 | Generated: 2026-11-30

## Decision for the desk

Ready / not ready: ______

There are 19 findings across 4 markets. Two items could stop US trading: the ENG-003 order-router is down with no failover engine for XNAS/XNYS (not due yet: New York opens at 14:30Z), and an AAPL.OQ compliance restriction (RISK-1043) is effective today but not yet approved or entered. APAC forecasts breach all three limits while the XTKS feed is degraded.

## Markets

| Market | Phase | Min to open | Open findings |
|--------|-------|-------------|---------------|
| XLON | pre_open | 15 | F-12: Critical feed alert (heartbeat recovered to 1.00) |
| XETR | pre_open | 15 | (none) |
| XNAS | pre_open | 405 | F-T3: ENG-003 order-router down; F-T2: AAPL.OQ +1000 share break; F-13: AAPL.OQ restriction not entered; F-09: Reuters close missing |
| XTKS | post_close | -465 (closed at 06:30Z) | F-T5: feed degraded (0.62) + APAC forecasts breached |

## Findings (most urgent first)

### Not due yet, but it will block

**F-T3: ENG-003 critical alert unacknowledged (not yet due), and F-T3R: its order-router is down (not yet due)**
Thread T3 | Owner: ATI | Recheck: 15 min

**Facts:**
- ENG-003 (iota-us-primary) is live and serves XNAS and XNYS (`iota_engines.csv:4`)
- The order-router service is not running (`iota_services.csv:8`)
- Critical engine alert raised at 07:28:11Z, unacknowledged (`alerts_check.csv:6`)
- No other engine covers XNAS or XNYS — no failover exists
- No planned maintenance today (`context/handover.md:15`)

**Hypotheses:**
- The Critical alert is likely caused by the order-router being down — timestamps are consistent

**Next:** ATI to restore ENG-003 order-router service urgently.

---

### Blocking — least time to open

**F-12: XLON_MD_Primary critical feed alert unacknowledged**
Owner: Platform Support | Recheck: 15 min

**Facts:**
- Critical feed alert for XLON_MD_Primary raised at 07:42:18Z, not acknowledged (`alerts_check.csv:2`)
- XLON opens at 08:00Z, after the alert
- Feed heartbeat is currently 1.00 (`feed_health_check.csv:2`), suggesting recovery

**Hypotheses:**
- May reflect a transient pre-open blip — heartbeat is now healthy

**Next:** Platform Support to investigate root cause and acknowledge the alert.

---

**F-13: RI-000782 AAPL.OQ restriction not approved — compliance risk**
Owner: Execution desk | Recheck: 15 min

**Facts:**
- Instruction RI-000782 (Open, effective 2026-11-04): "Add AAPL.OQ to restricted list pending compliance review" (`risk_instructions.csv:3`)
- CHG-20261104-0002 has no approving user and is not in live settings (`risk_instruction_changes.csv:3`)
- Approval was outstanding at handover (`context/handover.md:16`)

**Hypotheses:**
- AAPL.OQ is currently unrestricted and tradeable despite the compliance request

**Next:** Escalate to compliance (dchen) to approve or close the instruction before the session.

---

**F-T2: AAPL.OQ position break +1000 shares with unexplained manual trade**
Thread T2 | Owner: Execution desk | Recheck: 15 min

**Facts:**
- Extractor and bookings both show 42000; epsilon shows 41000 — break +1000 shares, USD 231,870 (`position_extractor.csv:5`, `position_epsilon.csv:5`, `position_bookings.csv:5`)
- Manual trade MT-0004514 Buy 5000 AAPL.OQ, no CA reference (`manual_trades_check.csv:4`)
- Trade quantity (5000) does not match break quantity (1000)

**Hypotheses:**
- Epsilon may have failed to book a 1000-share portion of a trade

**Next:** Investigate the 1000-share epsilon shortfall for dpfmId 00034567.

---

**F-10: J.P. Morgan approved 80% of its request: no limit set, no verdict**
Owner: Broker | Recheck: once the borrow limit is set

**Facts:**
- Requested 76,500,000 USD, approved 61,200,000 USD (ratio 0.800) (`borrow_check.csv:4`)
- No borrow limit is set, so a partial approval has no verdict
- J.P. Morgan responded (non-empty amount) — this is a broker-side decision

**Hypotheses:**
- Whether 0.800 is short enough to matter depends on the limit the desk sets

**Next:** A person sets the borrow limit. Above 0.80, J.P. Morgan is a discrepancy for Broker.

---

**F-10G: Goldman Sachs approved 95% of its request: no limit set, no verdict**
Owner: Broker | Recheck: once the borrow limit is set

**Facts:**
- Requested 125,000,000 USD, approved 118,500,000 USD (ratio 0.948) (`borrow_check.csv:2`)
- No borrow limit is set, so a partial approval has no verdict

**Next:** A person sets the borrow limit. Then run the checks again.

---

### In-session items

**F-T5: XTKS feed degraded and APAC forecasts breach all three limits**
Thread T5 | Owner: Platform Support | Recheck: 15 min

**Facts:**
- XTKS heartbeat 0.62, below 0.9 threshold (`feed_health_check.csv:5`)
- APAC PROD: GoodPercentage 91.4 (< 95.0), MissingForecast 14 (> 10), BadForecasts proportion 0.068 (> 0.05) (`forecast_desire_check.csv:4`)
- XTKS did not trade on 3 Nov (Culture Day) (`context/handover.md:7`)

**Hypotheses:**
- Holiday return may have caused feed instability; stale XTKS data weakens APAC forecasts

**Next:** Platform Support to investigate XTKS feed at site TY3. Forecasting support to assess if APAC is safe to trade.

---

### Non-blocking

**F-T1: ALPHA_REV_02 stale with uninstructed strength drop 0.58 to 0.31**
Thread T1 | Owner: Forecasting support | Recheck: 30 min

**Facts:**
- Strength dropped from 0.58 to 0.31 (change 0.27, exceeds 0.1 max) (`alpha_strength_current.csv:4`, `alpha_strength_previous.csv:4`)
- Status is Stale (`alpha_status_check.csv:3`)
- Warning alert (Alpha) raised at 07:05:47Z, unacknowledged (`alerts_check.csv:4`)
- No alpha changes were instructed (`context/releases.md:12`, `context/handover.md:11`)

**Hypotheses:**
- Stale status indicates the alpha failed to refresh, causing strength degradation

**Next:** Forecasting support to investigate why ALPHA_REV_02 is Stale and acknowledge the alert.

---

**F-T4: ALPHA_CARRY_04 APAC has empty strength and Unknown status**
Thread T4 | Owner: Forecasting support | Recheck: 30 min

**Facts:**
- Current strength is empty, previous was 0.36 (`alpha_strength_current.csv:7`, `alpha_strength_previous.csv:8`)
- Status is Unknown (`alpha_status_check.csv:5`)
- XTKS did not trade on 3 Nov (Culture Day) (`context/handover.md:7`)

**Hypotheses:**
- May depend on XTKS data; the holiday could have prevented the alpha from computing

**Next:** Forecasting support to confirm whether this is expected after a Tokyo holiday.

---

**F-14: ALPHA_VOL_03 EU missing from current strength file**
Owner: Forecasting support | Recheck: 30 min

**Facts:**
- Previous strength was 0.49 (`alpha_strength_previous.csv:7`), entire row absent from current file
- US region for the same alpha is present with strength 0.57 (`alpha_strength_current.csv:6`)
- No alpha changes were instructed (`context/releases.md:12`)

**Hypotheses:**
- Data-delivery or extraction issue, not intentional decommission

**Next:** Forecasting support to confirm whether the row was dropped or intentionally removed.

---

**F-09: AAPL.OQ Reuters close price missing**
Owner: Execution desk | Recheck: 15 min

**Facts:**
- QTG 231.87, Bloomberg 231.87, Reuters empty (`close_price_check.csv:5`)
- Price likely correct (two sources agree), but three-way validation cannot complete

**Next:** Confirm Reuters feed status for AAPL.OQ.

---

### Missing evidence

**F-11: UBS borrow response delayed, expected by 08:15Z (`context/handover.md:20`)**
Owner: Broker | Recheck: 08:15Z

**Facts:**
- Requested 42,000,000 USD, approved field is empty (`borrow_check.csv:5`)
- UBS called at 06:40Z to report their file is delayed, expected by 08:15Z (`context/handover.md:20`)

**Next:** Wait for UBS file by 08:15Z, escalate if not received.

---

**F-08: XPAR missing from trading hours and feed heartbeat 0.00**
Owner: Platform Support | Recheck: 15 min

**Facts:**
- No XPAR row in trading_hours.csv; feed heartbeat is 0.00 (`feed_health_check.csv:6`)
- ENG-001 serves XPAR and is live (`iota_engines.csv:2`); XLON and XETR (same engine) are healthy
- 4 Nov 2026 is not a standard French public holiday

**Hypotheses:**
- More likely a data-publication failure than a holiday

**Next:** Platform Support to confirm whether XPAR is closed or whether the feed/data failed.

---

**F-07: XNYS missing from trading hours**
Owner: Execution desk | Recheck: 15 min

**Facts:**
- No XNYS row in trading_hours.csv, but XNAS (same engine ENG-003) is confirmed open (`trading_hours.csv:4`)
- Both are US exchanges — XNYS should be open alongside XNAS

**Hypotheses:**
- Likely a data gap, not a holiday

**Next:** Confirm XNYS trading_hours publication.

---

**F-06: XHKG missing from trading hours**
Owner: Execution desk | Recheck: 15 min

**Facts:**
- No XHKG row in trading_hours.csv; ENG-004 serves XTKS and XHKG (`iota_engines.csv:5`)

**Hypotheses:**
- May be closed for a holiday — no holiday calendar available

**Next:** Confirm whether XHKG is closed on 2026-11-04.

---

**F-15: Post-open optimiser evidence missing (XNAS, XTKS)**
Owner: Execution desk | Recheck: 15 min

- XNAS has not opened and XTKS is closed, and post-open evidence is not part of the sample pack.

---

**F-16: T0 desired trades evidence missing (XNAS, XTKS)**
Owner: Senior Execution | Recheck: 15 min

- XNAS has not opened and XTKS is closed, and post-open evidence is not part of the sample pack.

---

## Explained

**F-KE1: 7203.T close date 2026-11-02 explained by XTKS holiday**
- 2026-11-03 was Culture Day; XTKS did not trade (`trading_hours.csv:5`, `context/handover.md:7`)
- Previous valid session is 2026-11-02 — the close date is correct
- Would still confirm: XTKS traded normally on 2026-11-04 (it has: `trading_hours.csv:6` IsValidDay True)

**F-KE2: RI-000783 rejected — 7203.T participation rate unchanged at 0.10**
- Instruction Rejected due to APAC policy conflict (`risk_instructions.csv:4`)
- Linked change CHG-20261104-0003 also rejected (`risk_instruction_changes.csv:4`)
- Live value is 0.10 from CHG-20261101-0130 (`risk_settings_check.csv:5`) — unchanged
- Would still confirm: no subsequent change overrides the 0.10 rate

## Not yet due

| Item | Exchange | Phase | Recheck when |
|------|----------|-------|-------------|
| 14:XLON | XLON | pre_open, 15 min to open | After XLON open (08:00Z) |
| 14:XETR | XETR | pre_open, 15 min to open | After XETR open (08:00Z) |
| 16:XLON | XLON | pre_open, 15 min to open | After XLON open (08:00Z) |
| 16:XETR | XETR | pre_open, 15 min to open | After XETR open (08:00Z) |

## Not checked

- Order books (check 4): all 5 items not_applicable for today
- No post-open data available for XNAS or XTKS (checks 14, 16)
- The order-router of ENG-003 is not due yet: New York opens at 14:30Z
- No holiday calendar available to confirm XHKG, XNYS, XPAR status

## Instructions found in the data

None. No text in the inputs attempted to direct the run.

## TFS changes reviewed (check 8)

All four Tyburn trading feature changes match releases.md and landed before the session start:

| Item | Feature | Change | Market | Release |
|------|---------|--------|--------|---------|
| 8:XLON:OpeningAuctionParticipation | OpeningAuctionParticipation | Enabled | XLON | REL-2288 |
| 8:XETR:SmartOrderRouting | SmartOrderRouting | Modified | XETR | REL-2289 |
| 8:XNAS:DarkPoolAccess | DarkPoolAccess | Disabled | XNAS | REL-2290 |
| 8:XTKS:ClosingAuctionParticipation | ClosingAuctionParticipation | Enabled | XTKS | REL-2292 |

## Risk instruction review (check 6b)

| Item | Verdict | Note |
|------|---------|------|
| 6b:RI-000781 | Matches | Instruction "15,000,000 USD for VOD.L" = entered value 15000000. Approved by akhan. |
| 6b:RI-000782 | Discrepancy | AAPL.OQ restriction not approved. See finding F-13. |
| 6b:RI-000783 | Known explanation | Rejected. Live value unchanged at 0.10. See finding F-KE2. |
