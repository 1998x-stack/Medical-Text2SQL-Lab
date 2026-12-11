import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from medsql.config import GenerationConfig
from medsql.data.schema import TABLES, DOMAINS, LINKS, ddl
from medsql.data.generate import generate
from medsql.data.audit import audit

class DatabaseTests(unittest.TestCase):
    def test_schema_registry_and_export(self):
        self.assertEqual(len(DOMAINS),8)
        self.assertEqual(len(TABLES),35)
        self.assertEqual(sum(map(len,TABLES.values())),152)
        self.assertEqual(len(LINKS),44)
        for db in DOMAINS:
            self.assertEqual((Path(__file__).resolve().parents[1]/"database"/"ddl"/(db+".sql")).read_text(encoding="utf-8"),ddl(db))

    def test_determinism_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); cfg=GenerationConfig(patients=20)
            a=generate(root/"a",cfg); b=generate(root/"b",cfg)
            self.assertEqual(a["canonical_sha256"],b["canonical_sha256"])
            self.assertEqual(a["snapshot_id"],b["snapshot_id"])
            c=generate(root/"c",GenerationConfig(patients=20,seed=2027))
            self.assertNotEqual(a["snapshot_id"],c["snapshot_id"])
            with self.assertRaises(FileExistsError): generate(root/"a",cfg)

    def test_smoke_and_boundary(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"snapshot"
            manifest=generate(root,GenerationConfig())
            report=audit(root)
            self.assertTrue(report["passed"])
            self.assertEqual(report["table_count"],35)
            self.assertEqual(report["table_counts"]["reg.pat_mst"],200)
            self.assertEqual(manifest["canonical_sha256"],report["canonical_sha256"])
            with sqlite3.connect(root/"op.sqlite") as con:
                self.assertEqual(con.execute("SELECT MIN(diag_dt) FROM mz_zd WHERE pid='P0000001' AND diag_code='E11'").fetchone()[0],"2024-12-31")
            with sqlite3.connect(root/"rx.sqlite") as con:
                dates=con.execute("SELECT rx_date FROM rp_rx WHERE pid='P0000001' ORDER BY rx_date").fetchall()
                self.assertEqual(dates,[("2024-12-31",),("2025-01-01",),("2025-01-29",),("2025-01-30",)])

    def test_cross_db_orphan_is_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"snapshot"
            generate(root,GenerationConfig(patients=20))
            with sqlite3.connect(root/"op.sqlite") as con:
                con.execute("UPDATE mz_jz SET pid='BROKEN' WHERE visit_id=1")
            result=audit(root)
            self.assertFalse(result["passed"])
            self.assertTrue(any("op.mz_jz.pid -> reg.pat_mst.pid"==x["check"] for x in result["failures"]))
