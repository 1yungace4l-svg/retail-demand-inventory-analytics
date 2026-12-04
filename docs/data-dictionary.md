# Data dictionary and measure contract

## Original v2 fact — 20 columns

Grain: one row per date, store, product. Required fields except the three campaign attributes outside campaigns. Monetary currency was not specified in the synthetic source; do not label it INR/USD without evidence.

| Column | Type | Definition |
|---|---|---|
| Date | date | Daily observation |
| Store ID | text | Stable store identifier |
| Product ID | text | Stable product identifier |
| Category | text | Stable product category |
| Region | text | Stable store region |
| Weather Condition | text | Store-day weather |
| Seasonality | text | Winter, Spring, Summer or Fall |
| Demand | integer | Latent customer units requested |
| Units Sold | integer | Fulfilled units, at most demand |
| Price | decimal | Simulated listed unit price |
| Discount | decimal | Discount fraction |
| Competitor Pricing | decimal | Simulated competitor price |
| Inventory Level | integer | Closing on-hand stock, nonnegative |
| Promotion | binary | Campaign active flag |
| Campaign Key | nullable numeric identifier | Campaign identifier |
| Campaign Name | nullable text | Campaign name |
| Campaign Type | nullable text | Original Successful/Failed planning label |
| Stockout Flag | binary | Recorded stockout indicator |
| Epidemic | binary | Recorded external-disruption indicator |
| Lost Demand | integer | Demand minus Units Sold |

## Semantic model

| Table | Key/grain | Rows |
|---|---|---:|
| Date | Date, Jan 1 2022–May 30 2024 | 881 |
| Store | Store ID | 5 |
| Product | Product ID | 20 |
| Historical | Date × Store × Product | 82,100 |
| Forecast | Target Date × Store × Product × scenario | 12,000 |
| Backtest | Target Date × Store × Product × origin × model | 126,000 |
| Decision | Snapshot Date × Store × Product | 100 |
| Protection | Evaluation origin × Store × Product | 2,000 |
| Scenario | baseline/stress, disconnected | 2 |
| Metrics | Disconnected measure host | 1 |

Five facts each use three active many-to-one relationships with single-direction filtering from shared dimensions. Forecast origin is a separate attribute; do not join facts directly. Category and Region are dimensional filters. Scenario uses explicit DAX propagation (`TREATAS`).

## Metric contract

| Metric | Definition | Aggregation |
|---|---|---|
| Demand | SUM(Demand) | Additive |
| Sales | SUM(Units Sold) | Additive |
| Lost units | SUM(Lost Demand) | Additive |
| Fulfilment | SUM(sales) / SUM(demand) | Ratio of sums |
| Lost demand share | SUM(lost) / SUM(demand) | Ratio of sums |
| Stockout rate | SUM(flag) / COUNT(rows) | Ratio of sums |
| Ending stock | SUM(Inventory Level) at last observed date | Semi-additive across time |
| Forecast demand | SUM(prediction) within exactly one scenario | Additive within scenario |
| WAPE | SUM(abs(actual−prediction)) / SUM(actual) | Per model, ratio of sums |
| MAE | SUM(abs error) / COUNT(predictions) | Per model |
| RMSE | sqrt(SUM(squared error) / COUNT(predictions)) | Per model |
| Bias | SUM(prediction−actual) / SUM(actual) | Per model |
| Interval coverage | Count within bounds / count eligible | Ordinary scope only |
| Days of supply | On hand / mean daily forecast demand | Matched entity grain; ratio |
| Indicative order gap | SUM(max(0, target−inventory position proxy)) | Store-product gaps, baseline only |
| Protection coverage | Count actual cumulative demand within buffer / eligible tests | Not fill rate |

Zero denominators return blank/null. Do not sum percentage measures or prediction interval endpoints. Default forecast scenario is baseline; default evaluation model is Poisson when no model is selected. The 34-column SQL export retains both target series, calendar/entity metadata, gap and history diagnostics, lag 1/7/14/30, rolling means 7/14/30 and rolling sample standard deviation 7, separately for demand and sales. Warm-up NULLs are intentional.
