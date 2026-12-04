# Technical methodology and reproducibility

## 1. Data provenance

The original `sales_data_v2 (1).csv` contains 821 consecutive days (2022-01-01 to 2024-03-31), five stores, twenty products and 100 store-product series. The natural key is Date × Store ID × Product ID. No duplicate or missing keys were found. Category is fixed per product, region per store, and weather per store-day. Non-campaign campaign fields are structurally null. The original generator is missing; reported simulator effects are documented design assumptions, not source-code-certified ground truth. Do not use `project trial 1.py` to regenerate v2.

## 2. Statistical EDA

Run the v2 EDA notebooks, followed by the epidemic audit and advanced EDA notebooks. Global IQR screening flagged 3,407 demand observations, of which 2,899 were promotional. Z-score screening flagged 1,869. Contextual IQR screening among ordinary records flagged 816 of 69,500. These are review flags; no valid campaign spikes were deleted. The paired weekend comparison uses 92 complete ordinary Monday–Sunday weeks, not 82,100 independently treated rows. Mean weekday demand was 28.34, weekend demand 36.43; difference 8.10 units (95% t-based interval 7.99–8.20), uplift 28.57%. All category tests remained significant after Holm adjustment. The test assumes approximately independent weekly differences; the result is not a real-market causal estimate. Season and weather comparisons are descriptive; matched campaign estimates are retrospective, not randomized causal estimates.

The epidemic audit compares matched non-promotional references and category-specific Poisson regression with calendar/entity/weather controls. Reported design multipliers (Apparel .75, Electronics .90, Groceries 1.30, Home 1.05) are historical documentation, not independently recovered source code. Avoid claiming exact simulator reproduction. Execute the audit notebook on the preserved raw dataset to regenerate the comparison table.

## 3. MySQL 8.0 analytical layer

The SQL module is supplied in `sql/`. Use the original module ordering: 01_schema, 02_load_raw, 03_analytical_views, 04_quality_and_parity, 05_analysis_and_export. For an existing accepted database do not rerun the loader. On a fresh empty database, set the real CSV path allowed by `secure_file_priv`, or import to a staging table and transfer with explicit column selection. Keep campaign NULLs. Enforce `ONLY_FULL_GROUP_BY` and strict modes. Check warnings and raw totals.

Raw cleaning → deterministic deduplication → calendar spine → grain aggregation → window calculations → explicit projections. Retain missing calendar rows as NULL and require full history windows. `ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING` excludes the current target. `LAG` growth requires contiguous complete periods; rankings use `DENSE_RANK` for ties. `NULLIF` protects denominators. The twelve quality checks returned zero violations on native MySQL. Native aggregate reconciliation returned PASS; feature readiness was 79,100 rows, with 3,000 warm-up rows. The separate stored procedure call was not directly evidenced, but the actual exported baseline passed independent full-column comparison. Native reconciliation initially exceeded the client timeout; it subsequently returned successfully. Performance tuning remains useful.

Disable Workbench's 1,000-row limit, run the exact 34-column export from module 05, save `forecast_baseline_mysql.csv` and validate with:

```bash
python verify_reference.py "../data/raw/sales_data_v2.csv" --out native_check --mysql-export "path/to/forecast_baseline_mysql.csv"
```

Acceptance: 82,100 rows, 34 columns, 2,791,400 cells, zero mismatches outside rtol 1e-9 and atol 1e-7. See the preserved acceptance JSON in `../evidence/`.

## 4. Forecasting design

The forecasting module is supplied in `forecasting/`. From that directory run:

```bash
python -m pip install -r requirements.txt
python run_forecasting_v2.py --baseline "../data/processed/forecast_baseline_mysql.csv" --raw "../data/raw/sales_data_v2.csv" --out outputs
python verify_and_report.py --baseline "../data/processed/forecast_baseline_mysql.csv" --raw "../data/raw/sales_data_v2.csv" --out outputs
```

The main script fits the models; the executed notebook walks through saved results. Use trusted local model files only.

| Phase | Dates / evaluation |
|---|---|
| Initial train | Jan–Dec 2022 (33,500 eligible rows) |
| Validation | Jan–Apr 2023, two 60-day origins |
| Frozen model refit | Through Apr 30, 2023 |
| Calibration | May–Sep 2023, overlapping origins |
| Fixed-origin test | Oct 1, 2023–Mar 28, 2024, three disjoint 60-day windows |
| One-step diagnostic | Oct 1, 2023–Mar 31, 2024 |
| Final refit | Through Mar 31, 2024 (79,100 eligible rows) |
| Future scenario | Apr 1–May 30, 2024 |

Selection uses validation WAPE. Final test targets are not used for tuning. Demand is the target, not sales; current closing stock, lost demand, realized weather/prices and stockout flags are excluded. Historical LightGBM lags and rolling means are prior-day only, and future lags are recursively fed with predictions. Poisson uses a regularized log link with series, category-season, weekday, binary promotion and category-epidemic terms. It forecasts directly. Historical event flags are conditional scenario assumptions, not verified as-of operational data. Mutating post-origin actual targets by 9,999 units left forecasts unchanged in the two tested model paths. Naive baselines are especially weak because the Nov 29 origin falls during Black Friday.

Selected Poisson: validation WAPE 15.11%, held-out WAPE 18.69%, MAE 7.01, RMSE 12.34, R² .795, signed bias −7.42%. Ordinary WAPE 15.27%; campaign WAPE 29.35%. Mega Sale and Black Friday each forecast approximately 58,008 units vs actual 78,669 and 85,290. This shows the binary event indicator cannot fully characterize promotional strength.

## 5. Uncertainty and inventory policy

Ordinary signed residuals are calibrated by category and horizon band (5th and 95th percentiles). Observed held-out coverage is 88.10%, not the 90% nominal target. Calibration overlaps and distribution shift limit interpretation; do not sum individual bounds as portfolio intervals. Event days have no bands.

Inventory is evaluated at store-product grain on Mar 31, 2024. Use five-day lead time and seven-day review period (assumed), so protection is 12 days. Add a category-pooled empirical cumulative error buffer to expected protection-period demand, round target up, and subtract on-hand plus assumed zero inbound minus assumed zero backorders. Clamp gap at zero. Total indicative gap is 13,534 units, 98 series below target, 9 lead-time risks. Empirical protection is 86%; this measures cumulative demand coverage, not actual realized service or fill rate. A 99th-percentile sensitivity at five-day lead time achieved 96.6% pooled coverage but only 93.6% for Groceries; it requires new independent validation before policy adoption. Receipts, actual lead times, open orders, backorders, case packs, costs and capacity are missing.

## 6. Power BI

From a separate copy of `powerbi/`, preserve the original, update `DataFolder` if necessary using the included instructions, open `Retail.pbip` and refresh. Source data is frozen CSV snapshots, not a live SQL connection. Five facts share Date, Store, Product with 15 active single-direction relationships. Scenario and Metrics are disconnected. Forecast target date is not forecast origin. Evaluate each model separately. Use `DIVIDE(SUM(abs error), SUM(actual))`, not average of precomputed WAPE. Ending stock selects the last observed date in the current date context. Stress does not inherit baseline inventory recommendations. Use `native_acceptance.dax` block by block and compare with evidence JSON; see release checklist. Save a PBIX if desired. Do not claim scheduled refresh, security, production deployment or prospective service guarantees.


Native MySQL export parity passed across 82,100 rows and 34 columns. Forecast execution and leakage mutation checks passed. All 13 defined native Power BI acceptance checks passed in the original working project, including historical reconciliation, semi-additive stock, high-precision weighted WAPE, scenario isolation, report-level stress interactions and inspection of all 15 active single-direction relationships. A fresh-clone Power BI refresh and full Git history/privacy review remain outstanding. The original v2 generator is unavailable; the supplied original CSV is immutable. Ordinary prediction coverage was 88.10% versus nominal 90%, and inventory protection was 86% versus a 95% target. This is a frozen-snapshot synthetic portfolio, not an operational deployment or realized financial impact claim.
