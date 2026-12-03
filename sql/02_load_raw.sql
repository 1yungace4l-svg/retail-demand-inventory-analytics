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
