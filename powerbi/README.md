# Production Ledger | Power BI
**Question:** Which production shifts can we close, and which ones need better evidence before anyone calls a difference “scrap”?

![Static data-rendered preview: nine complete shifts and seven withheld, with minus four signed residual units versus 32 absolute units.](preview.png)

*The PNG is a rendering of the project data, not a screenshot from Power BI Desktop.* The interactive report is [ProductionLedger.pbip](ProductionLedger.pbip). This dataset is an invented four-day fixture, not a client result or a live production feed.

## Explore on Windows
1. Download/extract the complete repository. Keep the PBIP file and both adjacent `.Report` and `.SemanticModel` directories together.
2. In a current Power BI Desktop, open **ProductionLedger.pbip** and select **Home → Refresh**. There are no network credentials or absolute paths: the three import partitions contain losslessly compressed JSON that preserves source nulls. The report does not automatically pick up later CSV edits. If your Desktop release gates PBIP or enhanced PBIR support behind preview features, enable those settings and restart.
3. **01 | Shift close**: choose a date, line or shift. Compare the signed and absolute residuals. On **Nov 2**, all four shifts are complete: the **−14** and **+9** discrepancies net to **−5** but total **23** in absolute value. On **Nov 5 / L-A / Day**, one shift is withheld. The residual is **blank**, never zero.
4. **02 | Intake & review queue**: see why deliveries were not accepted. Read the queue from the top: restore incomplete inputs first, then check complete shifts in descending order of absolute difference; balanced shifts come last. Scroll within the table to inspect all 16 shifts. The source audit describes the entire delivery file, not the subset selected on the first page.

## What the numbers mean
| All four days | Value | Meaning |
|---|---:|---|
| Complete / scheduled shifts | 9 / 16 | The other 7 are excluded from **all** unit comparisons on this report. |
| Cases-only gap | +290 units | Machine count − packaged units (case count × units per case). Not a scrap measure. |
| WIP-adjusted gap | +272 units | Subtract the net increase in work in process (18 units across complete shifts). |
| Recorded scrap | 276 units | Logged scrap for that same complete-shift population. |
| Signed residual | −4 units | 272 − 276. Opposite signs cancel across shifts. |
| Absolute residual | 32 units | Sum of the absolute **shift** residuals. It is neither the absolute net (4) nor a sum of hourly discrepancies. |
| Complete shifts with an unresolved difference | 4 | All nonzero shift residuals are flagged in this demonstration. No tolerance or financial cost is assumed. |

**Why two denominators?** Every one of 133 delivered rows gets one routing decision: 123 accepted, 1 duplicate, 3 superseded, 6 quarantined. The schedule separately contains 128 hourly slots: 121 fully valid, 2 partial, 4 blocked and 1 missing. A partial row can be accepted without making a shift complete. Missing units are unknown; none are imputed. An incomplete shift may preserve some individual source KPIs, but this report intentionally compares only the same complete cohort at every step.

**Model:** `Shifts` has one row per scheduled shift. `Intake` holds one full-file snapshot. `Exceptions` counts nonaccepted deliveries by reason. Keeping the last two tables disconnected avoids attributing an unscheduled delivery to a line or shift. All visual metrics are explicit DAX measures, not implicit sums. Shift dates are ISO labels for the start of the scheduled shift; do not reinterpret them as end dates, including overnight. A zero *shift* residual is not proof that all hourly readings were correct. No OEE, production-loss estimate or realized savings is claimed.

## Rebuild and verify
From the **repository root** after running the documented data pipeline:
```sh
python powerbi/tools/build_report.py
python powerbi/tools/check_report.py
# Optional: official JSON Schema checks (jsonschema + referencing; first run needs Internet)
python powerbi/tools/check_report.py --schemas
# Optional static preview regeneration (Pillow with the DejaVu Sans fonts available)
python powerbi/tools/render_preview.py
```
The builder cross-checks the gold CSV against the Studio JSON, then imports only the derived shift, intake and exception summaries. It never transfers raw client data. The checker decodes the embedded model, validates report bindings and coverage arithmetic, and checks signed/absolute and withheld-row behavior against the frozen demonstration. A change to the fixture may intentionally break regression checks; review the findings, preview, and expected values before updating them. You can pass `--source-root` or `--out` to use a different local location.

**Validation boundary:** The JSON schema and snapshot checks do not run the Microsoft model engine. [verify.dax](verify.dax) contains independent extract and slicer probes to run in Desktop after refreshing. This package is Power BI source, not a PBIX binary or a published service dashboard.

Format references: [Microsoft: enhanced PBIR](https://learn.microsoft.com/en-us/power-bi/developer/embedded/projects-enhanced-report-format) · [semantic model folder / TMDL](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset) · [opening PBIP projects](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview).
