import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess
from medsql.config import GenerationConfig
from medsql.data.generate import generate
from medsql.dataset.build import build
from medsql.verifier.supervisor import Verifier,Budget
from medsql.verifier.comparator import compare
from medsql.verifier.reward import score,score_group
from medsql.verifier.preflight import run,load_tasks,completion

class ComparatorTests(unittest.TestCase):
    def test_duplicates_and_order(self):
        a={"columns":1,"rows":[[1],[1],[2]]}; b={"columns":1,"rows":[[1],[2],[2]]}
        self.assertAlmostEqual(compare(a,b,"rows")["partial"],2/3)
        self.assertFalse(compare(a,b,"rows")["exact"])
        self.assertTrue(compare({"columns":1,"rows":[[2],[1],[1]]},a,"rows")["exact"])
        self.assertFalse(compare({"columns":1,"rows":[[2],[1],[1]]},a,"ordered")["exact"])
    def test_types_and_empty(self):
        self.assertFalse(compare({"columns":1,"rows":[[0]]},{"columns":1,"rows":[[None]]},"scalar_real")["exact"])
        self.assertFalse(compare({"columns":2,"rows":[]},{"columns":1,"rows":[]},"rows")["exact"])
        self.assertTrue(compare({"columns":1,"rows":[]},{"columns":1,"rows":[]},"rows")["exact"])

class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(); root=Path(cls.temp.name)
        cls.paths=[root/str(i) for i in range(4)]
        for i,p in enumerate(cls.paths): generate(p,GenerationConfig(patients=20,seed=2026+i))
        cls.dataset=root/"dataset"; build(cls.paths[:2],cls.paths[2:],cls.dataset)
        cls.v=Verifier(cls.paths); cls.sid=next(iter(cls.v.worlds))
    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def test_policy(self):
        for sql in ("DELETE FROM reg.pat_mst","ATTACH DATABASE '/tmp/other' AS z","SELECT load_extension('x')","PRAGMA database_list","WITH x AS (SELECT 1) DELETE FROM reg.pat_mst","SELECT name FROM reg.sqlite_master","SELECT 1; SELECT 2","SELECT random()"):
            self.assertNotEqual(self.v.execute(self.sid,sql)["status"],"OK",sql)
        self.assertEqual(self.v.execute(self.sid,"SELECT pid FROM reg.pat_mst",allowed={"reg.pat_mst":["city"]})["status"],"POLICY")
        self.assertEqual(self.v.execute(self.sid,"SELECT city FROM reg.pat_mst",allowed={"reg.pat_mst":["city"]})["status"],"OK")
    def test_timeout_and_recovery(self):
        v=Verifier(self.paths[:1],Budget(soft_seconds=.03,hard_seconds=2,max_rows=10))
        sql="WITH RECURSIVE x(n) AS (VALUES(1) UNION ALL SELECT n+1 FROM x WHERE n<100000000) SELECT SUM(n) FROM x"
        self.assertEqual(v.execute(self.sid,sql)["status"],"QUERY_BUDGET")
        self.assertEqual(v.execute(self.sid,"SELECT COUNT(*) FROM reg.pat_mst")["status"],"OK")
        self.assertEqual(v.execute(self.sid,"SELECT pid FROM reg.pat_mst")["status"],"TRUNCATED")
        with patch("medsql.verifier.supervisor.subprocess.run",side_effect=subprocess.TimeoutExpired("worker",2)):
            self.assertEqual(v.execute(self.sid,"SELECT 1")["detail"],"hard_timeout")
    def test_reward_and_group(self):
        t=load_tasks(self.dataset,"train")[0]
        good=score(t,completion(t["gold_sql"]),self.v)
        bad=score(t,completion("SELECT -1"),self.v)
        self.assertTrue(good["exact"]); self.assertFalse(bad["exact"])
        self.assertGreaterEqual(good["reward"],3.0); self.assertLessEqual(bad["reward"],.37)
        empty=Verifier([])
        self.assertFalse(score_group(t,[completion(t["gold_sql"])],empty)["valid"])
        broken={**t,"oracle_digest":"invalid"}
        self.assertEqual(score(broken,completion(t["gold_sql"]),self.v)["status"],"ORACLE_ERROR")
    def test_mutants_and_reference_preflight(self):
        for split in ("train","validation","test"):
            report=run(self.dataset,self.paths,split)
            self.assertTrue(report["passed"],report)
            self.assertTrue(all(m["killed"] for m in report["mutants"]))
    def test_tamper(self):
        v=Verifier(self.paths[:1])
        path=self.paths[0]/"reg.sqlite"
        original=path.read_bytes()
        try:
            with sqlite3.connect(path) as con: con.execute("UPDATE pat_mst SET city='changed' WHERE pid='P0000001'")
            self.assertEqual(v.execute(self.sid,"SELECT 1")["status"],"INFRA_ERROR")
        finally: path.write_bytes(original)
