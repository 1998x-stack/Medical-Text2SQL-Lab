"""Rebuild P04 contexts and bind train-only reward oracles to the P05 export."""
from medsql.retrieval.examples import manifest,read_split,Examples
from medsql.retrieval.prompt import Retriever
from medsql.training.dataset import load_export
from medsql.provenance import digest

def load_tasks(dataset,export_dir,sft_identity):
    dm=manifest(dataset); em,rows=load_export(export_dir)
    if em["dataset_id"]!=dm["dataset_id"] or sft_identity["dataset_id"]!=dm["dataset_id"] or sft_identity["export_id"]!=em["export_id"]: raise ValueError("SFT/data provenance mismatch")
    if em["mode"]!=sft_identity["mode"] or em["top_tables"]!=sft_identity["top_tables"]: raise ValueError("context mismatch")
    qs={q["id"]:q for q in read_split(dataset,"train","questions")}
    gold={t["id"]:t for t in read_split(dataset,"train","oracle")}
    if set(qs)!=set(gold): raise ValueError("train IDs mismatch")
    retriever=Retriever(examples=Examples(dataset) if em["mode"]=="B3" else None,top_tables=em["top_tables"])
    tasks=[]
    for row in rows:
        q=qs[row["id"]]; t=gold[row["id"]]
        if any(t[k]!=q[k] for k in ("question","family_id","split","snapshot_ids")) or set(q["snapshot_ids"])!=set(dm["worlds"]["train"]) or digest(t["gold_results"])!=t["oracle_digest"]: raise ValueError("invalid train oracle")
        ctx=retriever.build(q["question"],em["mode"],q["family_id"])
        if ctx["prompt_sha256"]!=row["prompt_sha256"]: raise ValueError("prompt drift")
        tasks.append({"task":t,"messages":ctx["messages"],"prompt_sha256":ctx["prompt_sha256"],"allowed":ctx["allowed"]})
    if not tasks: raise ValueError("no RL tasks")
    return dm,em,tasks

class ScopedVerifier:
    def __init__(self,verifier,allowed):
        self.verifier=verifier; self.allowed=allowed
    def healthy(self,ids): return self.verifier.healthy(ids)
    def execute(self,sid,sql): return self.verifier.execute(sid,sql,allowed=self.allowed)
