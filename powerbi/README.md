# Repair release — read this first

This is a revised source project based on the uploaded ZIP, which matched the original package byte-for-byte. Your standalone Retail.pbip pointed to report/model folders but did not contain your saved visual edits. The navy / teal / orange style has been reconstructed from the five screenshots, not copied from your local edited project. This is a separate copy; keep the previous project unchanged.

- All 31 single-measure card visuals have been rebuilt as classic `card` visuals with explicit `Values` binding, dark callout color and smaller typography. Their measure definitions are unchanged. Card rendering still needs to be verified in Power BI Desktop.
- Five report pages re-laid out; explicit title and metadata sizes, no overlapping visual rectangles, scenario/model default behavior explained in slicer headings, native page-tab navigation. Campaign chart now focuses on lost demand; no KPI is removed. The decorative redundant overview textbox was consolidated into the footer.
- All 9 CSV inputs match the original SHA-256 manifest. All 65 DAX measures and 15 relationships are preserved; no data changes. The new path is `C:\RetailBI_Fixed\data`. `Set_Data_Folder.ps1` also supports any other extraction directory. The refresh banner in the screenshots cannot be diagnosed conclusively without a native refresh error. The included CSV sources are complete.
- `repair_report.py` records the repair steps; `verify_repair.py` and `repair_validation.json` provide independent offline checks. `build_project.py` is the original builder; if regenerating from source, apply the repair afterward. Later native Power BI rendering, DAX acceptance, stress interactions and relationship inspection passed. Fresh-clone refresh and full online schema validation remain outstanding.

# Retail Analytics v2 | Power BI project

Editable Power BI project (PBIP, enhanced PBIR report, TMSL model.bim). Includes the exact prepared CSV snapshot, 5 report pages, 80 native visual definitions, 65 explicit DAX measures, 15 active single-direction relationships, a reproducible Python builder, and independent acceptance targets. **Native Power BI Desktop refresh, DAX execution and visual rendering have NOT been performed here.** This is a source project ready for Desktop acceptance, not a certified PBIX binary. Public JSON schemas were consulted but not downloaded/validated in the offline build environment. Source metadata, bindings, visual bounds and numeric reference values were checked locally.

## Open on Windows

1. Extract the entire ZIP to `C:\RetailBI_Fixed` (the folder must contain `Retail.pbip`, `Retail.Report`, `Retail.SemanticModel`, `data`, and this README). Do not open from inside the ZIP. Use a short path to avoid Windows path limits.
2. Use current Power BI Desktop, not the Report Server edition. If needed enable Power BI Project and enhanced PBIR under File > Options and settings > Options > Preview features; restart Desktop. These options may already be enabled in newer versions.
3. Double-click `Retail.pbip`. The model points to the included CSV files via a Power Query text parameter named `DataFolder`. If extracting elsewhere, before opening edit `Retail.SemanticModel/model.bim` at `model.expressions` > `DataFolder` to your actual data folder, or run the optional `Set_Data_Folder.ps1` in PowerShell from the extracted directory. No elevated access is required for the script if the folder is writable. Alternatively update the parameter in Power Query if the project opens.
4. Home > Refresh. If prompted, approve local file access. If the source path cannot be found, correct `DataFolder` first. Ensure Date is marked as a date table using its Date column (Table tools > Mark as date table). Auto date/time is disabled in the model metadata; confirm it stays off.
5. In Model view confirm 15 active many-to-one links from the 5 facts to Date, Store, Product only. Scenario and Metrics are disconnected. Do not autodetect or add any additional joins.
6. Check all five page tabs and test slicers. If needed apply the included `retail_theme.json` with View > Themes > Browse for themes. The report contains an authored local theme resource; Desktop may update its base theme on save. No custom visuals are required.
7. Open DAX Query View and execute the blocks in `native_acceptance.dax` individually. Compare with `validation_reference.json`. Do not change definitions to force matching values. Verify selection behavior on the actual report pages and save as `.pbix` through File > Save As if desired. Keep the PBIP folder as source control.

If Desktop reports an invalid PBIR/TMSL property, send the exact error and file path. The included `data`, `relationships.csv`, `measures.dax` and page map below also support manual reconstruction in Desktop. No MySQL reimport, model retraining or live gateway setup is necessary for this frozen-snapshot project.

## Model contract

| Table | Grain | Rows |
|---|---|---:|
| Date | continuous calendar day, 2022-01-01 through 2024-05-30 | 881 |
| Store | original Store ID, original Region | 5 |
| Product | original Product ID, original Category | 20 |
| Historical | Date × Store × Product | 82,100 |
| Forecast | Date × Store × Product × scenario (one origin/model) | 12,000 |
| Backtest | target Date × Store × Product × origin × model | 126,000 |
| Decision | snapshot Date × Store × Product (baseline only) | 100 |
| Protection | evaluation origin × Store × Product | 2,000 |
| Scenario | disconnected control, baseline/stress | 2 |
| Metrics | disconnected measure host | 1 |

Historical facts are derived from the checksum-verified original v2 CSV, whose key counts and totals were previously reconciled in native MySQL. Store and Product reuse the existing verified SQL entity keys and mappings; Date extends the same calendar to cover forecast dates. There was no existing PBIX supplied, so these dimensions are recreated from the existing validated mappings, not imported from an unknown report. Forecasting data comes from the completed Python v2 outputs, not legacy forecasts.csv. Model and forecast origin remain fact attributes, not new connected dimensions. Decision Snapshot Date is 2024-03-31; the 60-day forecast Date is the target date, not its origin; Backtest Date is target date; Protection origin is its evaluation date. Date relationships are active only on the stated date key. No fact-to-fact links or bidirectional relationships. The optional historical campaign grouping is a fact attribute and is deliberately not a cross-fact filter. All fact numeric source columns have default summarization None and most are hidden; use Metrics measures.

## Required metric semantics

- Scenario: the disconnected `Scenario` slicer is single-select. `Selected Scenario` returns baseline when unfiltered, one selected value when filtered, blank for an ambiguous explicit multi-selection. `TREATAS` applies only that value to Forecast. Power BI may normalize an all-values selection to no filter; in that case baseline is used, never a combined total. Decision/protection measures return blank for stress or ambiguous selection. No stress inventory orders are inferred from a baseline replenishment model. Scenario controls are page-local; choose again on the inventory page if needed. Stress changes May 1–7 demand to 3.5× baseline; no event prediction intervals.
- Error: backtest data stores absolute, squared and signed error at prediction grain. WAPE = SUM(abs error) / SUM(actual); MAE = SUM(abs error) / COUNT(rows); RMSE = SQRT(SUM(squared error) / COUNT(rows)); Bias = SUM(forecast − actual)/SUM(actual). `DIVIDE` guards zero. Model grouping/filtering uses one model at a time; unfiltered cards default to Poisson, explicit ambiguous model selection returns blank. In model comparison the chart groups by model, not an aggregate across seven duplicated actual-demand sets. Historical evaluation is not the same scenario as future baseline/stress. The three 60-day origins are 2023-09-30, 2023-11-29, 2024-01-28. Recorded event flags assumed known, not archived real plans.
- Stock: Ending Stock selects the maximum available historical date in context and sums only that day's on-hand balances. A month/quarter/year/grand total is a snapshot, not a sum of daily snapshots. Future-only date filter returns blank; no carry-forward. The fixed dataset is complete across 100 series. Snapshot and protection dates are different; do not add a shared Date slicer to the inventory page without separating their date semantics. Attention flag filters only Decision, not Protection.
- Intervals: ordinary row-level empirical 90% bands; 88.096% test coverage, not a portfolio confidence band. Row Lower/Upper 90 return values only at a single forecast row. No aggregation of lower/upper bounds across dates or series. Campaign stress rows have missing bounds by design. Historical Protection coverage = protected count / evaluated count, not actual fill rate. Target 95%, observed 86%. Inventory position uses closing stock plus assumed inbound 0 minus assumed backorders 0; lead 5d, review 7d, protection 12d. Gaps are indicative scenarios, not approved POs.

## Report page map

1. Executive overview: historical demand, sales, losses, fulfilment, stockouts, last-date ending stock, monthly trend, category loss. Date month / Store / Product slicers.
2. Campaign performance: demand, losses, understocked campaign share, historical campaign group and individual campaign breakdown. Campaign group labels are derived; raw labels retained.
3. Demand outlook: baseline/stress single-selection, future daily demand, category totals, horizon-day slicer, interval row counts, dynamic scenario and uncertainty labels. No combined scenario total or summed uncertainty bounds.
4. Forecast accuracy: seven-model WAPE ranking, default winner's MAE/RMSE/bias and interval coverage, target-day actual vs forecast; origin/model slicers. Clearing model slicer shows all models in ranking but Poisson in summary cards.
5. Inventory decision support: baseline 100-series snapshot, order gaps, below-target and lead-time risks, store-product priority table, protection coverage by category vs target. Stress blanks planning quantities and protection metrics. All pages contain explicit model, horizon, scenario, forecast origin, uncertainty scope and inventory assumptions (historical N/A where appropriate).

## Native acceptance targets (unfiltered, unless stated)

| Check | Expected |
|---|---:|
| Historical rows / demand / sales / lost | 82,100 / 2,754,670 / 2,717,325 / 37,345 |
| Historical stockouts | 525 |
| Ending stock 2024-03-31 | 24,656 |
| February 2024 ending stock (Feb 29) | 26,673 |
| Future-only historical ending stock | blank |
| Baseline forecast rows / demand | 6,000 / 181,991.9226 |
| Stress forecast rows / demand | 6,000 / 235,465.6600 |
| Baseline / stress interval rows | 6,000 / 5,300 |
| Stress May 1–7 rows / interval rows | 700 / 0 (COUNT may display blank for zero) |
| Both scenarios | blank or baseline default, NEVER 12,000 rows |
| Poisson actual / absolute errors | 674,687 / 126,096.5911 |
| Poisson WAPE | 18.6896429% |
| Poisson MAE / RMSE / Bias | 7.00537 / 12.33655 / -7.41722% |
| Poisson ordinary interval coverage | 88.0963855% (16,600 evaluated rows) |
| Baseline decision stock / gap | 24,656 / 13,534 |
| Baseline below target / lead-time risk | 98 / 9 |
| Stress decision gap and protection | blank |
| Protection tests / actual coverage | 2,000 / 86% |

An incorrect across-time stock total would be 20,918,822 (do not report this as stock). Unweighted mean category WAPE for Poisson is 18.73913%, not the correct weighted 18.68964%. These provide explicit negative-control tests. Numerical comparison tolerance 0.01 units for large floating sums, 1e-6 for ratios; exact counts, dates and keys. Inspect slicer selection and row-level interval behavior, visual rendering and page filters. Native PASS requires all of these; the JSON report is independent numeric/static evidence only.

## Rebuild and refresh limitations

The included CSVs are versioned snapshot inputs (with SHA-256 in validation_reference.json). Rebuild using `python build_project.py --raw "sales_data_v2.csv" --forecast-dir <forecasting_v2/outputs> --out <new folder>` with pandas/numpy. The build intentionally validates against this frozen v2 dataset and origin. To use new dates, models or scenario definitions, revise the manifest, measure assumptions and metadata labels, rerun validation, then refresh. No live MySQL or scheduled refresh is configured; no service access, RLS or gateway has been provisioned. The original generator remains unavailable. Native Desktop rendering and schema validation are outstanding.

## Format references

- Microsoft PBIP: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview
- Microsoft report folder: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report
- Microsoft semantic model folder: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset
- Microsoft enhanced PBIR: https://learn.microsoft.com/en-us/power-bi/developer/embedded/projects-enhanced-report-format
