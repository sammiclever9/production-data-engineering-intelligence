# Metrics for a shift meeting

**Ask what remains unexplained.** A machine counter and a case count describe different stages. WIP is work in process: units made but not yet packed at the boundary being measured. Scrap means units explicitly recorded as rejected, not whatever a balance suggests.

For hourly interval *i*: machine count **M**, finished cases **C**, reference units/case **u**, opening WIP **B**, closing WIP **E**, separately recorded scrap **S**. All entries refer to the same line, product and hour. The demo does not model rework, transfers, inspection, or manual inventory adjustments.

| Shift metric | Computation when every dependency is available |
|---|---|
| Machine units; packaged units | Σ M; Σ (C × u) |
| Net change in WIP | Σ (E − B); positive means WIP grew |
| Cases-only gap | machine units − packaged units |
| WIP-adjusted gap | cases-only gap − net change in WIP |
| Reconciliation residual | WIP-adjusted gap − Σ S |
| Recorded downtime | Σ reported minutes; validate each reading is 0–60 |
| Status | complete only if every expected interval is accepted and fully populated |

### Example: Day shift, line L-A, 2 November

14,561 machine units − 14,544 packaged units = a cases-only gap of **+17**. Net WIP grew by 2, leaving a WIP-adjusted gap of **+15**. The independently reported scrap field totals 29; 15 − 29 leaves **−14** unexplained units. “Independently reported” means a separate field in the fixture, not an independent real-world observation. A negative balance is permitted. It asks for a check of measurement boundaries, timing and record completeness; it is not negative waste. Positive residuals deserve the same review.

### Example: When a blank should stay blank

On 4 November L-B Day, all eight hourly events were accepted, but only seven contained every source field. One closing WIP is unknown. Machine (25,953), packaged (25,920), gap (+33), recorded scrap (31) and downtime (39 minutes) can publish. Net WIP, WIP-adjusted gap and residual cannot. On 5 November L-A Day a scheduled hour never arrived: summing the other seven would misstate a full-shift total, so all affected totals are null.

### Aggregating across shifts

Publish a metric only if **every selected shift has non-null inputs for that metric**, or filter to eligible shifts and show an explicit “n of N eligible shifts” label next to the result. Use the same eligible population for a comparison. Net residuals can cancel: across the nine complete shifts the four non-zero residuals −14, +9, −4, +5 sum to −4 units, whereas their absolute magnitudes sum to 32 units. Neither number is measured waste.

**OEE is deliberately not computable.** It requires verified availability, performance and quality components against compatible elapsed/planned time and approved ideal output. A packaged case is not a quality sign-off and recorded downtime does not supply an approved cycle speed or inspected-good count. No production performance percentage or intervention effect is inferred here.
