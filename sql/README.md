# Retail Analytics v2 — MySQL 8.0+ analytical layer

## Status and scope
This package implements a read-only analytical layer over the original synthetic v2 CSV. It is tailored to the fixed 2022-01-01–2024-03-31 snapshot (5 stores, 20 products, 821 calendar days). The source file is not included or modified. Source SHA-256: `f51a78fb9945b7d348ce0fd633cc5e504ac6ba5778cf314c3d5c24a6b87cb4e3`.

Independent Pandas validation and a portable SQLite adaptation of the analytical SQL were executed against the uploaded data. All 82,100 baseline rows and all 34 columns matched the Pandas reference, as did the core KPI scopes, daily windows, weekly/monthly growth and monthly product ranks. A missing-day and duplicate-variant mutation test passed. Later native MySQL import, 12 quality checks, aggregate reconciliation and full CSV export parity passed. The standalone procedure call, server-side LOAD DATA route and native performance/query-plan validation are not certified. SQLite is a test harness only; MySQL is the intended database.

## Deployment order
1. Run `01_schema.sql` in MySQL Workbench or the mysql CLI. This creates `retail_analytics_v2`, typed raw landing table, expected snapshot manifest and authoritative dimensions. It is non-destructive; use a fresh schema if existing tables are incompatible. The manifest and roster are for this historical snapshot; do not update them to make bad data pass.
2. In `02_load_raw.sql`, replace `/EDIT/ABSOLUTE/PATH/sales_data_v2.csv` with the actual server-side CSV path. Check `SHOW VARIABLES LIKE 'secure_file_priv';` and server FILE permission. This is server-side `LOAD DATA INFILE`, not a client-side path. If server-side loading is unavailable, a DBA may enable `LOCAL INFILE` at both ends and change the statement to `LOAD DATA LOCAL INFILE`; LOCAL may downgrade errors to warnings, so stop on any warning and run all parity checks. Import once into an empty table. The input has LF line endings, a header and blank campaign descriptors. The numeric campaign key is decimal in the landing table to preserve `1.0` without lossy parsing. Keep the original CSV as immutable evidence. Do not use the mysql client's `--force` option; stop on any error/warning. Do not run the raw load concurrently.
3. Run `03_analytical_views.sql` to create all views.
4. Run `04_quality_and_parity.sql`. All checks must show zero violations and `parity_status = PASS`; the stored procedure raises SQLSTATE 45000 if any check fails. The raw and clean totals must agree with the fixed manifest, and the full baseline must agree on date range, rows, demand, sales and missing rows. The gate intentionally rejects even exact duplicates for this immutable snapshot rather than accepting a changed load. The dedup view uses earliest raw_id for deterministic diagnostics; conflicting keys must be investigated, never assumed resolved by the row number.
5. Run `05_analysis_and_export.sql`. It starts a read-only repeatable-read snapshot and gates the analysis. In Workbench, export the forecast SELECT result grid as CSV (all rows, column headers, preserve SQL NULL as blank or NULL; disable result row limit). Use `forecast_baseline_mysql.csv` as the output name. Export the separate clean fact if needed for Power BI or scenario features. Commit after exports. Do not publish exports when a gate fails. In production use a dedicated ingestion role and a read-only analyst role; SQL SECURITY INVOKER views require privileges on their dependencies. Protect raw and manifest from ordinary users; gate checks and export must share a frozen snapshot. For larger data, materialize the validated fact and baseline into versioned tables with composite primary keys, test EXPLAIN ANALYZE, and publish only after QA. This package is a view-based implementation suitable for the current small dataset; native query performance is not benchmarked.

## Analytical views and grain
| View | Grain and purpose |
|---|---|
| v_raw_normalized | Typed landing record; trim categorical labels, preserve structural campaign NULL |
| v_clean_fact | One row per Date × Store ID × Product ID, 20 original columns |
| v_duplicate_keys | Duplicate natural keys and distinct normalized variants |
| v_calendar | One date for every expected day, including entirely absent dates; bounded to 100,000 days |
| v_series_day | Full calendar × store × product; missing observations remain NULL, not zero |
| v_daily_kpi | Portfolio day, same-weekday WoW, prior 7/30-day averages |
| v_weekly_kpi | Monday-start week; true week-over-week growth; incomplete boundary week/gaps suppress totals and growth |
| v_monthly_kpi | Calendar month; true MoM, complete periods only |
| v_core_kpi | Portfolio, product, store, category, region, campaign type and campaign name; dense ranks within each scope |
| v_product_month_rank | Product × complete month; DENSE_RANK on sales and lost units; ties share rank |
| v_forecast_baseline | Store × product × day; history-only features and historical labels |
| v_quality_checks / v_reconciliation | Violation counts and manifest/raw/clean/baseline parity |

Rates and growth are fractions (multiply by 100 for percent). Lost-demand share = sum lost / sum demand. Stockout rate = stockout records / observed rows, not lost-demand share. Fulfilment = sold / demand. `avg_closing_inventory` is average closing stock per source observation, not an inventory balance summed across time. `expected_inventory_sum` is used only as a reconciliation checksum. Growth is NULL when the comparison period is incomplete/missing or denominator zero. A complete date spine means LAG(7) refers to exactly seven calendar days earlier. Rolling windows use the previous N dates excluding today; return NULL unless all N demand observations exist. Missing_Record flags absent rows; Date_Gap_Flag flags missing rows and the first row following a missing date. History_Ready_30D requires a present current row and 30 prior observations. A 30-day warm-up is intentional, not missing source data. A 7-day lag can remain valid even when another day is missing, while rolling history remains invalid. All dimensions are expected even if an entire series is missing.

## Forecasting feature contract
Export all rows (82,100); 79,100 have complete 30-day history, 3,000 are warm-up rows. Use `History_Ready_30D = 1` for model-ready history. Split chronologically before model fitting. For latent demand model: target `Demand`; use identifiers/categories/region/calendar (`Store ID`, `Product ID`, `Category`, `Region`, `Seasonality`, `DayOfWeek`, `Month`, `IsWeekend`) and the eight `demand_` lag/rolling columns only. For sales model: target `Units Sold`, same known calendar/static features and eight `sales_` lag/rolling columns. Explicit feature whitelist, never all numeric columns. Do not use either contemporaneous target as a predictor or gap/readiness/previous-date diagnostics as predictors. Current-day closing inventory, stockout flag, lost demand and realized price/weather/promotion/epidemic are deliberately excluded from the default baseline; attach only explicitly available-at-origin campaign plans, weather forecasts, price plans or other scenarios when constructing future forecasts. `DayOfWeek` is Monday=0, Sunday=6. `Fall` matches v2. Rolling standard deviation is sample std (ddof=1).

This is a historical one-step feature baseline. Actual lag values on a later test date are legitimate only for rolling-origin one-step evaluation when prior actuals are available. For a fixed-origin 60-day forecast, calculate target-specific future lags recursively from predictions or use direct horizon models; never use held-out actuals as future lags. Separate validation/test periods and compare with naive/seasonal baselines. No forecasting model was trained or altered in this phase.

## Independent reference and native acceptance
`reference/forecast_baseline_reference.csv` is the Pandas-derived baseline, NOT a MySQL export. Other reference files contain checked summaries from the portable test. `reference/reference_verification.json` records method, source hash and checks. `baseline_columns.json` specifies exact export order.

From this package directory (Python 3, Pandas, NumPy):

```sh
python verify_reference.py "/path/to/sales_data_v2.csv" --out reference
python verify_reference.py "/path/to/sales_data_v2.csv" --out native_check --mysql-export "/path/to/forecast_baseline_mysql.csv"
```

Second command verifies every exported row and column (natural-key alignment; numeric atol 1e-7, rtol 1e-9), and fails on mismatches. Export with sufficient decimal precision. A passed Python comparison plus native quality-gate output constitutes the acceptance evidence. `portable_sql_test.py` is the optional SQLite-based logic test (requires first reference command, and may take several minutes; SQL date/decimal/stddev functions are adapted, not a native MySQL syntax check). It does not modify the raw CSV.

The original missing v2 generator is not reconstructed by this work. We verify the existing snapshot, not the missing generation process.
