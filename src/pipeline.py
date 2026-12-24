"""Run the portable SQL pipeline using SQLite, or run it natively on local Spark."""
from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .fixture import RAW, INTERVALS, PRODUCTS, csv_write

ROOT=Path(__file__).resolve().parents[1]
TABLES={
    "raw_events":("data/bronze/production_events.csv",RAW),
    "expected_intervals":("data/reference/expected_intervals.csv",INTERVALS),
    "products":("data/reference/products.csv",PRODUCTS),
}
NUM=set("revision machine_units case_count wip_open_units wip_close_units recorded_scrap_units downtime_minutes units_per_case duration_minutes".split())
OPTIONAL=set("machine_units case_count wip_open_units wip_close_units recorded_scrap_units downtime_minutes".split())
ORDER={"audit":"delivery_id","ledger":"interval_id","gold":"shift_id"}

def timestamp(value):
    return datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)

def inputs(base):
    tables={}
    for table,(name,fields) in TABLES.items():
        with (base/name).open(newline="",encoding="utf-8") as f:
            rows=[]; rdr=csv.DictReader(f)
            if rdr.fieldnames!=fields: raise ValueError(f"{name}: invalid columns")
            for n,row in enumerate(rdr,2):
                if None in row or None in row.values(): raise ValueError(f"{name}:{n}: malformed row")
                for key,v in row.items():
                    if v=="" and key not in OPTIONAL: raise ValueError(f"{name}:{n}: missing {key}")
                    if key in NUM: row[key]=None if v=="" else int(v)
                    if key in {"received_at","interval_start"}: timestamp(v)
                rows.append(row)
            if not rows: raise ValueError(f"{name}: empty source")
            tables[table]=rows
    for table,key in [("products","product_id"),("expected_intervals","interval_id"),("raw_events","delivery_id")]:
        values=[r[key] for r in tables[table]]
        if len(values)!=len(set(values)): raise ValueError(f"duplicate {key} in {table}")
    dims={r["product_id"]:r["units_per_case"] for r in tables["products"]}
    if any(size<=0 for size in dims.values()): raise ValueError("non-positive units per case")
    shifts=defaultdict(list); slots=set()
    for r in tables["expected_intervals"]:
        if r["product_id"] not in dims or r["duration_minutes"]!=60: raise ValueError("invalid schedule reference or duration")
        slot=(r["line_id"],r["interval_start"])
        if slot in slots: raise ValueError("overlapping line schedule")
        slots.add(slot); shifts[r["shift_id"]].append(r)
    for key,rs in shifts.items():
        times=sorted(timestamp(r["interval_start"]) for r in rs)
        if len(rs)!=8 or any(t!=times[0]+timedelta(hours=i) for i,t in enumerate(times)):
            raise ValueError(f"{key}: expected eight consecutive scheduled hours")
        shift_dims={tuple(r[k] for k in ("shift_date","shift_name","line_id","product_id")) for r in rs}
        if len(shift_dims)!=1 or times[0].date().isoformat()!=rs[0]["shift_date"]: raise ValueError(f"{key}: ambiguous shift dimensions")
    return tables

def statements(sql_dir=ROOT/"sql"):
    for path in sorted(sql_dir.glob("*.sql")):
        # Each file contains only a series of CREATE VIEW statements.
        source="\n".join(line for line in path.read_text().splitlines() if not line.lstrip().startswith("--"))
        yield from (s.strip() for s in source.split(";") if s.strip())

def sqlite_results(tables):
    db=sqlite3.connect(":memory:")
    db.row_factory=sqlite3.Row
    try:
        for t,(_,fields) in TABLES.items():
            db.execute(f"CREATE TABLE {t} ("+",".join(f"{s} {'INTEGER' if s in NUM else 'TEXT'}" for s in fields)+")")
            db.executemany(f"INSERT INTO {t} VALUES ("+",".join("?" for _ in fields)+")",
                           [[r[f] for f in fields] for r in tables[t]])
        for statement in statements(): db.execute(statement)
        return {table:[dict(r) for r in db.execute(f"SELECT * FROM {table} ORDER BY {order}")] for table,order in ORDER.items()}
    finally: db.close()

def spark_results(base,workdir):
    """Spark reads declared CSV schemas directly; rows collected only for the small demo exports."""
    from pyspark.sql import SparkSession
    from pyspark.sql.types import StructType,StructField,StringType,LongType
    spark=(SparkSession.builder.master("local[2]").appName("CleverStreams-Production-Reconciliation")
           .config("spark.ui.enabled","false").config("spark.sql.session.timeZone","UTC")
           .config("spark.sql.warehouse.dir",str(workdir/"warehouse")).config("spark.local.dir",str(workdir))
           .config("spark.sql.shuffle.partitions","2").config("spark.sql.adaptive.enabled","true")
           .config("spark.driver.bindAddress","127.0.0.1").config("spark.driver.host","127.0.0.1")
           .getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    try:
        for table,(path,fields) in TABLES.items():
            schema=StructType([StructField(f,LongType() if f in NUM else StringType(),True) for f in fields])
            df=spark.read.schema(schema).option("header",True).option("mode","FAILFAST").csv(str(base/path))
            df.createOrReplaceTempView(table)
        for s in statements():
            spark.sql(s)
            # Persist validated layers reused across branches and independent exports.
            if s.startswith("CREATE TEMP VIEW audit AS"): spark.catalog.cacheTable("audit")
            if s.startswith("CREATE TEMP VIEW ledger AS"): spark.catalog.cacheTable("ledger")
        return {table:[r.asDict() for r in spark.table(table).orderBy(order).collect()] for table,order in ORDER.items()}
    finally: spark.stop()

def outputs(data, out):
    aud,led,gold=[data[k] for k in ("audit","ledger","gold")]
    decisions=Counter(r["decision"] for r in aud); statuses=Counter(r["interval_status"] for r in led)
    quality=dict(raw_rows=len(aud),accepted_rows=decisions["accepted"],duplicate_rows=decisions["duplicate"],
                 superseded_rows=decisions["superseded"],quarantined_rows=decisions["quarantined"],
                 expected_intervals=len(led),missing_intervals=statuses["missing"],blocked_intervals=statuses["blocked"],
                 partial_intervals=statuses["partial"],complete_shifts=sum(r["status"]=="complete" for r in gold),total_shifts=len(gold))
    for name,rows in [("gold_shifts",gold),("silver_intervals",led),("event_audit",aud),
                      ("quarantine",[r for r in aud if r["decision"]=="quarantined"])]:
        csv_write(out/f"{name}.csv",rows[0].keys() if rows else aud[0].keys(),rows)
    studio=dict(schema_version=1,synthetic=True,shifts=gold,quality=quality,audit=aud,intervals=led)
    for name,obj in [("studio",studio),("quality_summary",quality)]:
        (out/f"{name}.json").write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
    return quality

def write_manifest(source, out):
    """Stable identity for the three source CSVs and six canonical output extracts."""
    def describe(p):
        blob=p.read_bytes()
        return {"bytes":len(blob),"sha256":hashlib.sha256(blob).hexdigest()}
    manifest={
        "fixture":"cleverstreams-production-v1","schema_version":1,"synthetic":True,
        "source_files":{p:describe(source/p) for p,_ in TABLES.values()},
        "generated_files":{f:describe(out/f) for f in (
           "event_audit.csv","gold_shifts.csv","quarantine.csv","quality_summary.json",
           "silver_intervals.csv","studio.json")},
        "grain":"hourly line-product observations; 8 expected hours per line-product-shift",
    }
    # Use factual scope from the fixture rather than hardcoding a label on custom inputs.
    with (source/TABLES["expected_intervals"][0]).open(encoding="utf-8",newline="") as f:
        schedule=list(csv.DictReader(f))
    dates=sorted({r["shift_date"] for r in schedule})
    manifest["shift_start_dates_utc"]=[dates[0],dates[-1]]
    manifest["lines"]=sorted({r["line_id"] for r in schedule})
    manifest["products"]=sorted({r["product_id"] for r in schedule})
    (out/"fixture_manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n",encoding="utf-8",newline="\n")
