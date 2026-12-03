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
