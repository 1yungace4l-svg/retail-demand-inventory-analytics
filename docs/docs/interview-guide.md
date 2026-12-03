# Interview preparation

## 90-second project walkthrough

I built a portfolio case study around synthetic retail demand and inventory data to understand how promotions and demand variability affect stock availability. The dataset contains 82,100 daily observations across five stores and twenty products. I built a MySQL analytical layer with calendar-complete features and verified the native export against Pandas, comparing all 34 columns. In Python I screened outliers without deleting genuine campaign spikes, evaluated demand patterns and compared seven forecasting configurations using time-based validation. A regularized Poisson model won on validation and achieved 18.69% WAPE in fixed-origin testing. I translated its forecasts into inventory scenarios and found that the initial protection buffer achieved only 86% coverage instead of 95%, so I treated replenishment gaps as indicative rather than approved orders. Finally I built a five-page Power BI report with shared dimensions, scenario isolation, weighted error measures and semi-additive stock snapshots.

Use this as a practice outline, not a claim of paid employment or unaided implementation. Be ready to reproduce and explain the work you actually performed, including AI-assisted development.

## Likely interview questions

**Why demand rather than sales?** Sales are censored by inventory availability. Demand is directly observed in this synthetic dataset; a real retailer may need lost-sales estimation.

**Why did you keep outliers?** 2,899 of 3,407 globally IQR-flagged records occurred in promotions. Unusual demand is not automatically a data error. Contextual comparisons are more useful.

**Why a paired t-test?** Compare ordinary weekend and weekday means within 92 complete weeks, reducing calendar variation and avoiding falsely treating every store-product record as independent. Weekly independence remains an assumption.

**Why a date spine?** ROWS counts observations, not calendar time. Missing days must remain explicit NULL rows so a seven-day history really covers seven days.

**Why ROW_NUMBER?** Deterministic duplicate screening at the natural key. Conflicting duplicates require investigation, not silent deletion. The strict original snapshot rejects duplicates.

**How did you prevent leakage?** Historical rolling statistics exclude the current target, splits are chronological, model selection precedes test, future lag forecasts use predictions, and realized current-day outcomes are excluded. Post-origin mutation tests support this. Historical event flags are assumed known in conditional evaluation.

**Why Poisson instead of LightGBM?** Its multiplicative log-link structure fits the synthetic demand process and it performed better on validation WAPE. Do not choose a model by complexity alone.

**Why not average WAPE?** Different groups have different demand weights. Recompute absolute error sum divided by actual sum for each filter context. Never aggregate over duplicated actual values from multiple models.

**Why is inventory semi-additive?** Sum stock across entities at one snapshot date, not across daily snapshots. Otherwise the balance is repeated over time.

**What happened with campaigns?** The two understocked events accounted for 92.68% of lost units. The selected model also underpredicted stronger campaigns because a binary event flag omits intensity. A planner needs advance campaign information.

**What does 86% protection mean?** The historical fraction of protection-period demand covered by predicted demand plus buffer. It is not a realized fill rate or a service guarantee. Missing pipeline inventory prevents certified orders.

**How would you productionize it?** Version the generator and source extracts, store as-of pricing and campaign plans, add actual receipt/order history, create independent future evaluation, optimize repeated SQL calculations, configure refresh monitoring and validate permissions. None of these is claimed as already deployed.

## Resume bullets (adapt after reviewing and reproducing)

- Developed a MySQL/Python retail analytics portfolio pipeline on 82K synthetic daily observations, validating a 34-column forecast baseline against independent calculations with zero mismatches beyond tolerance.
- Compared seven forecasting configurations using chronological fixed-origin evaluation; selected regularized Poisson regression with 18.69% held-out WAPE and quantified promotional underforecast risk.
- Built a five-page Power BI report with conformed dimensions, scenario-aware demand forecasts, weighted error metrics and semi-additive inventory measures; identified 34,611 historically unfulfilled promotional units and nine potential lead-time risk series.

Do not claim commercial savings, stockout reductions, live system deployment or two years of employment based on this project alone.
