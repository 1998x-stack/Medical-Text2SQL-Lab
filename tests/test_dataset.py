import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from medsql.config import GenerationConfig
from medsql.data.generate import generate
from medsql.dataset.build import build
from medsql.dataset.templates import TEMPLATES,validate_registry
from medsql.dataset.augment import augment,paraphrase

class DatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.temp.name)
        cls.worlds=[cls.root/str(i) for i in range(4)]
        for i,path in enumerate(cls.worlds): generate(path,GenerationConfig(patients=20,seed=2026+i))
        cls.out=cls.root/"dataset"
        cls.manifest=build(cls.worlds[:2],cls.worlds[2:],cls.out)

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def test_registry(self):
        validate_registry()
        self.assertEqual(len(TEMPLATES),31)

    def test_oracles_and_split(self):
        seen=set()
        for split,count in (("train",105),("validation",20),("test",30)):
            private=[json.loads(x) for x in (self.out/split/"oracle.jsonl").read_text().splitlines()]
            public=[json.loads(x) for x in (self.out/split/"questions.jsonl").read_text().splitlines()]
            self.assertEqual(len(private),count+1)
            groups={x["family_id"] for x in private}
            self.assertFalse(groups & seen); seen|=groups
            for p,t in zip(public,private):
                self.assertNotIn("gold_sql",p); self.assertNotIn("answerability",p)
                if t["answerability"]=="answerable": self.assertEqual(len(t["gold_results"]),2)
        self.assertFalse(set(self.manifest["worlds"]["train"]) & set(self.manifest["worlds"]["evaluation"]))

    def test_reject_shared_world(self):
        with self.assertRaises(ValueError): build(self.worlds[:2],self.worlds[:2],self.root/"bad")

    def test_mock_api_only_train(self):
        calls=[]
        def fake(q):
            calls.append(q); return {"question":q,"model_requested":"deepseek-flash"}
        output=self.root/"pending.json"
        self.assertEqual(augment(self.out,output,3,client=fake),3)
        data=json.loads(output.read_text())
        self.assertFalse(data["usable_for_training"])
        self.assertTrue(all(x["split"]=="train" and x["review_status"]=="pending" for x in data["proposals"]))
        self.assertEqual(len(calls),3)
        with patch.dict("os.environ",{"MEDSQL_ALLOW_SYNTHETIC_API":"0"}):
            with self.assertRaises(RuntimeError): paraphrase("合成问题")
