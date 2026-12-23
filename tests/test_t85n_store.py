"""Offline session-store regression tests using synthetic records."""
import tempfile
import unittest
from pathlib import Path
import sqlite3
import json

import t85n_store as store
import t85n_import as ingest


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "trip.db"
        store.create_store(self.db)
        store.create_session(self.db, "trip-a", "simulated", "fixture A", 0)
        store.create_session(self.db, "trip-b", "recorded", "operator supplied", 0)

    def sample(self, time, value, *, unit="rpm", signal="fixture.speed",
               definition="operator", channel="bus_a", sequence=0):
        return {"timestamp_ms":time,"signal":signal,"unit":unit,"value":value,
                "channel":channel,"sequence":sequence,"definition":definition}

    def test_schema_and_metadata_are_idempotent(self):
        store.create_store(self.db)
        again = store.create_session(self.db,"trip-a","simulated","fixture A",0)
        self.assertEqual(again["source"],"simulated")
        with self.assertRaises(ValueError):
            store.create_session(self.db,"trip-a","recorded","fixture A",0)
        with self.assertRaises(ValueError):
            store.create_session(self.db,"../outside","simulated","fixture",0)
        with self.assertRaises(ValueError):
            store.create_session(self.db,"unknown","live","fixture",0)

    def test_existing_database_and_missing_read_are_preserved(self):
        other=self.root/"other.db"
        with sqlite3.connect(other) as conn:
            conn.execute("CREATE TABLE unrelated(v INTEGER)")
        with self.assertRaises(ValueError):
            store.create_store(other)
        with sqlite3.connect(other) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0],0)
        missing=self.root/"missing.db"
        with self.assertRaises(sqlite3.Error):
            store.storage_health(missing)
        self.assertFalse(missing.exists())

    def test_batch_is_atomic_and_retries_are_idempotent(self):
        first=self.sample(50,100)
        self.assertEqual(store.append_samples(self.db,"trip-a",[first]),1)
        self.assertEqual(store.append_samples(self.db,"trip-a",[first]),0)
        with self.assertRaises(ValueError):
            store.append_samples(self.db,"trip-a",[self.sample(70,200),self.sample(50,999)])
        self.assertEqual(store.session_summary(self.db,"trip-a")["sample_count"],1)
        for value in (float("nan"),float("inf"),True,10**400):
            with self.assertRaises(ValueError):
                store.append_samples(self.db,"trip-a",[self.sample(55,50),self.sample(60,value)])
        self.assertEqual(store.session_summary(self.db,"trip-a")["sample_count"],1)
        self.assertEqual(store.append_samples(self.db,"trip-a",[self.sample(50,100,sequence=1)]),1)

    def test_bounds_snapshot_coverage_and_provenance(self):
        rows=[self.sample(10,100),self.sample(20,200),self.sample(30,300),
              self.sample(30,12,signal="fixture.voltage",unit="V",channel="bus_b")]
        store.append_samples(self.db,"trip-a",rows)
        result=store.query_signals(self.db,"trip-a","fixture.speed",10,30,2)
        self.assertTrue(result["truncated"])
        self.assertEqual([s["value"] for s in result["samples"]],[100,200])
        self.assertEqual(result["session"]["source"],"simulated")
        self.assertFalse(result["hardware_validated"])
        with self.assertRaises(ValueError):
            store.query_signals(self.db,"trip-a",limit=100000)
        with self.assertRaises(ValueError):
            store.query_signals(self.db,"trip-a",start_ms=20,end_ms=10)
        snapshot=store.session_snapshot(self.db,"trip-a")
        self.assertEqual({r["signal"]:r["value"] for r in snapshot["samples"]},
                         {"fixture.speed":300,"fixture.voltage":12})
        coverage=store.capture_status(self.db,"trip-a")
        self.assertEqual({c["channel"]:c["decoded_samples"] for c in coverage["channels"]},
                         {"bus_a":3,"bus_b":1})
        self.assertEqual(len(store.list_sessions(self.db,source="simulated")["sessions"]),1)
        self.assertEqual(store.storage_health(self.db,source="simulated")["samples"],4)
        self.assertEqual(store.storage_health(self.db,source="recorded")["samples"],0)

    def test_comparison_preserves_units_definitions_and_source(self):
        store.create_session(self.db,"trip-c","simulated","fixture C",0)
        store.append_samples(self.db,"trip-a",[self.sample(10,100),self.sample(20,200),
                                               self.sample(30,20,unit="m/s"),
                                               self.sample(40,15,definition="reference2")])
        store.append_samples(self.db,"trip-c",[self.sample(10,180)])
        diff=store.compare_sessions(self.db,"trip-a","trip-c","fixture.speed")
        equal=[g for g in diff["groups"] if g["unit"]=="rpm" and g["definition"]=="operator"][0]
        self.assertEqual(equal["delta_mean"],30)
        self.assertEqual(sum(g["delta_mean"] is None for g in diff["groups"]),2)
        store.append_samples(self.db,"trip-b",[self.sample(10,180)])
        other=store.compare_sessions(self.db,"trip-a","trip-b","fixture.speed",unit="rpm")
        self.assertFalse(other["same_provenance"])
        self.assertTrue(all(g["delta_mean"] is None for g in other["groups"]))

    def test_recorded_dtcs_empty_is_unknown_and_retries_safe(self):
        result=store.read_dtcs(self.db,"trip-a")
        self.assertFalse(result["observations_present"])
        self.assertIn("unknown",result["interpretation"])
        row={"timestamp_ms":3,"code":"P0000","status":"observed","channel":"synthetic"}
        self.assertEqual(store.append_dtcs(self.db,"trip-a",[row]),1)
        self.assertEqual(store.append_dtcs(self.db,"trip-a",[row]),0)
        self.assertEqual(store.read_dtcs(self.db,"trip-a")["dtcs"][0]["status"],"observed")
        with self.assertRaises(ValueError):
            store.append_dtcs(self.db,"trip-a",[{"timestamp_ms":4,"code":"BAD","channel":"synthetic"}])

    def test_declared_dbc_scaling_and_definition_hash(self):
        dbc=self.root/"fixture.dbc"
        dbc.write_text('VERSION "Synthetic fixture"\n\nNS_ :\n\nBS_:\n\nBU_: Fixture\n\n'
                       'BO_ 100 BenchOnly: 2 Fixture\n'
                       ' SG_ Measurement : 0|16@1+ (0.25,-5) [-5|16378.75] "degC" Fixture\n',
                       encoding="ascii")
        decoder=ingest.DbcDecoder(dbc)
        frame={"arbitration_id":100,"data_hex":"4000","timestamp_ms":2,"channel":"synthetic",
               "extended":False}
        rows,unknown=decoder.decode_records([frame,{**frame,"arbitration_id":101}])
        self.assertEqual(unknown,1)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["value"],11)
        self.assertEqual(rows[0]["unit"],"degC")
        self.assertEqual(rows[0]["signal"],"BenchOnly.Measurement")
        self.assertRegex(rows[0]["definition"],r"^dbc:[0-9a-f]{64}$")
        with self.assertRaises(ValueError):
            decoder.decode({**frame,"data_hex":"00"})
        with self.assertRaises(ValueError):
            decoder.decode({**frame,"data_hex":"abcd123"})
        self.assertEqual(store.append_samples(self.db,"trip-a",rows),1)
        self.assertEqual(store.query_signals(self.db,"trip-a")["samples"][0]["unit"],"degC")

    def test_parquet_export_preserves_metadata_and_existing_file(self):
        import pyarrow.parquet as pq
        store.append_samples(self.db,"trip-a",[self.sample(15,123)])
        output=self.root/"out.parquet"
        receipt=ingest.export_parquet(self.db,"trip-a",output)
        self.assertEqual(receipt["rows"],1)
        table=pq.read_table(output)
        self.assertEqual(table.to_pylist()[0]["source"],"simulated")
        self.assertEqual(table.to_pylist()[0]["value"],123)
        self.assertEqual(table.schema.metadata[b"hardware_validated"],b"false")
        before=output.read_bytes()
        with self.assertRaises(FileExistsError):
            ingest.export_parquet(self.db,"trip-a",output)
        self.assertEqual(output.read_bytes(),before)
        empty=self.root/"empty.parquet"
        self.assertEqual(ingest.export_parquet(self.db,"trip-b",empty)["rows"],0)
        self.assertEqual(pq.read_table(empty).num_rows,0)

    def test_jsonl_invalid_and_object_only(self):
        path=self.root/"input.jsonl"
        path.write_text(json.dumps(self.sample(1,10))+"\n",encoding="utf-8")
        self.assertEqual(len(ingest.read_jsonl(path)),1)
        path.write_text("[]\n",encoding="utf-8")
        with self.assertRaises(ValueError):
            ingest.read_jsonl(path)


if __name__=="__main__":
    unittest.main()
