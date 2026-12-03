# Retail Demand Forecasting v2

A reproducible **synthetic retail** demand forecasting and inventory decision-support project. This is not real retailer data and not an operational inventory ordering system. It uses the accepted native MySQL forecasting export as its analytical input, joins the original v2 CSV by Date × Store ID × Product ID, and verifies demand lags and target totals before training. The missing original simulator remains a provenance limitation.

## Run locally (Windows / PowerShell)

1. Extract this package into your project folder. Keep `forecast_baseline_mysql.zip` (or its extracted CSV) and `sales_data_v2 (1).csv` in a known location. Input files are not duplicated in this package.
2. In the package folder, create a virtual environment if desired and install the requirements:

```powershell
python -m pip install -r requirements.txt
python run_forecasting_v2.py --baseline "C:/path/forecast_baseline_mysql.zip" --raw "C:/path/sales_data_v2 (1).csv" --out outputs
python verify_and_report.py --baseline "C:/path/forecast_baseline_mysql.zip" --raw "C:/path/sales_data_v2 (1).csv" --out outputs
```

The included `outputs/` already contains the results of a successful run on the actual project files. You do not need to rerun the SQL export. Open `forecasting_v2_walkthrough_executed.ipynb` for the saved analysis, or `forecasting_v2_walkthrough.ipynb` to run the walkthrough. It reads the outputs and includes the reproducible commands. The main Python script performs the actual model fitting; the notebook is a results walkthrough, not a second independent training implementation. Only load joblib files from trusted sources.

## Forecasting contract

- Target: latent `Demand`, not inventory-constrained `Units Sold`. All 100 store-product series are daily, complete, and retain their original identities. The first 30 days are excluded from fitting but retained as history.
- Historical model features: only prior demand lags/rolling statistics, stable identities and known calendar. The Poisson model uses series, category × season, weekday, category × epidemic and a binary promotion term, with a regularized log link. No target-day inventory, realized weather, realized prices, discount, campaign identity, fulfilled sales, stockout or lost-demand predictors. Past target history is available only at the forecast origin.
- Promotion and epidemic flags in historical scenario-aware evaluation are **assumed known** at the origin. The actual flags are extracted from history as a conditional scenario; there are no archived as-of plans/epidemic predictions. The calendar-only LightGBM and four baselines do not consume those flags. The extra no-event counterfactual tests the selected model without event information. Performance is conditional, not a claim of detecting a future epidemic or campaign.
- The final scenario is no promotion/no epidemic. April 1 to May 30, 2024 is the 60 days immediately following the dataset, not a current-date forecast. Future weather and price are not assumed known.

## Chronology and selection

| Stage | Dates / design |
|---|---|
| Initial fitting | Jan–Dec 2022; 33,500 model-ready records |
| Validation | Jan–Apr 2023; two disjoint 60-day origins Dec 31 and Mar 1; 12,000 observations per model |
| Frozen evaluation fit | Refit candidates through Apr 30, 2023 (45,500 eligible observations) |
| Calibration | May–Sep 2023; seven overlapping 60-day origins (Apr 30–Jul 23); separate weekly 12-day protection origins |
| Fixed-origin test | Oct 1, 2023–Mar 28, 2024; origins Sep 30, Nov 29, Jan 28; 18,000 identical records per model |
| One-step diagnostic | Oct 1, 2023–Mar 31, 2024; 18,300 records; actual history through yesterday |
| Event-start backtest | Oct 9 and Nov 23 origins, 7 days each; both stronger campaigns held out |
| Deployment refit | Through Mar 31, 2024 after evaluation; 79,100 eligible observations |

The seven candidates have fixed configurations; winner chosen on validation WAPE, not test WAPE. No test early stopping. This is fixed-parameter rolling-origin evaluation, not continuous expanding-window model retraining. Three 60-day blocks omit March 29–31; the one-step evaluation includes those days. LightGBM recursively feeds its predictions into future features; the Poisson forecast is direct. A mutation test adds 9,999 units to every future actual after an origin and asserts unchanged predictions for both. The naive/seasonal naive fixed-origin baselines are deliberately simple: the Nov 29 origin falls during Black Friday and propagates inflated demand far into December/January, explaining extreme WAPE. Do not compare directly with legacy sales-target WAPE.

## Results

- Validation-selected Poisson: WAPE 15.11%; fixed-origin test WAPE 18.69%, MAE 7.01, RMSE 12.34, R² 0.795, signed bias -7.42%. Ordinary WAPE 15.27%; campaign WAPE 29.35% with -29.24% bias. Scenario-aware LightGBM WAPE 20.80%; calendar-only LightGBM 30.44%.
- Mega Sale 78,669 actual vs 58,008 predicted; Black Friday 85,290 actual vs 58,008 predicted. The binary promotion term cannot distinguish stronger later events. No-event flags give only about 21,310 units per event, showing the importance of known plans. No discount plan history is available as-of; model does not use realized discounts.
- Final ordinary 60-day forecast 181,992 units; 90,888 for April 1–30. A hypothetical 3.5× May 1–7 event adds 53,474 units. A separate learned generic promotion scenario adds approximately 46,141 units. Neither is an actual campaign schedule.
- Signed residual 5th/95th quantiles calibrated by category and horizon band on ordinary observations; ordinary held-out empirical 90% interval coverage 88.10%. Overlapping calibration origins, seasonal drift, and refitting after test mean these are provisional empirical prediction bands, not formal confidence or guaranteed coverage intervals. Event bands are intentionally omitted. Never sum daily interval endpoints as an aggregate prediction interval.

## Inventory decision support

Snapshot at close March 31, 2024, at store × product grain. Five-day lead time (conservative end of the documented 2–5 day range), weekly review (assumed), 12-day protection period, nominal 95th percentile of cumulative ordinary-demand forecast errors pooled by category. Inventory position proxy = on hand + assumed zero inbound − assumed zero backorders. No receipts, open purchase orders, actual lead-time history, case packs, capacity or service costs are available.

```
order_up_to = ceil(sum(next lead + review days' demand) + safety stock)
indicative_order_gap = max(0, order_up_to - inventory_position_proxy)
lead_time_risk = on_hand < forecast demand over lead time
coverage = on_hand / (next 30-day demand / 30)
```

The 95th percentile buffer achieved only 86% test protection (not a simulated inventory service rate). Total illustrative gap 13,534 units, 98 series below target and 9 with lead-time risk; 2 series have no gap. Do not issue orders from these results. `inventory_sensitivity.csv` reports 2/5 day lead times and 95th/99th quantiles. A 5-day lead/99th quantile reached 96.6% pooled coverage with a 15,115-unit gap, but Groceries reached only 93.6%; this is a sensitivity analysis, not a newly validated policy. A new holdout or fresh simulator run is required before choosing a policy based on these comparisons. Review urgent lead-time exposures first: a normal purchase order may arrive too late. Category-pooled residuals are not per-SKU service guarantees. No inventory simulation of actual arrival/ordering events was performed because receipt and pipeline data are absent.

Other exploratory flags: >30-day forecast on hand = excess exposure; at least 2 stockouts in last 30 days = recurrence screen; top decile historical lost units = high contribution; positive 30-day gap = rising demand. These are documented screening heuristics, not financial optima. Product-level inventory is summed over stores, and store-level positive gaps are summed (no assumed inter-store transfers). Coverage has consistent units; never divide average per-store stock by portfolio daily demand. Campaign exposure is incremental demand only; future inventory position unknown.

## Outputs (all CSV unless noted)

| File | Grain / use |
|---|---|
| `model_metrics`, `validation_metrics`, `one_step_metrics` | Model-level performance; WAPE and Bias are decimal fractions |
| `metrics_by_regime`, `metrics_by_category`, `metrics_by_horizon`, `metrics_by_origin` | Test model × diagnostic group |
| `validation_predictions`, `calibration_predictions`, `backtest_predictions` | Forecast origin × model × date × store × product; not one row per date globally |
| `campaign_backtest_metrics`, `campaign_backtest_predictions`, `campaign_scenario_information` | Event stress and information sensitivity |
| `interval_calibration`, `interval_test_coverage`, `selected_test_intervals` | Ordinary prediction interval evidence |
| `forecasts` | 6,000 rows, baseline day × store × product; forecast, lo90, hi90 |
| `forecast_campaign_stress`, `forecast_learned_campaign_scenario` | Alternative 6,000-row scenario tables; do not add to baseline |
| `campaign_planning_exposure` | Store × product, hypothetical campaign week incremental demand |
| `decision_support_store_product`, `decision_support` | 100 store-product and 20 product-level planning snapshots |
| `safety_stock_calibration`, `inventory_protection_backtest`, `inventory_protection_predictions`, `inventory_sensitivity`, `inventory_sensitivity_by_category` | Protection residuals, policy sensitivity and test coverage |
| `feature_importance` | Evaluation-fit LightGBM split gain, not causal effect; trees were not selected |
| `selected_model.joblib` | Final refitted winner; trusted local use only |
| `run_metadata.json`, `forecast_acceptance.json` | Provenance, version, input hash, output invariants, service-level limitation |
| `model_comparison.png`, `backtest_daily.png`, `forecast_scenarios.png` | Portfolio visuals |

## Power BI integration

Join the forecast and decision-support facts to existing Date, Store and Product dimensions, not directly to a fact table. Use baseline and stress scenarios as mutually exclusive filters. Forecast error metrics should be computed as sums of absolute errors divided by sums of actual demand, not averages of WAPE percentages. Historical ending stock is a semi-additive snapshot; do not sum across dates. Show model, horizon, scenario, forecast origin, uncertainty scope, and inventory assumption labels.

## Acceptance scope

The script ran successfully on the supplied native MySQL ZIP and raw CSV; input hashes match the prior MySQL acceptance report. Source keys/targets and all eight demand-lag/rolling features were independently checked. Final forecast shape, nonnegative values, interval ordering, post-origin mutation invariance, and product/store aggregation checks passed. Forecast accuracy and service coverage remain empirical findings rather than guaranteed targets. No native ERP integration, automated ordering or prospective production deployment is claimed.
