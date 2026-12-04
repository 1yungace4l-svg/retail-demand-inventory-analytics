# Dashboard walkthrough

These are cropped screenshots from the repaired report running in native Power BI Desktop. The crops remove account details and editor chrome; the report figures are not retouched. Some large KPIs are abbreviated by automatic display units. The expected exact values below come from the project evidence.

## 1. Overview

![Overview](../images/overview.png)

Clear all slicers to see 2,754,670 demand, 2,717,325 sales, 37,345 lost units, 98.64% fulfilment and 24,656 ending stock on 31 Mar 2024. Inventory is a snapshot rather than a sum of historical balances. Electronics has the greatest lost demand (11,670 units).

## 2. Campaigns

![Campaigns](../images/campaigns.png)

The three well-stocked campaigns lost no demand. Mega Sale and Black Friday lost 16,210 and 18,401 units, respectively. Combined campaign lost demand was 34,611 (92.68% of all losses). This does not mean demand generation failed.

## 3. Demand outlook

![Demand outlook](../images/demand-outlook.png)

The final 60-day Poisson forecast runs Apr 1–May 30, 2024, origin Mar 31. Baseline is 181,991.92 units; stress is 235,465.66 units under a hypothetical 3.5× May 1–7 event. Select only one scenario. Unfiltered defaults to baseline. Baseline has 6,000 interval rows; stress has 5,300. Native stress interaction passed on both Demand outlook and Inventory.

## 4. Forecast accuracy

![Forecast accuracy](../images/forecast-accuracy.png)

The default model is Poisson; all three test origins yield 18.69% WAPE, 7.01 MAE, 12.34 RMSE, −7.42% bias and 88.10% ordinary interval coverage. Select a specific origin or model to inspect changes. Model comparison must use separate denominator for each model. Event flags are assumed known for scenario-aware historical evaluation.

## 5. Inventory priorities

![Inventory](../images/inventory.png)

Baseline stock 24,656; indicative gap 13,534; 98 below target; 9 lead-time risks. Empirical protection is 86% against 95% target. Store_2/Prod_9 has only 59 units and approximately 1.98 days of supply; investigate inbound stock before issuing any order. The table is a prioritization aid, not an automated purchasing system. Under stress, baseline-only policy measures should be blank; test separately on this page because scenario slicers are page-local.

## Native stress-scenario evidence

![Demand outlook stress](../images/stress-demand-outlook.png)

![Inventory stress](../images/stress-inventory.png)
