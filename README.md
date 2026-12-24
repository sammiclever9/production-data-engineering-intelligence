# Production Data Engineering Intelligence
**CleverStreams LLC · Manufacturing & operations · Portfolio project 03**

A shift lead sees 14,561 units on the machine counter but only 14,544 in finished cases. **Did the line scrap 17 units?** Not necessarily. In this simulated shift, work in process grew by two units and the separate scrap log recorded 29. Accounting for both leaves a signed discrepancy of **−14 units**. That is a reason to reconcile the records, not to blame the crew, adjust inventory, or announce a savings opportunity.

This project builds the records behind that conversation. It turns repeated and revised hourly readings into an auditable shift ledger, surfaces unresolved exceptions, and withholds a number when its source is missing. All names, dates, counts and anomalies are a deterministic teaching fixture. No client, employer, personnel, or live factory data is used.

## Explore online (no installation needed)

**[Visit the live Intelligence Hub](https://cleverstreams.knitcinch256.chatgpt.site/production-data-engineering.html) · [Open the interactive Launch Studio](https://cleverstreams.knitcinch256.chatgpt.site/production-data-engineering-studio.html)**

These public demos open directly in a web browser. No Power BI Desktop, Python, or local server is required.

## What the run actually found

| Measurement | Result |
|---|---:|
| Raw deliveries, retained in audit | 133 |
| Accepted / exact replay / older revision / quarantine | 123 / 1 / 3 / 6 |
| Scheduled line-hours | 128 |
| Fully valid / partial / blocked / never received | 121 / 2 / 4 / 1 |
| Complete shifts / all shifts | 9 / 16 |

**Why six quarantined deliveries are not six lost hours:** two conflicting deliveries belong to one hour; an unscheduled delivery belongs to no hour. Four scheduled hours are blocked. Two further hours have credible readings but are missing a source field; the unaffected metrics for those shifts still publish. None of these fixture counts estimates defect incidence in a real plant.

## Explore the Power BI report

![Native Power BI production data-quality and shift review dashboard](powerbi/dashboard.png)

*Actual Power BI Desktop report canvas, rendered to PNG from native PDF export. [View the shift-reconciliation findings page](powerbi/shift-close.png).*

[Open the interactive Power BI project and instructions](powerbi/README.md). Download or clone the repository, open `powerbi/ProductionLedger.pbip` in Power BI Desktop for Windows, then refresh the embedded data. The report separates complete-shift signed residuals from absolute unresolved units and shows withheld shifts in its review queue. Source definitions, data, and bindings passed offline checks. The exact released project was opened and refreshed in Power BI Desktop for Windows. Verified 9 complete and 7 withheld shifts, −4 signed and 32 absolute units; Nov 2 changed the residuals to −5 and 23, and an incomplete shift displayed blanks. See the [Desktop validation notes](powerbi/README.md).

## Optional: Run the Hub and Launch Studio locally (developers)

Run a local server from the repository root:
```sh
python -m http.server 8000 --bind 127.0.0.1
```

After starting the local server, open `http://127.0.0.1:8000/web/production-data-engineering.html` (Hub) or `http://127.0.0.1:8000/web/production-data-engineering-studio.html` (Studio). These addresses work only on the computer running that server; for public access, use the live links above. Select a line, shift, and interval to trace the reconciliation back to accepted or quarantined deliveries. The same `outputs/studio.json` that the tested pipeline emits drives the browser, so a rebuild updates the replay. No external libraries, service account, or live data feed is required. Run `node tests/test_studio.cjs` to check every shift and hourly drill-through against the actual page event handlers (DOM harness, not a real-browser visual check).

## Try it

Python 3.10+ with SQLite window functions (3.25+) runs the default path with **no third-party packages**. Run commands from the project root:

```sh
python run.py
python -m unittest discover -s tests -v
```

The run reads checked-in inputs and replaces only the derived files in `outputs/`. The deterministic replay command `python run.py --regenerate` first recreates the three demo inputs. For an alternate fixture of the same contract, use `--input-root OTHER_DIR --output-dir OTHER_OUTPUT` (without `--regenerate`).

**Run the same transformations natively in PySpark, then compare every ordered row on both engines:** install Java 17 or 21 and Python 3.12 (the tested Python version).

```sh
python -m pip install -r requirements-spark.txt
python run.py --engine both
```

For Spark alone use `--engine spark`. The optional Spark unittest is enabled by `TEST_SPARK=1`; the GitHub Actions workflow enables it. Locally verified with Python 3.12, PySpark 4.0.1 and Java 21. This is a small full-history replay on a **local** Spark session, not a distributed performance benchmark or live deployment.

## Follow one shift through the pipeline

1. **Bronze.** [Raw deliveries](data/bronze/production_events.csv) preserve each transport ID, source revision and reception time. The [schedule](data/reference/expected_intervals.csv) defines which hours must exist and the [product reference](data/reference/products.csv) converts cases into units.
2. **Decide which readings count.** [Audit SQL](sql/01_audit.sql) separates exact replays from changed versions, resolves by revision rather than arrival, and quarantines an ambiguous or invalid current reading. [Event audit](outputs/event_audit.csv) records the disposition and reason for every delivery.
3. **Silver.** [Interval SQL](sql/02_intervals.sql) joins accepted events to the complete schedule. The [128-hour ledger](outputs/silver_intervals.csv) makes absent and blocked hours visible.
4. **Gold.** [Shift SQL](sql/03_gold.sql) aggregates only complete dependencies. Inspect [shift facts](outputs/gold_shifts.csv) or start with [D0001](outputs/event_audit.csv) and follow its interval into shift `2026-11-02_L-A_Day`.
5. **Review, don't infer.** In the [quarantine](outputs/quarantine.csv), find two conflicting versions for hour `2026-11-03_L-B_Day/05`. Without authoritative correction neither is used. A higher valid revision allows replay to resolve the shift; a test demonstrates the repair.

## How the measures work

| Metric (units unless noted) | Definition |
|---|---|
| Packaged units | Sum of reported cases × that product’s units per case |
| Cases-only gap | Machine units − packaged units |
| Net WIP change | Sum of closing WIP − opening WIP for the shift’s hours |
| WIP-adjusted gap | Cases-only gap − net WIP change |
| Recorded scrap | Separate source entry, **not** a calculated remainder |
| Signed residual | WIP-adjusted gap − recorded scrap |
| Recorded downtime (minutes) | Sum of the hourly downtime reading after range checks |

A blank is unknown, not zero. Do not take a partial sum over blanks and call it a plant total. Positive and negative residuals can cancel; use line/shift detail to investigate. **OEE, yield, efficiency, money saved and causal impact are not reported**: the input contract does not establish independently inspected good output, approved ideal speed, or the other facts those claims require.

## Documentation and extracts

- [Client briefing (PDF)](docs/client-brief.pdf) · [Editable Beamer source](docs/client-brief.tex)
- [Pipeline, replay and operating controls](docs/engineering.md)
- [Data dictionary and source contract](docs/data-contract.md)
- [Metric definitions and examples](docs/metrics.md)
- [Fixture manifest and SHA-256 fingerprints](outputs/fixture_manifest.json) for the exact source/output release
- [Quality summary](outputs/quality_summary.json) · [Studio data](outputs/studio.json)
- [Runnable tests](tests/test_pipeline.py) · [CI configuration](.github/workflows/verify.yml)

The lesson is intentionally bounded: two fictional lines, one SKU per line, four shift-start dates, day and night. Production use would require source ownership, operational definitions, privacy review, and testing against separately collected field evidence.
