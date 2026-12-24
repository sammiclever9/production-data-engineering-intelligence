# Engineering walkthrough

## A ledger, not a cleaned spreadsheet

The schedule is the left side of the join. A pipeline built by grouping delivered events alone would silently lose a missing hour and present an understated total as though it were final. Here the planned grain is one line, product and scheduled hour, rolling into one line-product-shift. All shift metrics are aligned to the start date, including night shifts crossing midnight. Eight-hour shifts start at 06:00 and 22:00 UTC. This synthetic schedule does not claim that the intervening eight hours were idle.

```
raw hourly deliveries + expected intervals + product conversion
  → source contract gate
  → delivery audit (one decision per delivery)
  → scheduled silver interval ledger (one row per expected hour)
  → shift fact (one row per line/product/shift)
  → CSVs and typed JSON with the same facts for clients
```

### Input gates and row-level quarantine

The Python input gate verifies exact columns, mandatory IDs, transport timestamps, integer type parsing, unique delivery/interval/product keys, positive product conversions, non-overlapping scheduled slots, one product/line per shift and exactly eight consecutive scheduled hours. Malformed files and inconsistent dimensions stop the entire build. This is deliberately separate from row-level business exceptions, such as an unexpected interval key, negative count or implausible recorded downtime, which are retained with a reason. An individual missing numeric field is allowed; a reading with no measurements is quarantined.

### Version resolution

1. Compare payloads by interval, revision and complete business content; transport ID and receive time are not content. Mark repeat deliveries `exact_replay`, choosing the earliest `received_at`, then lexicographic `delivery_id`, as the representative for identical values.
2. Reject unscheduled keys and invalid revisions. For scheduled keys use the maximum revision, not CSV row order or latest receive time. Retain older representative deliveries as `older_revision`; this status describes history, not data validity.
3. Two distinct payloads at the highest revision invalidate that interval until an authoritative higher revision arrives. Never resolve a conflict by picking the later arrival. A latest version with invalid counts, incompatible dimensions or invalid downtime also blocks publication; a valid older version cannot silently replace it.
4. For otherwise valid current rows, retain missing counters as null. Partial coverage withholds only dependent metrics. Rows with no current accepted delivery appear as either `missing` (no delivery for this slot) or `blocked` (a delivery exists but none is usable).

### Reproducibility and lineage

The generator is deterministic and requires no external download. On each run both engines use the same three portable SQL transformation stages. SQLite stores no persistent database; PySpark reads CSV using explicit string/long schemas and evaluates Spark SQL using its own physical plan. The local teaching export collects sorted small result tables to write portable CSV/JSON. Comparability is proven by comparing the resulting rows, not by asserting both interpreters used the same syntax. The fixture and handcrafted tests provide independent expected outcomes; the parity test on its own would not detect a bug shared by the SQL.

Raw -> audit: join on `delivery_id`. Audit -> silver: use `interval_id`; the silver `delivery_id` identifies the accepted source (if any). Silver -> gold: use `shift_id`. An unknown interval has no shift and remains visible in global quarantine. Avoid joining gold to the event audit then summing gold: that would multiply shift values.

### Why a deterministic synthetic fixture?

It lets a reviewer rerun a late revision, deduplication, conflict, negative count and missing-input example without touching any customer or employer's records. The records are not independent measurements of a plant. Re-run industrially credible *controls*, not industrial performance claims.

## Production boundaries

This version reads full history and recomputes all shifts. A genuine deployment would land immutable source envelopes, persist an append-only audit plus source schema versions, version the schedule/product catalog by effective time, derive stable run manifests, partition by event date, recompute touched keys for late revisions, and publish validated snapshots atomically with role-based access. Do not mutate old bronze; record repairs as new revisions. Define a lateness policy with operators rather than treating a demo timestamp as a live service-level agreement.

Validate counter rollover, meter resets, case-pack changes, mixed products, timezone/DST, changeovers, interval-boundary WIP continuity, calibrated source counts and signed-off good output before adopting these metrics. The deterministic fixture has matching adjacent WIP boundary counts, including night-to-day handoffs, wherever both readings exist; a fixture test checks this. The engine does not fill gaps or treat the fixture check as production sensor validation. No evidence is supplied for finished-product inspection acceptance, ideal cycle speed, OEE, profit, savings, or root cause.

### Example AWS deployment design (not deployed)

1. Emit source envelopes to access-controlled S3 bronze partitions using immutable keys, versioning and retention approved by the data owner. Register schemas in Glue Data Catalog. Preserve event time and ingestion time.
2. Trigger an orchestrated Glue/Spark job on landed partitions. Validate schedule and product reference versions, isolate conflicting keys, and store audit plus quarantine tables separately. Maintain historical snapshots and reprocess keys touched by late versions.
3. Commit validated silver/gold tables as partitioned Parquet with an atomic table format such as Iceberg when concurrent readers or updates matter. Query governed curated views with Athena, or load a modeled warehouse for BI. Stage and validate a new snapshot before advancing the published version.
4. Send job failures, source lag, withheld metrics and quarantine-rate signals to CloudWatch and an approved operations channel. Assign review owners. Use least-privilege IAM, encryption, secrets management and retention controls. Set thresholds from operational requirements, not from this teaching fixture.

No AWS services, credentials, object storage, alerts or scheduled jobs were provisioned for this demonstration.
