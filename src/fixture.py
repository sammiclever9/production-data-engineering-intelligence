"""Generate the fixed, invented four-day lesson; no employer or client records used."""
from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAW = ["delivery_id","received_at","interval_id","revision","line_id","product_id","machine_units","case_count","wip_open_units","wip_close_units","recorded_scrap_units","downtime_minutes"]
INTERVALS = ["interval_id","shift_id","shift_date","line_id","product_id","shift_name","interval_start","duration_minutes"]
PRODUCTS = ["product_id","units_per_case"]

def csv_write(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f,fields,lineterminator="\n")
        w.writeheader(); w.writerows(rows)

def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

def generate(base: Path):
    expected, events = [], []
    def emit(r):
        events.append(dict(r,delivery_id=f"D{len(events)+1:04d}"))
    for d in range(4):
        for li,(line,product,size) in enumerate([("L-A","P-48",48),("L-B","P-72",72)]):
            for s,(shift,hour) in enumerate([("Day",6),("Night",22)]):
                start=datetime(2026,11,2,hour,tzinfo=timezone.utc)+timedelta(days=d)
                date=start.date().isoformat(); key=f"{date}_{line}_{shift}"
                wip=18+li*5-s+d  # contiguous night-to-day boundary stocks agree
                for i in range(8):
                    t=start+timedelta(hours=i); iid=f"{key}/{i+1:02}"
                    expected.append(dict(zip(INTERVALS,[iid,key,date,line,product,shift,iso(t),60])))
                    down=(d*6+li*3+s+i*3)%11
                    cases=42+d*2+li*3+s-down+i%3
                    delta=[5,-4,7,-3,2,-1,-5,1][(i+d+s)%8]
                    scrap=1+((3*i+d+s)%7)
                    # Deliberately nonzero signed discrepancies on selected hours.
                    drift=(-14 if (d,li,s,i)==(0,0,0,2) else
                           9 if (d,li,s,i)==(0,1,0,4) else
                           -4 if (d,li,s,i)==(1,1,1,1) else 0)
                    r=dict(zip(RAW[1:],[iso(t+timedelta(minutes=65)),iid,1,line,product,cases*size+delta+scrap+drift,cases,wip,wip+delta,scrap,down]))
                    wip+=delta
                    k=(d,li,s,i)
                    if k==(3,0,0,3): continue # a scheduled hour never landed
                    if k==(2,1,0,2): r["wip_close_units"]=None
                    if k==(3,1,1,6): r["recorded_scrap_units"]=None
                    if k==(1,0,0,5): r["case_count"]=-2 # invalid sign
                    if k==(3,1,0,4): r["product_id"]="P-UNKNOWN" # bad dimension
                    if k==(1,0,1,2): # newer revision then stale arrival
                        emit(dict(r,revision=2,received_at=iso(t+timedelta(hours=4)),case_count=r["case_count"]))
                        emit(dict(r,received_at=iso(t+timedelta(hours=6)),case_count=r["case_count"]-1))
                        continue
                    if k==(2,0,1,3): # invalid newest; no fallback to stale valid
                        emit(r); emit(dict(r,revision=2,received_at=iso(t+timedelta(hours=3)),downtime_minutes=78)); continue
                    emit(r)
                    if k==(0,0,0,0): emit(dict(r,received_at=iso(t+timedelta(minutes=70))))
                    if k==(1,1,0,4): emit(dict(r,machine_units=r["machine_units"]+1,received_at=iso(t+timedelta(minutes=67))))
                    if k==(2,0,0,1): emit(dict(r,revision=2,machine_units=r["machine_units"]+5,received_at=iso(t+timedelta(days=1))))
    emit(dict(events[0],interval_id="UNSCHEDULED/01",line_id="L-UNKNOWN"))
    # Source order intentionally does not define version precedence.
    events.sort(key=lambda a:(a["received_at"],a["delivery_id"]))
    csv_write(base/"data/reference/products.csv",PRODUCTS,[{"product_id":"P-48","units_per_case":48},{"product_id":"P-72","units_per_case":72}])
    csv_write(base/"data/reference/expected_intervals.csv",INTERVALS,expected)
    csv_write(base/"data/bronze/production_events.csv",RAW,events)
