# Source and output contract

All data are synthetic. CSVs use UTF-8 with headers. Empty measure cells represent null; JSON exports use literal null. Text keys are required. Timestamps are fixed-width UTC `YYYY-MM-DDTHH:MM:SSZ` and comparable lexicographically. Counts are whole units, never rates. 

| File | Key or grain | Fields / meaning |
|---|---|---|
| data/reference/products.csv | product_id | units_per_case: positive, static conversion for the four-day fixture |
| data/reference/expected_intervals.csv | interval_id | shift_id, shift_date (date **of start**, not receipt), line_id, product_id, shift_name, interval_start, duration_minutes |
| data/bronze/production_events.csv | delivery_id | received_at (transport timestamp), interval_id (business key), revision (version starting at 1), reported line_id/product_id, machine_units, case_count, wip_open_units, wip_close_units, recorded_scrap_units, downtime_minutes |
| outputs/event_audit.csv | delivery_id | raw values plus matched shift_id, decision and reason |
| outputs/quarantine.csv | delivery_id | the audit subset with decision = quarantined; not the count of blocked intervals |
| outputs/silver_intervals.csv | interval_id | schedule fields plus interval_status, accepted delivery_id/revision, original and derived measures including packaged_units and net_wip_change |
| outputs/gold_shifts.csv | shift_id | schedule dimensions, expected_intervals, accepted_intervals (includes partial), valid_intervals (all fields available), signed gap measures, source totals, downtime_minutes, status |
| outputs/quality_summary.json | whole build | record dispositions, expected/missing/partial/blocked hours and shift coverage |
| outputs/studio.json | whole build | schema_version, synthetic, shifts, quality, audit and intervals, all populated from the SQL outputs |

**Hourly meanings:** machine_units is interval production at the machine, not a cumulative meter. case_count is completed cases for the *same* hour. Opening/closing WIP are physical counts within the same accounting boundary, not lagged estimated balances. Scrap is reported separately. All five count categories plus downtime must be nonnegative if present. Downtime must be ≤ interval duration. Signed quantities are derived only after validation.

**Deliberate exceptions in the fixture** (shift date shown, hour number 1–8 within shift):

| Key | What it exercises |
|---|---|
| Nov 02 · L-A · Day · 01 | Exact replay with a different transport ID |
| Nov 03 · L-A · Day · 06 | Negative reported cases |
| Nov 03 · L-A · Night · 03 | Older revision received after the current revision |
| Nov 03 · L-B · Day · 05 | Same latest revision, different machine counts |
| Nov 04 · L-A · Day · 02 | Later revision, received a day after the reading |
| Nov 04 · L-A · Night · 04 | Valid older revision followed by invalid 78-minute downtime in a 60-minute hour |
| Nov 04 · L-B · Day · 03 | Missing closing WIP; packaged units and scrap are still known |
| Nov 05 · L-A · Day · 04 | Scheduled interval without a delivery |
| Nov 05 · L-B · Day · 05 | Product contradicts product reference/schedule |
| Nov 05 · L-B · Night · 07 | Missing recorded scrap; WIP-adjusted gap remains available |
| UNSCHEDULED/01 | No matching scheduled slot; stays in quarantine without a shift_id |

Product `P-48` uses 48 units per case; `P-72` uses 72. The fixture assumes no intra-shift product change; in real master data use an effective-dated conversion and model mixed production explicitly. Full fixtures are checked in, so no account, network, token or client system is needed.
