"""Independent expected outcomes for lifecycle, completeness, signs, and replay."""
import copy, os, random, tempfile, unittest
from collections import Counter
from pathlib import Path

from src.fixture import generate
from src.pipeline import ROOT, TABLES, inputs, outputs, spark_results, sqlite_results, write_manifest

class LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=inputs(ROOT)
        cls.result=sqlite_results(cls.source)
        cls.gold={r["shift_id"]:r for r in cls.result["gold"]}
        cls.ledger={r["interval_id"]:r for r in cls.result["ledger"]}

    def test_lineage_balances(self):
        audit=self.result["audit"]
        self.assertEqual(len(audit),133)
        self.assertEqual(Counter(r["decision"] for r in audit),dict(accepted=123,quarantined=6,duplicate=1,superseded=3))
        self.assertEqual(len({r["delivery_id"] for r in audit}),len(audit))
        self.assertEqual(Counter(r["interval_status"] for r in self.ledger.values()),
                         dict(valid=121,partial=2,missing=1,blocked=4))
        self.assertEqual(len(self.ledger),128)
        self.assertEqual(Counter(r["status"] for r in self.gold.values()),dict(complete=9,incomplete=7))

    def test_canonical_shift(self):
        row=self.gold["2026-11-02_L-A_Day"]
        self.assertEqual([row[f] for f in ["machine_units","packaged_units","net_wip_change",
          "recorded_scrap_units","cases_only_gap_units","wip_adjusted_gap_units","residual_units","downtime_minutes"]],
          [14561,14544,2,29,17,15,-14,40])

    def test_positive_and_negative_discrepancies(self):
        self.assertEqual(sorted(r["residual_units"] for r in self.gold.values() if r["residual_units"]),[-14,-4,5,9])

    def test_partial_reading_only_blocks_dependent_metrics(self):
        w=self.gold["2026-11-04_L-B_Day"]; s=self.gold["2026-11-05_L-B_Night"]
        for r in (w,s):
            self.assertEqual((r["valid_intervals"],r["accepted_intervals"],r["expected_intervals"]),(7,8,8))
        self.assertEqual(w["cases_only_gap_units"],33)
        self.assertIsNone(w["net_wip_change"]); self.assertIsNone(w["wip_adjusted_gap_units"]); self.assertIsNone(w["residual_units"])
        self.assertEqual(s["wip_adjusted_gap_units"],33); self.assertIsNone(s["recorded_scrap_units"]); self.assertIsNone(s["residual_units"])

    def test_contiguous_handoffs_match_when_observed(self):
        from datetime import timedelta
        from src.pipeline import timestamp
        for line in ("L-A","L-B"):
            rows=sorted((r for r in self.ledger.values() if r["line_id"]==line),key=lambda r:r["interval_start"])
            for a,b in zip(rows,rows[1:]):
                if timestamp(b["interval_start"])==timestamp(a["interval_start"])+timedelta(hours=1):
                    if a["wip_close_units"] is not None and b["wip_open_units"] is not None:
                        self.assertEqual(a["wip_close_units"],b["wip_open_units"],(a["interval_id"],b["interval_id"]))

    def test_absent_interval_withholds_shift_sum(self):
        row=self.gold["2026-11-05_L-A_Day"]
        self.assertEqual((row["accepted_intervals"],row["expected_intervals"]),(7,8))
        for key in ["machine_units","packaged_units","net_wip_change","recorded_scrap_units","downtime_minutes","residual_units"]:
            self.assertIsNone(row[key])
        self.assertEqual(self.ledger["2026-11-05_L-A_Day/04"]["interval_status"],"missing")

    def test_replay_conflict_and_unknown_not_double_counted(self):
        rr={r["delivery_id"]:r for r in self.result["audit"]}
        self.assertEqual(rr["D0002"]["reason"],"exact_replay")
        self.assertEqual(rr["D0133"]["reason"],"unknown_interval")
        for i in ("D0055","D0056"): self.assertEqual(rr[i]["reason"],"conflicting_latest_payloads")
        self.assertIsNone(self.ledger["2026-11-03_L-B_Day/05"]["delivery_id"])

    def test_latest_revision_wins_not_latest_arrival(self):
        iid="2026-11-03_L-A_Night/03"
        by_revision={r["revision"]:r for r in self.result["audit"] if r["interval_id"]==iid}
        self.assertGreater(by_revision[1]["received_at"],by_revision[2]["received_at"])
        self.assertEqual(self.ledger[iid]["delivery_id"],by_revision[2]["delivery_id"])

    def test_invalid_latest_has_no_fallback(self):
        iid="2026-11-04_L-A_Night/04"
        self.assertEqual({r["reason"] for r in self.result["audit"] if r["interval_id"]==iid},{"invalid_downtime","older_revision"})
        self.assertEqual(self.ledger[iid]["interval_status"],"blocked")

    def test_revision_restores_blocked_slot_on_backfill(self):
        """A new valid version resolves an ambiguous max-version key when history is rerun."""
        base=copy.deepcopy(self.source)
        event=next(r for r in base["raw_events"] if r["delivery_id"]=="D0055")
        next_event={**event,"delivery_id":"D-FIX","revision":2,"received_at":"2026-11-04T01:00:00Z"}
        base["raw_events"].append(next_event)
        out=sqlite_results(base)
        shift=next(r for r in out["gold"] if r["shift_id"]=="2026-11-03_L-B_Day")
        self.assertEqual((shift["status"],shift["valid_intervals"]),("complete",8))

    def test_issue_reasons(self):
        self.assertEqual(Counter(r["reason"] for r in self.result["audit"] if r["decision"]=="quarantined"),
          dict(conflicting_latest_payloads=2,unknown_interval=1,dimension_mismatch=1,negative_source_count=1,invalid_downtime=1))

    def test_source_order_not_semantic(self):
        source=copy.deepcopy(self.source)
        for index,r in enumerate(source.values()): random.Random(420+index).shuffle(r)
        self.assertEqual(sqlite_results(source),self.result)

    def test_rebuild_from_scratch_matches_checked_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); generate(base)
            for path,_ in TABLES.values():
                self.assertEqual((ROOT/path).read_bytes(),(base/path).read_bytes())
            outputs(sqlite_results(inputs(base)),base/"outputs")
            write_manifest(base,base/"outputs")
            for f in (base/"outputs").iterdir():
                self.assertEqual(f.read_bytes(),(ROOT/"outputs"/f.name).read_bytes(),f.name)

    def test_duplicate_expected_interval_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); generate(base)
            path=base/TABLES["expected_intervals"][0]
            s=path.read_text(); path.write_text(s+s.splitlines()[-1]+"\n")
            with self.assertRaisesRegex(ValueError,"duplicate interval_id"): inputs(base)

    @unittest.skipUnless(os.environ.get("TEST_SPARK")=="1","set TEST_SPARK=1 for local engine parity")
    def test_native_spark_matches_sqlite(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(spark_results(ROOT,Path(tmp)),self.result)
