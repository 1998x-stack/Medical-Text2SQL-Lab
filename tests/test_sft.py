import json
import tempfile
import unittest
from pathlib import Path
from medsql.config import GenerationConfig
from medsql.data.generate import generate
from medsql.dataset.build import build
from medsql.training.dataset import export,load_export
from medsql.training.collator import encode,collate
from medsql.training.config import SFTConfig
from medsql.training.sft import batch_indices,lr_multiplier
from medsql.provenance import digest
from medsql.retrieval.prompt import Retriever

class ByteTokenizer:
    eos_token_id=256
    pad_token_id=257
    def apply_chat_template(self,messages,tokenize,add_generation_prompt):
        prefix=b"system:" + messages[0]["content"].encode()+b"\nuser:"+messages[1]["content"].encode()+b"\nassistant:"
        ids=list(prefix)
        if not add_generation_prompt: ids+=list(messages[-1]["content"].encode())+[256]
        return ids
    def decode(self,ids,**kwargs): return bytes(i for i in ids if i<256).decode()

class TrainingTests(unittest.TestCase):
    def test_mask_and_padding(self):
        row={"id":"x","messages":[{"role":"system","content":"SQL"},{"role":"user","content":"统计"}],"completion":'{"status":"sql","sql":"SELECT 1"}'}
        tok=ByteTokenizer(); a=encode(tok,row,256,128)
        self.assertTrue(all(x==-100 for x in a["labels"][:a["prompt_tokens"]]))
        self.assertEqual(a["labels"][a["prompt_tokens"]:],a["input_ids"][a["prompt_tokens"]:])
        self.assertEqual(a["labels"][-1],tok.eos_token_id)
        b=encode(tok,{**row,"messages":[row["messages"][0],{"role":"user","content":"统计患者人数"}]},256,128)
        batch=collate([a,b],tok.pad_token_id)
        self.assertEqual(batch["labels"][0][-1],-100); self.assertEqual(batch["attention_mask"][0][-1],0)
        with self.assertRaises(ValueError): encode(tok,row,32,16)
        class BadTokenizer(ByteTokenizer):
            def apply_chat_template(self,*args,**kwargs):
                out=super().apply_chat_template(*args,**kwargs)
                if not kwargs["add_generation_prompt"]: out[0]=99
                return out
        with self.assertRaises(ValueError): encode(BadTokenizer(),row,256,128)
    def test_config_and_sampler(self):
        for args in ({"steps":0},{"accumulation":0},{"lr":float("nan")},{"quantization":"unknown"},{"max_length":4}):
            with self.assertRaises(ValueError): SFTConfig(**args)
        indices=batch_indices(9,2026,0,9)
        self.assertEqual(sorted(indices),list(range(9)))
        self.assertEqual(batch_indices(9,2026,2,4),batch_indices(9,2026,2,4))
        cfg=SFTConfig(steps=100)
        self.assertGreater(lr_multiplier(3,cfg),lr_multiplier(90,cfg))
    def test_train_export_without_held_out_oracles(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); worlds=[root/str(i) for i in range(4)]
            for i,p in enumerate(worlds): generate(p,GenerationConfig(patients=20,seed=2026+i))
            dataset=root/"dataset"; build(worlds[:2],worlds[2:],dataset)
            for split in ("validation","test"): (dataset/split/"oracle.jsonl").unlink()
            m=export(dataset,root/"sft","B0")
            self.assertEqual(m["count"],106)
            _,rows=load_export(root/"sft")
            self.assertTrue(all(r["split"]=="train" for r in rows))
            self.assertEqual(sum(json.loads(r["completion"])["status"]=="unanswerable" for r in rows),1)
            self.assertTrue(all("gold_results" not in r and "gold_sql" not in r for r in rows))
            # Context is exactly the P04 inference builder, not oracle schema.
            first=rows[0]; q=json.loads(first["messages"][1]["content"])["question"]
            self.assertEqual(first["messages"],Retriever().build(q,"B0",first["family_id"])["messages"])
            (root/"sft"/"train.jsonl").write_text("tampered")
            with self.assertRaises(ValueError): load_export(root/"sft")
