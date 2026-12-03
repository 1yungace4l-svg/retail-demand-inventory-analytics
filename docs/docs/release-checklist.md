# Release acceptance checklist

## Confirmed evidence

- [x] Native MySQL import: 82,100 rows; zero insertion warnings shown.
- [x] Twelve native SQL quality checks returned zero violations.
- [x] Native aggregate parity and feature readiness screenshots matched reference.
- [x] Independent comparison of native CSV export: 34 columns, zero mismatches beyond tolerance.
- [x] Python execution, model comparison and post-origin mutation checks passed.
- [x] Final baseline forecast: 6,000 rows, 100 series.
- [x] All five repaired Power BI pages render with populated KPI cards and readable metadata. Earlier refresh warning is not visible.
- [x] Default displayed metrics agree with reference allowing for rounding.

## Remaining native checks (do not mark complete without evidence)

- [ ] Confirm refresh completes without errors and all 10 tables exist (Protection may be hidden in report view).
- [ ] Inspect Model view: 15 active single-direction relationships, only Date/Store/Product to facts, Scenario/Metrics disconnected.
- [ ] Run each `EVALUATE` block in `../evidence/native_acceptance.dax` using DAX Query View. Compare with `../evidence/powerbi_reference.json`.
- [ ] Scenario page: select baseline → 181,991.92 demand, 6,000 rows, 6,000 interval rows. Select stress → 235,465.66 demand, 6,000 rows, 5,300 interval rows. No scenario summation. May 1–7 stress → 700 rows, zero interval rows.
- [ ] Inventory page: explicitly select stress there; baseline-only gap/protection measures should be blank. Return to baseline and confirm 13,534 gap, 98 below target, 9 lead-risk, 86% protection.
- [ ] Confirm February ending stock 26,673, March ending stock 24,656, future-only historical stock blank.
- [ ] Confirm all-origin Poisson WAPE 18.68964%; selecting Sep 30 origin shows approximately 22.35%. Compare category ratio of sums, not average of percentages.
- [ ] Verify optional explicit MySQL stored-procedure call if formal procedure acceptance is desired; CSV and quality checks already passed.
- [ ] Format demand/sales cards to 2 decimals in millions, and stock/loss/gap cards to full integers. Use consistent navy/teal/orange chart palette.
- [ ] Save final PBIP source folder and optionally PBIX; save native acceptance results and take clean, unfiltered screenshots. Do not expose personal account details in public images.

## Limitations to retain in any release

Original v2 generator unavailable; synthetic data only. Forecasting conditional on assumed event flags; no actual future event plan. Prediction coverage 88.10% vs nominal 90%. Inventory protection 86% vs target 95%; indicative gap is not an approved order. No live data gateway or operational deployment. Native performance optimization and full DAX acceptance are not yet certified.
