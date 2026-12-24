#!/usr/bin/env python3
"""Rebuild the demonstration from checked-in bronze + reference CSVs."""
import argparse, json, tempfile
from pathlib import Path
from src.fixture import generate
from src.pipeline import ROOT, inputs, outputs, spark_results, sqlite_results, write_manifest

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine",choices=["sqlite","spark","both"],default="sqlite",help="both fails unless all audit, interval, and shift rows match")
    parser.add_argument("--regenerate",action="store_true",help="overwrite this fixture's three source CSV files with the deterministic generator")
    parser.add_argument("--input-root",type=Path,default=ROOT,help="root containing data/bronze and data/reference")
    parser.add_argument("--output-dir",type=Path,default=ROOT/"outputs")
    args=parser.parse_args()
    source=args.input_root.resolve()
    if args.regenerate: generate(source)
    validated=inputs(source)
    if args.engine!="spark": result=sqlite_results(validated)
    if args.engine!="sqlite":
        with tempfile.TemporaryDirectory() as t:
            other=spark_results(source,Path(t))
        if args.engine=="both":
            for name in result:
                if result[name]!=other[name]: raise SystemExit(f"FAIL: engines differ on {name}")
            print("PASS: SQLite == PySpark for ordered audit, silver ledger and gold shift rows.")
        result=other
    quality=outputs(result,args.output_dir)
    write_manifest(source,args.output_dir)
    print(json.dumps(quality,sort_keys=True))

if __name__=="__main__": main()
