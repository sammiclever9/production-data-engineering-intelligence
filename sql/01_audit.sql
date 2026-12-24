-- A payload excludes delivery metadata. Replayed deliveries are retained in audit.
CREATE TEMP VIEW payload_variants AS
SELECT DISTINCT interval_id, revision, line_id, product_id, machine_units, case_count,
  wip_open_units, wip_close_units, recorded_scrap_units, downtime_minutes
FROM raw_events;

CREATE TEMP VIEW version_profiles AS
SELECT interval_id, revision, COUNT(*) AS payloads,
  MAX(revision) OVER (PARTITION BY interval_id) AS latest_revision
FROM payload_variants GROUP BY interval_id,revision;

CREATE TEMP VIEW ranked_deliveries AS
SELECT r.*, ROW_NUMBER() OVER (PARTITION BY interval_id, revision, line_id, product_id,
 machine_units,case_count,wip_open_units,wip_close_units,recorded_scrap_units,downtime_minutes
 ORDER BY received_at, delivery_id) AS replay_order
FROM raw_events r;

CREATE TEMP VIEW assessed AS
SELECT r.*, i.shift_id, CASE
 WHEN replay_order>1 THEN 'exact_replay'
 WHEN i.interval_id IS NULL THEN 'unknown_interval'
 WHEN r.revision<1 THEN 'invalid_revision'
 WHEN r.revision<v.latest_revision THEN 'older_revision'
 WHEN v.payloads>1 THEN 'conflicting_latest_payloads'
 WHEN r.line_id<>i.line_id OR r.product_id<>i.product_id OR p.product_id IS NULL THEN 'dimension_mismatch'
 WHEN r.machine_units<0 OR r.case_count<0 OR r.wip_open_units<0 OR r.wip_close_units<0 OR r.recorded_scrap_units<0 THEN 'negative_source_count'
 WHEN r.downtime_minutes<0 OR r.downtime_minutes>i.duration_minutes THEN 'invalid_downtime'
 WHEN r.machine_units IS NULL AND r.case_count IS NULL AND r.wip_open_units IS NULL AND r.wip_close_units IS NULL AND r.recorded_scrap_units IS NULL AND r.downtime_minutes IS NULL THEN 'empty_reading'
 WHEN r.machine_units IS NULL OR r.case_count IS NULL OR r.wip_open_units IS NULL OR r.wip_close_units IS NULL OR r.recorded_scrap_units IS NULL OR r.downtime_minutes IS NULL THEN 'partial_reading'
 ELSE 'valid_reading' END AS reason
FROM ranked_deliveries r JOIN version_profiles v ON r.interval_id=v.interval_id AND r.revision=v.revision
LEFT JOIN expected_intervals i ON r.interval_id=i.interval_id
LEFT JOIN products p ON r.product_id=p.product_id;

CREATE TEMP VIEW audit AS
SELECT delivery_id,received_at,interval_id,revision,line_id,product_id,machine_units,case_count,
 wip_open_units,wip_close_units,recorded_scrap_units,downtime_minutes,shift_id,
 CASE WHEN reason IN ('valid_reading','partial_reading') THEN 'accepted'
      WHEN reason='exact_replay' THEN 'duplicate'
      WHEN reason='older_revision' THEN 'superseded' ELSE 'quarantined' END AS decision,reason
FROM assessed;
