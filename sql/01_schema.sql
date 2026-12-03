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
