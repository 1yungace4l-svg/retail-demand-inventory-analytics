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

## Native Power BI acceptance completed

- [x] All 13 defined native acceptance checks passed in the original working project (see [report](../evidence/powerbi_acceptance.md)).
- [x] All 15 active many-to-one single-direction relationships inspected; Scenario and Metrics disconnected.
- [x] Saved native DAX queries included in the PBIP project.

## Remaining release checks

- [ ] Configure DataFolder in a clean extracted copy, refresh and confirm expected values; restore the generic path in the public source.
- [ ] Inspect full Git history and all screenshots/embedded outputs for private information before public release.
- [ ] Verify dependency installation and clean-clone execution; no fresh end-to-end run claimed.
- [ ] Optional: native stored-procedure call, performance tuning, visual palette and precision refinements.

## Limitations

Native MySQL export parity passed across 82,100 rows and 34 columns. Forecast execution and leakage mutation checks passed. All 13 defined native Power BI acceptance checks passed in the original working project, including historical reconciliation, semi-additive stock, high-precision weighted WAPE, scenario isolation, report-level stress interactions and inspection of all 15 active single-direction relationships. A fresh-clone Power BI refresh and full Git history/privacy review remain outstanding. The original v2 generator is unavailable; the supplied original CSV is immutable. Ordinary prediction coverage was 88.10% versus nominal 90%, and inventory protection was 86% versus a 95% target. This is a frozen-snapshot synthetic portfolio, not an operational deployment or realized financial impact claim.
