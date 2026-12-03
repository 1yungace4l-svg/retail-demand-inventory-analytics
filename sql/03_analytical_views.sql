-- MySQL 8.0+ | Retail demand & inventory v2 | UTF-8
SET SESSION sql_mode = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
SET SESSION div_precision_increment = 8;
USE retail_analytics_v2;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_raw_normalized AS
SELECT raw_id, `Date`, NULLIF(TRIM(`Store ID`), '') AS `Store ID`, NULLIF(TRIM(`Product ID`), '') AS `Product ID`, NULLIF(TRIM(`Category`), '') AS `Category`, NULLIF(TRIM(`Region`), '') AS `Region`, NULLIF(TRIM(`Weather Condition`), '') AS `Weather Condition`, NULLIF(TRIM(`Seasonality`), '') AS `Seasonality`, `Demand`, `Units Sold`, `Price`, `Discount`, `Competitor Pricing`, `Inventory Level`, `Promotion`, `Campaign Key`, NULLIF(TRIM(`Campaign Name`), '') AS `Campaign Name`, NULLIF(TRIM(`Campaign Type`), '') AS `Campaign Type`, `Stockout Flag`, `Epidemic`, `Lost Demand` FROM retail_raw;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_clean_fact AS
WITH raw_clean AS (
 SELECT raw_id, `Date`, `Store ID`, `Product ID`, `Category`, `Region`, `Weather Condition`, `Seasonality`, `Demand`, `Units Sold`, `Price`, `Discount`, `Competitor Pricing`, `Inventory Level`, `Promotion`, `Campaign Key`, `Campaign Name`, `Campaign Type`, `Stockout Flag`, `Epidemic`, `Lost Demand` FROM v_raw_normalized
), deduplicated AS (
 SELECT raw_id, `Date`, `Store ID`, `Product ID`, `Category`, `Region`, `Weather Condition`, `Seasonality`, `Demand`, `Units Sold`, `Price`, `Discount`, `Competitor Pricing`, `Inventory Level`, `Promotion`, `Campaign Key`, `Campaign Name`, `Campaign Type`, `Stockout Flag`, `Epidemic`, `Lost Demand`, ROW_NUMBER() OVER (PARTITION BY `Date`,`Store ID`,`Product ID` ORDER BY raw_id) AS rn
 FROM raw_clean
)
SELECT `Date`, `Store ID`, `Product ID`, `Category`, `Region`, `Weather Condition`, `Seasonality`, `Demand`, `Units Sold`, `Price`, `Discount`, `Competitor Pricing`, `Inventory Level`, `Promotion`, `Campaign Key`, `Campaign Name`, `Campaign Type`, `Stockout Flag`, `Epidemic`, `Lost Demand` FROM deduplicated WHERE rn = 1;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_duplicate_keys AS
WITH variants AS (
 SELECT `Date`, `Store ID`, `Product ID`, `Category`, `Region`, `Weather Condition`, `Seasonality`, `Demand`, `Units Sold`, `Price`, `Discount`, `Competitor Pricing`, `Inventory Level`, `Promotion`, `Campaign Key`, `Campaign Name`, `Campaign Type`, `Stockout Flag`, `Epidemic`, `Lost Demand`, COUNT(1) AS copies
 FROM v_raw_normalized GROUP BY `Date`, `Store ID`, `Product ID`, `Category`, `Region`, `Weather Condition`, `Seasonality`, `Demand`, `Units Sold`, `Price`, `Discount`, `Competitor Pricing`, `Inventory Level`, `Promotion`, `Campaign Key`, `Campaign Name`, `Campaign Type`, `Stockout Flag`, `Epidemic`, `Lost Demand`
)
SELECT `Date`,`Store ID`,`Product ID`,SUM(copies) AS raw_rows,COUNT(1) AS distinct_variants
FROM variants GROUP BY `Date`,`Store ID`,`Product ID` HAVING SUM(copies)>1;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_calendar AS
WITH digits AS (SELECT 0 AS n UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9),
 offsets AS (SELECT a.n+10*b.n+100*c.n+1000*d.n+10000*e.n AS n FROM digits a CROSS JOIN digits b CROSS JOIN digits c CROSS JOIN digits d CROSS JOIN digits e)
SELECT DATE_ADD(m.start_date, INTERVAL o.n DAY) AS `Date`
FROM snapshot_manifest m JOIN offsets o ON o.n <= DATEDIFF(m.end_date,m.start_date) WHERE m.snapshot_id=1;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_series_day AS
WITH grain_aggregation AS (
 SELECT `Date`,`Store ID`,`Product ID`,COUNT(1) AS observed_rows,
 SUM(`Demand`) AS `Demand`,SUM(`Units Sold`) AS `Units Sold`,SUM(`Lost Demand`) AS `Lost Demand`,
 SUM(`Stockout Flag`) AS `Stockout Flag`,SUM(`Inventory Level`) AS `Inventory Level`
 FROM v_clean_fact GROUP BY `Date`,`Store ID`,`Product ID`
), calendar_grid AS (
 SELECT c.`Date`,s.`Store ID`,p.`Product ID`,p.`Category`,s.`Region`
 FROM v_calendar c CROSS JOIN dim_store s CROSS JOIN dim_product p
)
SELECT g.`Date`,g.`Store ID`,g.`Product ID`,g.`Category`,g.`Region`,
 CASE WHEN f.observed_rows IS NULL THEN 1 ELSE 0 END AS Missing_Record,
 f.`Demand`,f.`Units Sold`,f.`Lost Demand`,f.`Stockout Flag`,f.`Inventory Level`
FROM calendar_grid g LEFT JOIN grain_aggregation f ON f.`Date`=g.`Date` AND f.`Store ID`=g.`Store ID` AND f.`Product ID`=g.`Product ID`;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_forecast_baseline AS
WITH window_calculations AS (
 SELECT `Date`,`Store ID`,`Product ID`,`Category`,`Region`,Missing_Record,`Demand`,`Units Sold`,
 MAX(CASE WHEN Missing_Record=0 THEN `Date` END) OVER (PARTITION BY `Store ID`,`Product ID` ORDER BY `Date` ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS Previous_Observed_Date,
 LAG(Missing_Record,1) OVER w AS previous_missing,
 LAG(`Demand`,1) OVER w AS demand_lag_1,
 LAG(`Demand`,7) OVER w AS demand_lag_7,
 LAG(`Demand`,14) OVER w AS demand_lag_14,
 LAG(`Demand`,30) OVER w AS demand_lag_30,
 LAG(`Units Sold`,1) OVER w AS sales_lag_1,
 LAG(`Units Sold`,7) OVER w AS sales_lag_7,
 LAG(`Units Sold`,14) OVER w AS sales_lag_14,
 LAG(`Units Sold`,30) OVER w AS sales_lag_30,
 COUNT(`Demand`) OVER w7 AS history_count_7,
 COUNT(`Demand`) OVER w14 AS history_count_14,
 COUNT(`Demand`) OVER w30 AS history_count_30,
 AVG(CAST(`Demand` AS DECIMAL(24,8))) OVER w7 AS demand_mean_7_raw,
 AVG(CAST(`Demand` AS DECIMAL(24,8))) OVER w14 AS demand_mean_14_raw,
 AVG(CAST(`Demand` AS DECIMAL(24,8))) OVER w30 AS demand_mean_30_raw,
 AVG(CAST(`Units Sold` AS DECIMAL(24,8))) OVER w7 AS sales_mean_7_raw,
 AVG(CAST(`Units Sold` AS DECIMAL(24,8))) OVER w14 AS sales_mean_14_raw,
 AVG(CAST(`Units Sold` AS DECIMAL(24,8))) OVER w30 AS sales_mean_30_raw,
 STDDEV_SAMP(`Demand`) OVER w7 AS demand_std_7_raw,
 STDDEV_SAMP(`Units Sold`) OVER w7 AS sales_std_7_raw
 FROM v_series_day
 WINDOW w AS (PARTITION BY `Store ID`,`Product ID` ORDER BY `Date`),
 w7 AS (PARTITION BY `Store ID`,`Product ID` ORDER BY `Date` ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING), w14 AS (PARTITION BY `Store ID`,`Product ID` ORDER BY `Date` ROWS BETWEEN 14 PRECEDING AND 1 PRECEDING), w30 AS (PARTITION BY `Store ID`,`Product ID` ORDER BY `Date` ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING)
)
SELECT `Date`,`Store ID`,`Product ID`,`Category`,`Region`,
 CASE WHEN MONTH(`Date`) IN (12,1,2) THEN 'Winter' WHEN MONTH(`Date`) IN (3,4,5) THEN 'Spring' WHEN MONTH(`Date`) IN (6,7,8) THEN 'Summer' ELSE 'Fall' END AS `Seasonality`,
 WEEKDAY(`Date`) AS DayOfWeek,MONTH(`Date`) AS `Month`,CASE WHEN WEEKDAY(`Date`)>=5 THEN 1 ELSE 0 END AS IsWeekend,
 `Demand`,`Units Sold`,Missing_Record,Previous_Observed_Date,
 CASE WHEN Missing_Record=1 OR previous_missing=1 THEN 1 ELSE 0 END AS Date_Gap_Flag,
 history_count_7,history_count_14,history_count_30,
 CASE WHEN Missing_Record=0 AND history_count_30=30 THEN 1 ELSE 0 END AS History_Ready_30D,
 demand_lag_1,
 demand_lag_7,
 demand_lag_14,
 demand_lag_30,
 sales_lag_1,
 sales_lag_7,
 sales_lag_14,
 sales_lag_30,
 CASE WHEN history_count_7=7 THEN demand_mean_7_raw END AS demand_roll_mean_7,
 CASE WHEN history_count_14=14 THEN demand_mean_14_raw END AS demand_roll_mean_14,
 CASE WHEN history_count_30=30 THEN demand_mean_30_raw END AS demand_roll_mean_30,
 CASE WHEN history_count_7=7 THEN sales_mean_7_raw END AS sales_roll_mean_7,
 CASE WHEN history_count_14=14 THEN sales_mean_14_raw END AS sales_roll_mean_14,
 CASE WHEN history_count_30=30 THEN sales_mean_30_raw END AS sales_roll_mean_30,
 CASE WHEN history_count_7=7 THEN demand_std_7_raw END AS demand_roll_std_7,
 CASE WHEN history_count_7=7 THEN sales_std_7_raw END AS sales_roll_std_7
FROM window_calculations;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_daily_kpi AS
WITH grain_aggregation AS (
 SELECT `Date`,COUNT(1) AS expected_rows,SUM(Missing_Record) AS missing_rows,
 SUM(`Demand`) AS observed_demand,SUM(`Units Sold`) AS observed_sales,SUM(`Lost Demand`) AS observed_lost,
 SUM(`Stockout Flag`) AS stockout_rows,SUM(`Inventory Level`) AS closing_inventory
 FROM v_series_day GROUP BY `Date`
), complete_days AS (
 SELECT `Date`,expected_rows,missing_rows,stockout_rows,closing_inventory,
 CASE WHEN missing_rows=0 THEN observed_demand END AS demand_units,
 CASE WHEN missing_rows=0 THEN observed_sales END AS sold_units,
 CASE WHEN missing_rows=0 THEN observed_lost END AS lost_units
 FROM grain_aggregation
), window_calculations AS (
 SELECT `Date`,expected_rows,missing_rows,stockout_rows,closing_inventory,demand_units,sold_units,lost_units,
 LAG(demand_units,7) OVER (ORDER BY `Date`) AS prior_week_demand,
 LAG(sold_units,7) OVER (ORDER BY `Date`) AS prior_week_sales,
 COUNT(demand_units) OVER w7 AS n7,COUNT(demand_units) OVER w30 AS n30,
 AVG(CAST(demand_units AS DECIMAL(24,8))) OVER w7 AS demand_7,AVG(CAST(demand_units AS DECIMAL(24,8))) OVER w30 AS demand_30,
 AVG(CAST(sold_units AS DECIMAL(24,8))) OVER w7 AS sales_7,AVG(CAST(sold_units AS DECIMAL(24,8))) OVER w30 AS sales_30
 FROM complete_days
 WINDOW w7 AS (ORDER BY `Date` ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING),
 w30 AS (ORDER BY `Date` ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING)
)
SELECT `Date`,expected_rows,missing_rows,CASE WHEN missing_rows>0 THEN 1 ELSE 0 END AS date_gap_flag,
 demand_units,sold_units,lost_units,CASE WHEN missing_rows=0 THEN stockout_rows END AS stockout_rows,
 CASE WHEN missing_rows=0 THEN closing_inventory END AS closing_inventory_units,
 CAST(sold_units AS DECIMAL(24,8))/NULLIF(demand_units,0) AS fulfilment_rate,CAST(lost_units AS DECIMAL(24,8))/NULLIF(demand_units,0) AS lost_demand_share,
 CASE WHEN missing_rows=0 THEN CAST(stockout_rows AS DECIMAL(24,8))/NULLIF(expected_rows,0) END AS stockout_rate,
 CAST((demand_units-prior_week_demand) AS DECIMAL(24,8))/NULLIF(prior_week_demand,0) AS demand_same_weekday_wow,
 CAST((sold_units-prior_week_sales) AS DECIMAL(24,8))/NULLIF(prior_week_sales,0) AS sales_same_weekday_wow,
 CASE WHEN n7=7 THEN demand_7 END AS demand_prior_7d_avg,CASE WHEN n30=30 THEN demand_30 END AS demand_prior_30d_avg,
 CASE WHEN n7=7 THEN sales_7 END AS sales_prior_7d_avg,CASE WHEN n30=30 THEN sales_30 END AS sales_prior_30d_avg
FROM window_calculations;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_weekly_kpi AS
WITH grain_aggregation AS (
 SELECT DATE_SUB(`Date`, INTERVAL WEEKDAY(`Date`) DAY) AS period_start,COUNT(1) AS calendar_days, SUM(CASE WHEN missing_rows=0 THEN 1 ELSE 0 END) AS complete_days,
 SUM(demand_units) AS demand_total,SUM(sold_units) AS sales_total,SUM(lost_units) AS lost_total,
 SUM(stockout_rows) AS stockout_total,SUM(expected_rows) AS expected_rows
 FROM v_daily_kpi GROUP BY DATE_SUB(`Date`, INTERVAL WEEKDAY(`Date`) DAY)
), period_validation AS (
 SELECT period_start,calendar_days,complete_days,expected_rows,demand_total,sales_total,lost_total,stockout_total,
 CASE WHEN complete_days=7 THEN 1 ELSE 0 END AS period_complete FROM grain_aggregation
), window_calculations AS (
 SELECT period_start,calendar_days,complete_days,expected_rows,demand_total,sales_total,lost_total,stockout_total,period_complete,
 LAG(period_start) OVER (ORDER BY period_start) AS previous_period,
 LAG(CASE WHEN period_complete=1 THEN demand_total END) OVER (ORDER BY period_start) AS prior_demand,
 LAG(CASE WHEN period_complete=1 THEN sales_total END) OVER (ORDER BY period_start) AS prior_sales
 FROM period_validation
)
SELECT period_start,calendar_days,complete_days,period_complete,expected_rows,
 CASE WHEN period_complete=1 THEN demand_total END AS demand_units,
 CASE WHEN period_complete=1 THEN sales_total END AS sold_units,
 CASE WHEN period_complete=1 THEN lost_total END AS lost_units,
 CASE WHEN period_complete=1 THEN stockout_total END AS stockout_rows,
 CASE WHEN period_complete=1 THEN CAST(lost_total AS DECIMAL(24,8))/NULLIF(demand_total,0) END AS lost_demand_share,
 CASE WHEN period_complete=1 THEN CAST(sales_total AS DECIMAL(24,8))/NULLIF(demand_total,0) END AS fulfilment_rate,
 CASE WHEN period_complete=1 THEN CAST(stockout_total AS DECIMAL(24,8))/NULLIF(expected_rows,0) END AS stockout_rate,
 CASE WHEN period_complete=1 AND previous_period=DATE_SUB(period_start,INTERVAL 7 DAY) THEN CAST((demand_total-prior_demand) AS DECIMAL(24,8))/NULLIF(prior_demand,0) END AS demand_wow,
 CASE WHEN period_complete=1 AND previous_period=DATE_SUB(period_start,INTERVAL 7 DAY) THEN CAST((sales_total-prior_sales) AS DECIMAL(24,8))/NULLIF(prior_sales,0) END AS sales_wow
FROM window_calculations;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_monthly_kpi AS
WITH grain_aggregation AS (
 SELECT CAST(DATE_FORMAT(`Date`,'%Y-%m-01') AS DATE) AS period_start,COUNT(1) AS calendar_days, SUM(CASE WHEN missing_rows=0 THEN 1 ELSE 0 END) AS complete_days,
 SUM(demand_units) AS demand_total,SUM(sold_units) AS sales_total,SUM(lost_units) AS lost_total,
 SUM(stockout_rows) AS stockout_total,SUM(expected_rows) AS expected_rows
 FROM v_daily_kpi GROUP BY CAST(DATE_FORMAT(`Date`,'%Y-%m-01') AS DATE)
), period_validation AS (
 SELECT period_start,calendar_days,complete_days,expected_rows,demand_total,sales_total,lost_total,stockout_total,
 CASE WHEN complete_days=DAY(LAST_DAY(period_start)) THEN 1 ELSE 0 END AS period_complete FROM grain_aggregation
), window_calculations AS (
 SELECT period_start,calendar_days,complete_days,expected_rows,demand_total,sales_total,lost_total,stockout_total,period_complete,
 LAG(period_start) OVER (ORDER BY period_start) AS previous_period,
 LAG(CASE WHEN period_complete=1 THEN demand_total END) OVER (ORDER BY period_start) AS prior_demand,
 LAG(CASE WHEN period_complete=1 THEN sales_total END) OVER (ORDER BY period_start) AS prior_sales
 FROM period_validation
)
SELECT period_start,calendar_days,complete_days,period_complete,expected_rows,
 CASE WHEN period_complete=1 THEN demand_total END AS demand_units,
 CASE WHEN period_complete=1 THEN sales_total END AS sold_units,
 CASE WHEN period_complete=1 THEN lost_total END AS lost_units,
 CASE WHEN period_complete=1 THEN stockout_total END AS stockout_rows,
 CASE WHEN period_complete=1 THEN CAST(lost_total AS DECIMAL(24,8))/NULLIF(demand_total,0) END AS lost_demand_share,
 CASE WHEN period_complete=1 THEN CAST(sales_total AS DECIMAL(24,8))/NULLIF(demand_total,0) END AS fulfilment_rate,
 CASE WHEN period_complete=1 THEN CAST(stockout_total AS DECIMAL(24,8))/NULLIF(expected_rows,0) END AS stockout_rate,
 CASE WHEN period_complete=1 AND previous_period=DATE_SUB(period_start,INTERVAL 1 MONTH) THEN CAST((demand_total-prior_demand) AS DECIMAL(24,8))/NULLIF(prior_demand,0) END AS demand_mom,
 CASE WHEN period_complete=1 AND previous_period=DATE_SUB(period_start,INTERVAL 1 MONTH) THEN CAST((sales_total-prior_sales) AS DECIMAL(24,8))/NULLIF(prior_sales,0) END AS sales_mom
FROM window_calculations;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_core_kpi AS
WITH grain_aggregation AS (
 SELECT 'Portfolio' AS kpi_scope,'ALL' AS scope_key,COUNT(1) AS records,SUM(`Demand`) AS demand_units,SUM(`Units Sold`) AS sold_units,SUM(`Lost Demand`) AS lost_units,SUM(`Stockout Flag`) AS stockout_rows,AVG(`Inventory Level`) AS avg_closing_inventory FROM v_clean_fact
 UNION ALL
 SELECT 'Product' AS kpi_scope,`Product ID` AS scope_key,COUNT(1) AS records,SUM(`Demand`) AS demand_units,SUM(`Units Sold`) AS sold_units,SUM(`Lost Demand`) AS lost_units,SUM(`Stockout Flag`) AS stockout_rows,AVG(`Inventory Level`) AS avg_closing_inventory FROM v_clean_fact GROUP BY `Product ID`
 UNION ALL
 SELECT 'Store' AS kpi_scope,`Store ID` AS scope_key,COUNT(1) AS records,SUM(`Demand`) AS demand_units,SUM(`Units Sold`) AS sold_units,SUM(`Lost Demand`) AS lost_units,SUM(`Stockout Flag`) AS stockout_rows,AVG(`Inventory Level`) AS avg_closing_inventory FROM v_clean_fact GROUP BY `Store ID`
 UNION ALL
 SELECT 'Category' AS kpi_scope,`Category` AS scope_key,COUNT(1) AS records,SUM(`Demand`) AS demand_units,SUM(`Units Sold`) AS sold_units,SUM(`Lost Demand`) AS lost_units,SUM(`Stockout Flag`) AS stockout_rows,AVG(`Inventory Level`) AS avg_closing_inventory FROM v_clean_fact GROUP BY `Category`
 UNION ALL
 SELECT 'Region' AS kpi_scope,`Region` AS scope_key,COUNT(1) AS records,SUM(`Demand`) AS demand_units,SUM(`Units Sold`) AS sold_units,SUM(`Lost Demand`) AS lost_units,SUM(`Stockout Flag`) AS stockout_rows,AVG(`Inventory Level`) AS avg_closing_inventory FROM v_clean_fact GROUP BY `Region`
 UNION ALL
 SELECT 'Campaign Group' AS kpi_scope,COALESCE(`Campaign Type`,'No Campaign') AS scope_key,COUNT(1) AS records,SUM(`Demand`) AS demand_units,SUM(`Units Sold`) AS sold_units,SUM(`Lost Demand`) AS lost_units,SUM(`Stockout Flag`) AS stockout_rows,AVG(`Inventory Level`) AS avg_closing_inventory FROM v_clean_fact GROUP BY COALESCE(`Campaign Type`,'No Campaign')
 UNION ALL
 SELECT 'Campaign' AS kpi_scope,COALESCE(`Campaign Name`,'No Campaign') AS scope_key,COUNT(1) AS records,SUM(`Demand`) AS demand_units,SUM(`Units Sold`) AS sold_units,SUM(`Lost Demand`) AS lost_units,SUM(`Stockout Flag`) AS stockout_rows,AVG(`Inventory Level`) AS avg_closing_inventory FROM v_clean_fact GROUP BY COALESCE(`Campaign Name`,'No Campaign')
), window_calculations AS (
 SELECT kpi_scope,scope_key,records,demand_units,sold_units,lost_units,stockout_rows,avg_closing_inventory,
 DENSE_RANK() OVER (PARTITION BY kpi_scope ORDER BY sold_units DESC) AS sales_rank,
 DENSE_RANK() OVER (PARTITION BY kpi_scope ORDER BY lost_units DESC) AS lost_units_rank
 FROM grain_aggregation
)
SELECT kpi_scope,scope_key,records,demand_units,sold_units,lost_units,stockout_rows,avg_closing_inventory,
 CAST(demand_units AS DECIMAL(24,8))/NULLIF(records,0) AS avg_demand,CAST(sold_units AS DECIMAL(24,8))/NULLIF(records,0) AS avg_sales,
 CAST(lost_units AS DECIMAL(24,8))/NULLIF(demand_units,0) AS lost_demand_share,CAST(sold_units AS DECIMAL(24,8))/NULLIF(demand_units,0) AS fulfilment_rate,
 CAST(stockout_rows AS DECIMAL(24,8))/NULLIF(records,0) AS stockout_rate,sales_rank,lost_units_rank
FROM window_calculations;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW v_product_month_rank AS
WITH grain_aggregation AS (
 SELECT CAST(DATE_FORMAT(`Date`,'%Y-%m-01') AS DATE) AS month_start,`Product ID`,`Category`,
 COUNT(1) AS expected_rows,SUM(Missing_Record) AS missing_rows,SUM(`Demand`) AS demand_units,SUM(`Units Sold`) AS sold_units,SUM(`Lost Demand`) AS lost_units
 FROM v_series_day GROUP BY CAST(DATE_FORMAT(`Date`,'%Y-%m-01') AS DATE),`Product ID`,`Category`
), complete_months AS (
 SELECT g.month_start,g.`Product ID`,g.`Category`,g.expected_rows,g.missing_rows,g.demand_units,g.sold_units,g.lost_units
 FROM grain_aggregation g JOIN v_monthly_kpi m ON g.month_start=m.period_start AND m.period_complete=1
), window_calculations AS (
 SELECT month_start,`Product ID`,`Category`,expected_rows,missing_rows,demand_units,sold_units,lost_units,
 DENSE_RANK() OVER (PARTITION BY month_start ORDER BY sold_units DESC) AS sales_rank,
 DENSE_RANK() OVER (PARTITION BY month_start ORDER BY lost_units DESC) AS lost_units_rank
 FROM complete_months
)
SELECT month_start,`Product ID`,`Category`,expected_rows,missing_rows,demand_units,sold_units,lost_units,
 CAST(lost_units AS DECIMAL(24,8))/NULLIF(demand_units,0) AS lost_demand_share,sales_rank,lost_units_rank FROM window_calculations;
