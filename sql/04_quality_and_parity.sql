-- MySQL 8.0+ | Retail demand & inventory v2 | UTF-8
SET SESSION sql_mode = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
SET SESSION div_precision_increment = 8;
USE retail_analytics_v2;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_quality_checks AS
SELECT 'required_null_rows' AS check_name,COUNT(1) AS violations FROM v_raw_normalized r WHERE r.`Date` IS NULL OR r.`Store ID` IS NULL OR r.`Product ID` IS NULL OR r.`Category` IS NULL OR r.`Region` IS NULL OR r.`Weather Condition` IS NULL OR r.`Seasonality` IS NULL OR r.`Demand` IS NULL OR r.`Units Sold` IS NULL OR r.`Price` IS NULL OR r.`Discount` IS NULL OR r.`Competitor Pricing` IS NULL OR r.`Inventory Level` IS NULL OR r.`Promotion` IS NULL OR r.`Stockout Flag` IS NULL OR r.`Epidemic` IS NULL OR r.`Lost Demand` IS NULL
UNION ALL SELECT 'duplicate_keys',COUNT(1) FROM v_duplicate_keys
UNION ALL SELECT 'conflicting_duplicate_keys',COUNT(1) FROM v_duplicate_keys WHERE distinct_variants>1
UNION ALL SELECT 'invalid_identity_or_date',COUNT(1) FROM v_raw_normalized r
 LEFT JOIN dim_store s ON s.`Store ID`=r.`Store ID` LEFT JOIN dim_product p ON p.`Product ID`=r.`Product ID`
 CROSS JOIN snapshot_manifest m WHERE s.`Store ID` IS NULL OR p.`Product ID` IS NULL OR NOT (r.`Region` <=> s.`Region`) OR NOT (r.`Category` <=> p.`Category`) OR r.`Date` NOT BETWEEN m.start_date AND m.end_date
UNION ALL SELECT 'invalid_business_rule',COUNT(1) FROM v_raw_normalized r WHERE
 `Demand`<0 OR `Units Sold`<0 OR `Units Sold`>`Demand` OR `Lost Demand`<>`Demand`-`Units Sold`
 OR `Inventory Level`<0 OR `Stockout Flag` NOT IN (0,1) OR `Stockout Flag`<>(`Inventory Level`=0)
 OR `Promotion` NOT IN (0,1) OR `Epidemic` NOT IN (0,1) OR `Price`<=0 OR `Competitor Pricing`<=0 OR `Discount` NOT BETWEEN 0 AND 1
 OR `Weather Condition` NOT IN ('Sunny','Rainy','Cloudy','Snowy')
 OR `Seasonality`<>CASE WHEN MONTH(`Date`) IN (12,1,2) THEN 'Winter' WHEN MONTH(`Date`) IN (3,4,5) THEN 'Spring' WHEN MONTH(`Date`) IN (6,7,8) THEN 'Summer' ELSE 'Fall' END
 OR (`Promotion`=0 AND (`Campaign Key` IS NOT NULL OR `Campaign Name` IS NOT NULL OR `Campaign Type` IS NOT NULL OR `Discount`<>0))
 OR (`Promotion`=1 AND (`Campaign Key` IS NULL OR `Campaign Key`<=0 OR `Campaign Key`<>FLOOR(`Campaign Key`) OR `Campaign Name` IS NULL OR `Campaign Type` IS NULL OR `Campaign Type` NOT IN ('Successful','Failed')))
UNION ALL SELECT 'weather_store_day_conflicts',COUNT(1) FROM (SELECT `Store ID`,`Date` FROM v_raw_normalized GROUP BY `Store ID`,`Date` HAVING COUNT(DISTINCT `Weather Condition`)<>1) x
UNION ALL SELECT 'campaign_identity_conflicts',COUNT(1) FROM (SELECT `Campaign Key` FROM v_raw_normalized WHERE `Promotion`=1 GROUP BY `Campaign Key` HAVING COUNT(DISTINCT `Campaign Name`)<>1 OR COUNT(DISTINCT `Campaign Type`)<>1) x
UNION ALL SELECT 'campaign_schedule_mismatch',COUNT(1) FROM v_raw_normalized r
 LEFT JOIN dim_campaign c ON r.`Date` BETWEEN c.start_date AND c.end_date
 WHERE (c.`Campaign Key` IS NULL AND r.`Promotion`<>0)
 OR (c.`Campaign Key` IS NOT NULL AND (r.`Promotion`<>1 OR NOT (r.`Campaign Key` <=> c.`Campaign Key`) OR NOT (r.`Campaign Name` <=> c.`Campaign Name`) OR NOT (r.`Campaign Type` <=> c.`Campaign Type`)))
UNION ALL SELECT 'campaign_schedule_overlaps',COUNT(1) FROM dim_campaign a JOIN dim_campaign b ON a.`Campaign Key`<b.`Campaign Key` AND a.start_date<=b.end_date AND b.start_date<=a.end_date
UNION ALL SELECT 'epidemic_window_mismatch' ,COUNT(1) FROM v_raw_normalized WHERE `Epidemic`<>CASE WHEN `Date` BETWEEN '2022-10-01' AND '2022-11-15' OR `Date` BETWEEN '2023-04-01' AND '2023-05-15' THEN 1 ELSE 0 END
UNION ALL SELECT 'calendar_missing_records',COALESCE(SUM(Missing_Record),0) FROM v_series_day
UNION ALL SELECT 'manifest_grid_mismatch',CASE WHEN COUNT(1)=1 AND MAX(expected_rows)=(SELECT COUNT(1) FROM dim_store)*(SELECT COUNT(1) FROM dim_product)*(SELECT COUNT(1) FROM v_calendar) THEN 0 ELSE 1 END FROM snapshot_manifest;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_reconciliation AS
WITH raw_totals AS (SELECT COUNT(1) AS rows_n, SUM(`Demand`) AS demand_n, SUM(`Units Sold`) AS sales_n, SUM(`Lost Demand`) AS lost_n, SUM(`Stockout Flag`) AS stockouts_n, SUM(`Inventory Level`) AS inventory_sum_n, SUM(`Promotion`) AS promotions_n, SUM(`Epidemic`) AS epidemic_rows_n, MIN(`Date`) AS min_date, MAX(`Date`) AS max_date,COUNT(DISTINCT `Date`) AS dates_n FROM retail_raw),
clean_totals AS (SELECT COUNT(1) AS rows_n, SUM(`Demand`) AS demand_n, SUM(`Units Sold`) AS sales_n, SUM(`Lost Demand`) AS lost_n, SUM(`Stockout Flag`) AS stockouts_n, SUM(`Inventory Level`) AS inventory_sum_n, SUM(`Promotion`) AS promotions_n, SUM(`Epidemic`) AS epidemic_rows_n, MIN(`Date`) AS min_date, MAX(`Date`) AS max_date,COUNT(DISTINCT `Date`) AS dates_n FROM v_clean_fact),
baseline_totals AS (SELECT COUNT(1) AS rows_n, SUM(`Demand`) AS demand_n,SUM(`Units Sold`) AS sales_n, SUM(Missing_Record) AS missing_n,MIN(`Date`) AS min_date,MAX(`Date`) AS max_date,COUNT(DISTINCT `Date`) AS dates_n FROM v_forecast_baseline)
SELECT r.rows_n AS raw_rows,c.rows_n AS clean_rows,m.expected_rows AS expected_rows,
 r.demand_n AS raw_demand,c.demand_n AS clean_demand,m.expected_demand AS expected_demand,
 r.sales_n AS raw_sales,c.sales_n AS clean_sales,m.expected_sales AS expected_sales,
 r.lost_n AS raw_lost,c.lost_n AS clean_lost,m.expected_lost AS expected_lost,
 r.stockouts_n AS raw_stockouts,c.stockouts_n AS clean_stockouts,m.expected_stockouts AS expected_stockouts,
 r.inventory_sum_n AS raw_inventory_sum,c.inventory_sum_n AS clean_inventory_sum,m.expected_inventory_sum AS expected_inventory_sum,
 r.promotions_n AS raw_promotions,c.promotions_n AS clean_promotions,m.expected_promotions AS expected_promotions,
 r.epidemic_rows_n AS raw_epidemic_rows,c.epidemic_rows_n AS clean_epidemic_rows,m.expected_epidemic_rows AS expected_epidemic_rows,
 r.min_date AS raw_start,r.max_date AS raw_end,c.min_date AS clean_start,c.max_date AS clean_end,
 m.start_date AS expected_start,m.end_date AS expected_end,r.dates_n AS raw_dates,c.dates_n AS clean_dates,
 b.rows_n AS baseline_rows,b.demand_n AS baseline_demand,b.sales_n AS baseline_sales,b.missing_n AS baseline_missing,
 b.min_date AS baseline_start,b.max_date AS baseline_end,b.dates_n AS baseline_dates,
 CASE WHEN r.rows_n=c.rows_n AND r.rows_n=m.expected_rows AND r.demand_n=c.demand_n AND r.demand_n=m.expected_demand AND r.sales_n=c.sales_n AND r.sales_n=m.expected_sales AND r.lost_n=c.lost_n AND r.lost_n=m.expected_lost AND r.stockouts_n=c.stockouts_n AND r.stockouts_n=m.expected_stockouts AND r.inventory_sum_n=c.inventory_sum_n AND r.inventory_sum_n=m.expected_inventory_sum AND r.promotions_n=c.promotions_n AND r.promotions_n=m.expected_promotions AND r.epidemic_rows_n=c.epidemic_rows_n AND r.epidemic_rows_n=m.expected_epidemic_rows
 AND r.min_date=m.start_date AND c.min_date=m.start_date AND r.max_date=m.end_date AND c.max_date=m.end_date
 AND r.dates_n=DATEDIFF(m.end_date,m.start_date)+1 AND c.dates_n=r.dates_n
 AND b.rows_n=r.rows_n AND b.demand_n=r.demand_n AND b.sales_n=r.sales_n AND b.missing_n=0
 AND b.min_date=r.min_date AND b.max_date=r.max_date AND b.dates_n=r.dates_n THEN 'PASS' ELSE 'FAIL' END AS parity_status
FROM snapshot_manifest m CROSS JOIN raw_totals r CROSS JOIN clean_totals c CROSS JOIN baseline_totals b WHERE m.snapshot_id=1;

DROP PROCEDURE IF EXISTS assert_v2_quality;
DELIMITER $$
CREATE PROCEDURE assert_v2_quality()
BEGIN
 IF EXISTS (SELECT 1 FROM v_quality_checks WHERE violations<>0 OR violations IS NULL)
    OR NOT EXISTS (SELECT 1 FROM v_reconciliation WHERE parity_status='PASS') THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='v2 quality or reconciliation failed; inspect diagnostics; do not export';
 END IF;
END$$
DELIMITER ;
-- Export only after these diagnostics and the hard gate pass. Run on a frozen raw snapshot.
SELECT check_name,violations FROM v_quality_checks ORDER BY check_name;
-- Short appended parity SELECT: raw vs clean vs forecasting grain (full totals also in v_reconciliation).
SELECT raw_rows,clean_rows,baseline_rows,raw_start,raw_end,clean_start,clean_end,baseline_start,baseline_end,
 raw_dates,clean_dates,baseline_dates,raw_demand,clean_demand,baseline_demand,raw_sales,clean_sales,baseline_sales,
 raw_lost,clean_lost,raw_stockouts,clean_stockouts,baseline_missing,parity_status FROM v_reconciliation;
CALL assert_v2_quality();
