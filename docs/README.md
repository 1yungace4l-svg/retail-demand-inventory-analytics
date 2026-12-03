# Retail Demand & Inventory Analytics

**End-to-end synthetic retail case study | MySQL 8.0 · Python · Power BI**

## Business problem

How can a retailer anticipate customer demand, prepare stock for promotions, and reduce unfulfilled demand without confusing inventory-constrained sales with true demand?

This portfolio project uses a simulated retail dataset rather than confidential or real retailer transactions. It combines data engineering, exploratory statistics, demand forecasting, scenario planning and decision-support reporting.

## Executive findings

| Metric | Result |
|---|---:|
| Historical observations | 82,100 |
| Store-product series | 100 |
| Historical demand | 2,754,670 units |
| Fulfilled sales | 2,717,325 units |
| Lost demand | 37,345 units (1.36%) |
| Share of losses during two understocked campaigns | 92.68% |
| Ordinary weekend uplift | 28.57% |
| Selected model: held-out WAPE | 18.69% |
| Ordinary trading WAPE | 15.27% |
| 60-day baseline forecast | 181,992 units |
| Inventory protection achieved | 86%, below 95% target |

## Dashboard preview

![Executive overview](images/overview.png)

The five pages cover historical performance, campaigns, demand outlook, forecast accuracy and inventory priorities. [View all five dashboard pages](docs/dashboard-guide.md).

## Architecture

```mermaid
flowchart LR
    A[Original v2 synthetic CSV] --> B[MySQL raw and validated fact]
    B --> C[Calendar grain and lag features]
    C --> D[Verified 34-column export]
    D --> E[Python model selection and backtests]
    A --> E
    E --> F[Forecast and inventory snapshots]
    A --> G[Power BI shared dimensions and historical fact]
    F --> G
    G --> H[Five-page report]
```

- MySQL: explicit CTEs, deterministic `ROW_NUMBER` deduplication, complete date spine, prior-day rolling windows, `LAG`, `DENSE_RANK`, quality gate and reconciliation.
- Python: contextual outlier screening, paired weekly tests, matched comparisons, regularized Poisson and LightGBM comparisons, chronological evaluation and inventory protection scenarios.
- Power BI: five independent facts joined to shared Date, Store and Product dimensions; explicit DAX, isolated baseline/stress scenarios and semi-additive stock measures.

## Model comparison

The model was selected using validation WAPE before the held-out test. A regularized Poisson regression achieved 18.69% test WAPE, compared with 20.80% for scenario-aware LightGBM and 30.44% for calendar/lag LightGBM. The seven-model comparison is available in [model_metrics.csv](evidence/model_metrics.csv). The fixed-origin evaluation uses three disjoint 60-day windows with 18,000 predictions per model. Event flags are assumed known for conditional scenario models; no archived advance event plans are available.

## Recommendations

1. Separate ordinary demand planning from promotional intensity scenarios. Mega Sale and Black Friday accounted for 34,611 unfulfilled units; a binary promotion term underforecast both stronger campaigns.
2. Prioritize high historical loss and immediate lead-time exposure. Nine store-product series have on-hand stock below forecast demand during the assumed five-day lead time.
3. Reassess protection buffers and replenishment timing before implementing orders. A nominal 95th-percentile buffer achieved only 86% empirical protection; the 13,534-unit indicative gap is not an approved order quantity.
4. Preserve forecast uncertainty at its valid granularity. Nominal 90% ordinary prediction bands achieved 88.10% observed coverage; no promotional-event bands or aggregate portfolio probability bounds are claimed.

## Documentation

- [Technical methodology and reproduction](docs/methodology.md)
- [Data dictionary and metric contract](docs/data-dictionary.md)
- [Dashboard guide and screenshots](docs/dashboard-guide.md)
- [Release acceptance checklist](docs/release-checklist.md)
- [Interview preparation](docs/interview-guide.md)
- [Evidence](evidence/)

## Status and limitations

The original v2 CSV is preserved, but the exact v2 generator is unavailable; the older generator is not an equivalent replacement. MySQL export parity passed across 82,100 rows and 34 columns. Forecast execution and leakage mutation checks passed, but uncertainty and inventory protection targets were not fully achieved. The five repaired Power BI pages render populated values in native Desktop screenshots; the separate DAX acceptance suite, stress interaction and final model relationship checks remain release conditions. This is a frozen-snapshot portfolio project, not a deployed live retail system or a realized financial impact claim.
