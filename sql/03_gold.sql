-- COUNT(field) guards each dependency separately; missing does not mean zero.
CREATE TEMP VIEW shift_totals AS
SELECT shift_id,shift_date,line_id,product_id,shift_name,
 COUNT(*) AS expected_intervals,COUNT(delivery_id) AS accepted_intervals,
 SUM(CASE WHEN interval_status='valid' THEN 1 ELSE 0 END) AS valid_intervals,
 CASE WHEN COUNT(machine_units)=COUNT(*) THEN SUM(machine_units) END AS machine_units,
 CASE WHEN COUNT(packaged_units)=COUNT(*) THEN SUM(packaged_units) END AS packaged_units,
 CASE WHEN COUNT(net_wip_change)=COUNT(*) THEN SUM(net_wip_change) END AS net_wip_change,
 CASE WHEN COUNT(recorded_scrap_units)=COUNT(*) THEN SUM(recorded_scrap_units) END AS recorded_scrap_units,
 CASE WHEN COUNT(downtime_minutes)=COUNT(*) THEN SUM(downtime_minutes) END AS downtime_minutes,
 CASE WHEN MIN(CASE WHEN interval_status='valid' THEN 1 ELSE 0 END)=1 THEN 'complete' ELSE 'incomplete' END AS status
FROM ledger GROUP BY shift_id,shift_date,line_id,product_id,shift_name;

CREATE TEMP VIEW gold AS
SELECT shift_id,shift_date,line_id,product_id,shift_name,expected_intervals,accepted_intervals,valid_intervals,
 machine_units,packaged_units,net_wip_change,recorded_scrap_units,
 machine_units-packaged_units AS cases_only_gap_units,
 machine_units-packaged_units-net_wip_change AS wip_adjusted_gap_units,
 machine_units-packaged_units-net_wip_change-recorded_scrap_units AS residual_units,
 downtime_minutes,status FROM shift_totals;
