-- Combined script. EDIT the server-side CSV path before use. Run on an empty raw snapshot; stop on warnings/errors.

-- MySQL 8.0+ | Retail demand & inventory v2 | UTF-8
CREATE DATABASE IF NOT EXISTS retail_analytics_v2 CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_cs;
SET SESSION sql_mode = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
SET SESSION div_precision_increment = 8;
USE retail_analytics_v2;

-- Raw landing table: deliberately no natural-key UNIQUE constraint, so duplicates remain auditable.
CREATE TABLE IF NOT EXISTS retail_raw (
  raw_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `Date` DATE NULL,
  `Store ID` VARCHAR(32) NULL,
  `Product ID` VARCHAR(32) NULL,
  `Category` VARCHAR(32) NULL,
  `Region` VARCHAR(32) NULL,
  `Weather Condition` VARCHAR(32) NULL,
  `Seasonality` VARCHAR(16) NULL,
  `Demand` BIGINT NULL,
  `Units Sold` BIGINT NULL,
  `Price` DECIMAL(16,4) NULL,
  `Discount` DECIMAL(12,6) NULL,
  `Competitor Pricing` DECIMAL(16,4) NULL,
  `Inventory Level` BIGINT NULL,
  `Promotion` TINYINT NULL,
  `Campaign Key` DECIMAL(12,3) NULL,
  `Campaign Name` VARCHAR(128) NULL,
  `Campaign Type` VARCHAR(32) NULL,
  `Stockout Flag` TINYINT NULL,
  `Epidemic` TINYINT NULL,
  `Lost Demand` BIGINT NULL,
  KEY ix_raw_grain (`Store ID`, `Product ID`, `Date`)
) ENGINE=InnoDB;

-- Authoritative manifest and roster for THIS fixed v2 snapshot; update only for an approved new batch.
CREATE TABLE IF NOT EXISTS snapshot_manifest (
  snapshot_id TINYINT PRIMARY KEY, start_date DATE NOT NULL, end_date DATE NOT NULL,
  expected_rows BIGINT NOT NULL, expected_demand BIGINT NOT NULL,
  expected_sales BIGINT NOT NULL, expected_lost BIGINT NOT NULL,
  expected_stockouts BIGINT NOT NULL, expected_inventory_sum BIGINT NOT NULL,
  expected_promotions BIGINT NOT NULL, expected_epidemic_rows BIGINT NOT NULL,
  CHECK (snapshot_id = 1), CHECK (end_date >= start_date)
) ENGINE=InnoDB;
INSERT INTO snapshot_manifest VALUES (1,'2022-01-01','2024-03-31',82100,2754670,2717325,37345,525,20918822,3500,9100)
ON DUPLICATE KEY UPDATE snapshot_id = 1;
CREATE TABLE IF NOT EXISTS dim_store (`Store ID` VARCHAR(32) PRIMARY KEY, `Region` VARCHAR(32) NOT NULL) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS dim_product (`Product ID` VARCHAR(32) PRIMARY KEY, `Category` VARCHAR(32) NOT NULL) ENGINE=InnoDB;
INSERT INTO dim_store VALUES ('Store_1','North'),
('Store_2','South'),
('Store_3','East'),
('Store_4','West'),
('Store_5','North') ON DUPLICATE KEY UPDATE `Store ID` = dim_store.`Store ID`;
INSERT INTO dim_product VALUES ('Prod_1','Electronics'),
('Prod_2','Electronics'),
('Prod_3','Electronics'),
('Prod_4','Electronics'),
('Prod_5','Electronics'),
('Prod_6','Groceries'),
('Prod_7','Groceries'),
('Prod_8','Groceries'),
('Prod_9','Groceries'),
('Prod_10','Groceries'),
('Prod_11','Apparel'),
('Prod_12','Apparel'),
('Prod_13','Apparel'),
('Prod_14','Apparel'),
('Prod_15','Apparel'),
('Prod_16','Home'),
('Prod_17','Home'),
('Prod_18','Home'),
('Prod_19','Home'),
('Prod_20','Home') ON DUPLICATE KEY UPDATE `Product ID` = dim_product.`Product ID`;

CREATE TABLE IF NOT EXISTS dim_campaign (
 `Campaign Key` INT PRIMARY KEY, `Campaign Name` VARCHAR(128) NOT NULL,
 `Campaign Type` VARCHAR(32) NOT NULL, start_date DATE NOT NULL, end_date DATE NOT NULL,
 CHECK (start_date <= end_date)
) ENGINE=InnoDB;
INSERT INTO dim_campaign VALUES
 (1,'Spring Refresh','Successful','2022-03-10','2022-03-16'),
 (2,'Summer Sale','Successful','2022-06-15','2022-06-21'),
 (3,'Back To School','Successful','2022-08-15','2022-08-21'),
 (4,'Mega Sale','Failed','2023-10-10','2023-10-16'),
 (5,'Black Friday','Failed','2023-11-24','2023-11-30')
ON DUPLICATE KEY UPDATE `Campaign Key` = dim_campaign.`Campaign Key`;


-- MySQL 8.0+ | Retail demand & inventory v2 | UTF-8
SET SESSION sql_mode = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
SET SESSION div_precision_increment = 8;
USE retail_analytics_v2;

-- Edit absolute server path; use SHOW VARIABLES LIKE 'secure_file_priv'; copy CSV there.
-- Run ONCE on an EMPTY retail_raw table. Do not append a second copy.
-- Server-side INFILE deliberately avoids LOCAL's warning/downgrade behavior.
-- If using LOCAL instead, enable it on both ends, inspect warnings and stop on any warning.
SELECT COUNT(1) AS existing_rows_must_be_zero FROM retail_raw;
-- The following procedure refuses to append into a populated landing table.
DROP PROCEDURE IF EXISTS assert_empty_raw;
DELIMITER $$
CREATE PROCEDURE assert_empty_raw()
BEGIN
  IF EXISTS (SELECT 1 FROM retail_raw LIMIT 1) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Raw table is not empty; use a fresh approved snapshot';
  END IF;
END$$
DELIMITER ;
CALL assert_empty_raw();
LOAD DATA INFILE '/EDIT/ABSOLUTE/PATH/sales_data_v2 (1).csv'
INTO TABLE retail_raw CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 LINES
(@f0, @f1, @f2, @f3, @f4, @f5, @f6, @f7, @f8, @f9, @f10, @f11, @f12, @f13, @f14, @f15, @f16, @f17, @f18, @f19)
SET
  `Date` = NULLIF(@f0,''),
  `Store ID` = NULLIF(@f1,''),
  `Product ID` = NULLIF(@f2,''),
  `Category` = NULLIF(@f3,''),
  `Region` = NULLIF(@f4,''),
  `Weather Condition` = NULLIF(@f5,''),
  `Seasonality` = NULLIF(@f6,''),
  `Demand` = NULLIF(@f7,''),
  `Units Sold` = NULLIF(@f8,''),
  `Price` = NULLIF(@f9,''),
  `Discount` = NULLIF(@f10,''),
  `Competitor Pricing` = NULLIF(@f11,''),
  `Inventory Level` = NULLIF(@f12,''),
  `Promotion` = NULLIF(@f13,''),
  `Campaign Key` = NULLIF(@f14,''),
  `Campaign Name` = NULLIF(@f15,''),
  `Campaign Type` = NULLIF(@f16,''),
  `Stockout Flag` = NULLIF(@f17,''),
  `Epidemic` = NULLIF(@f18,''),
  `Lost Demand` = NULLIF(@f19,'');
SHOW WARNINGS;
-- Stop if any warning or error. Do not run a client with --force.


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


-- MySQL 8.0+ | Retail demand & inventory v2 | UTF-8
SET SESSION sql_mode = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
SET SESSION div_precision_increment = 8;
USE retail_analytics_v2;
-- Use the same frozen snapshot; stop on gate failure. CSV export via MySQL Workbench result grid.
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY;
CALL assert_v2_quality();
SELECT kpi_scope,scope_key,records,demand_units,sold_units,lost_units,stockout_rows,avg_closing_inventory,avg_demand,avg_sales,lost_demand_share,fulfilment_rate,stockout_rate,sales_rank,lost_units_rank FROM v_core_kpi ORDER BY kpi_scope,sales_rank,scope_key;
SELECT period_start,calendar_days,complete_days,period_complete,demand_units,sold_units,lost_units,demand_wow,sales_wow FROM v_weekly_kpi ORDER BY period_start;
SELECT period_start,calendar_days,complete_days,period_complete,demand_units,sold_units,lost_units,demand_mom,sales_mom FROM v_monthly_kpi ORDER BY period_start;
SELECT `Date`,demand_units,sold_units,lost_units,stockout_rate,date_gap_flag,demand_same_weekday_wow,demand_prior_7d_avg,demand_prior_30d_avg FROM v_daily_kpi ORDER BY `Date`;
SELECT month_start,`Product ID`,`Category`,demand_units,sold_units,lost_units,sales_rank,lost_units_rank FROM v_product_month_rank WHERE sales_rank<=5 ORDER BY month_start,sales_rank,`Product ID`;
-- Forecasting export: keep warm-up rows, split chronologically in Python; do not use labels/diagnostics as predictors.
SELECT `Date`, `Store ID`, `Product ID`, `Category`, `Region`, `Seasonality`, `DayOfWeek`, `Month`, `IsWeekend`, `Demand`, `Units Sold`, `Missing_Record`, `Previous_Observed_Date`, `Date_Gap_Flag`, `history_count_7`, `history_count_14`, `history_count_30`, `History_Ready_30D`, `demand_lag_1`, `demand_lag_7`, `demand_lag_14`, `demand_lag_30`, `sales_lag_1`, `sales_lag_7`, `sales_lag_14`, `sales_lag_30`, `demand_roll_mean_7`, `demand_roll_mean_14`, `demand_roll_mean_30`, `sales_roll_mean_7`, `sales_roll_mean_14`, `sales_roll_mean_30`, `demand_roll_std_7`, `sales_roll_std_7` FROM v_forecast_baseline ORDER BY `Store ID`,`Product ID`,`Date`;
-- Optional: export validated historical fact separately for scenario construction / Power BI.
SELECT `Date`, `Store ID`, `Product ID`, `Category`, `Region`, `Weather Condition`, `Seasonality`, `Demand`, `Units Sold`, `Price`, `Discount`, `Competitor Pricing`, `Inventory Level`, `Promotion`, `Campaign Key`, `Campaign Name`, `Campaign Type`, `Stockout Flag`, `Epidemic`, `Lost Demand` FROM v_clean_fact ORDER BY `Store ID`,`Product ID`,`Date`;
-- Final reconciliation, again at end of export session.
SELECT raw_rows,clean_rows,baseline_rows,raw_start,raw_end,raw_demand,clean_demand,baseline_demand,raw_sales,clean_sales,baseline_sales,raw_lost,clean_lost,parity_status FROM v_reconciliation;

COMMIT;
