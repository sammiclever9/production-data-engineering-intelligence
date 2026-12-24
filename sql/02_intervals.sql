-- Keep the schedule as the spine, not the delivered readings.
CREATE TEMP VIEW ledger AS
SELECT i.interval_id,i.shift_id,i.shift_date,i.line_id,i.product_id,i.shift_name,i.interval_start,i.duration_minutes,
 CASE WHEN a.reason='valid_reading' THEN 'valid' WHEN a.reason='partial_reading' THEN 'partial'
      WHEN x.interval_id IS NULL THEN 'missing' ELSE 'blocked' END AS interval_status,
 a.delivery_id,a.revision,a.machine_units,a.case_count,p.units_per_case,
 a.case_count*p.units_per_case AS packaged_units,a.wip_open_units,a.wip_close_units,
 a.wip_close_units-a.wip_open_units AS net_wip_change,a.recorded_scrap_units,a.downtime_minutes
FROM expected_intervals i LEFT JOIN audit a ON i.interval_id=a.interval_id AND a.decision='accepted'
LEFT JOIN (SELECT DISTINCT interval_id FROM raw_events) x ON x.interval_id=i.interval_id
JOIN products p ON i.product_id=p.product_id;
