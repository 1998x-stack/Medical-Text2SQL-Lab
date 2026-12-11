import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from medsql.config import GenerationConfig
from medsql.data.generate import generate
from medsql.dataset.build import build
from medsql.retrieval.catalog import scope
from medsql.retrieval.join_graph import expand
from medsql.retrieval.prompt import Retriever,ContextOverflow
from medsql.retrieval.examples import Examples,read_split
from medsql.models.providers import FixtureProvider,DeepSeekProvider
from medsql.evals.predict import predict
from medsql.evals.evaluate import evaluate
from medsql.evals.retrieval import diagnose

class RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(); cls.root=Path(cls.tmp.name)
        cls.worlds=[cls.root/str(i) for i in range(4)]
        for i,p in enumerate(cls.worlds): generate(p,GenerationConfig(patients=20,seed=2026+i))
        cls.dataset=cls.root/"dataset"; build(cls.worlds[:2],cls.worlds[2:],cls.dataset)
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def test_catalog_and_bridge(self):
        tables,edges=expand(["rx.rp_disp","rx.yp_dim"],scope())
        self.assertIn("rx.rp_item",tables); self.assertTrue(edges)
        limited={"rx.rp_disp":["dispense_id"],"rx.yp_dim":["drug_code"]}
        self.assertEqual(expand(list(limited),limited),(list(limited),[]))
    def test_prompt_and_acl(self):
        q="统计首次糖尿病门诊诊断后30天内二甲双胍处方患者"
        r=Retriever(examples=Examples(self.dataset))
        a=r.build(q,"B0"); b=r.build(q,"B3")
        self.assertEqual(len(a["tables"]),35); self.assertLess(len(b["tables"]),35)
        self.assertEqual(b,r.build(q,"B3"))
        self.assertNotIn("gold_results",json.dumps(b["messages"]))
        self.assertNotIn("family_id",json.dumps(b["messages"]))
        acl=Retriever(examples=Examples(self.dataset),allowed={"reg.pat_mst":["city"]})
        c=acl.build("城市患者人数","B3")
        self.assertEqual(c["allowed"],{"reg.pat_mst":["city"]}); self.assertFalse(c["example_ids"]); self.assertNotIn("birth_date",json.dumps(c["messages"]))
        with self.assertRaises(ContextOverflow): Retriever(budget_bytes=1000).build(q,"B0")
    def test_train_only_index(self):
        e=Examples(self.dataset); self.assertEqual(len(e.items),105)
        forbidden={r["id"] for r in read_split(self.dataset,"test","questions")}
        self.assertFalse(set(e.items)&forbidden)
        chosen=e.select("门诊诊断患者","OP04",scope())
        self.assertTrue(all(e.items[x["id"]]["family_id"]!="OP04" for x in chosen))
        self.assertEqual(len({e.items[x["id"]]["family_id"] for x in chosen}),len(chosen))
    def test_fixture_blind_pipeline(self):
        # Predictions can run even if test gold is unavailable.
        path=self.dataset/"test"/"oracle.jsonl"; hidden=path.with_suffix(".hidden")
        path.rename(hidden)
        try: run=predict(self.dataset,"test","B3",FixtureProvider(),self.root/"pred",limit=2)
        finally: hidden.rename(path)
        self.assertTrue(run["fixture"])
        report=evaluate(self.dataset,self.root/"pred",self.worlds[2:],self.root/"eval.json")
        self.assertFalse(report["eligible_model_benchmark"]); self.assertEqual(report["test_suite_accuracy"],0)
    def test_retrieval_metrics(self):
        d=diagnose(self.dataset,"test")
        self.assertEqual(d["modes"]["B0"]["micro_table_recall"],1)
        self.assertEqual(d["modes"]["B3"]["tasks"],30)
        self.assertTrue(0<=d["modes"]["B2"]["micro_table_recall"]<=1)
    def test_deepseek_opt_in_and_mock(self):
        env={"MEDSQL_ALLOW_SYNTHETIC_BASELINE_API":"0","DEEPSEEK_API_KEY":"fake"}
        with patch.dict("os.environ",env):
            with self.assertRaises(ValueError): DeepSeekProvider()
        env["MEDSQL_ALLOW_SYNTHETIC_BASELINE_API"]="1"; env["DEEPSEEK_BASE_URL"]="https://api.deepseek.com"
        with patch.dict("os.environ",env),patch("medsql.models.providers.build_opener") as opener:
            response=opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value=json.dumps({"model":"deepseek-flash","choices":[{"finish_reason":"stop","message":{"content":"{\"status\":\"sql\",\"sql\":\"SELECT 1\"}"}}]}).encode()
            p=DeepSeekProvider(); c=p.generate([{"role":"user","content":"synthetic"}])
            self.assertEqual(c.model,"deepseek-flash")
            request=opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url,"https://api.deepseek.com/chat/completions")
            self.assertEqual(json.loads(request.data)["response_format"],{"type":"json_object"})
