"""Compare complete run costs; optionally pair sealed model evaluation reports."""
import argparse
import json
from pathlib import Path
from medsql.provenance import write_json
from medsql.training.checkpoint import verify
from medsql.retrieval.examples import manifest,read_split
import random
import statistics

def summarize(paths):
    runs=[]
    for p in paths:
        root=Path(p)
        s=json.loads((root/"summary.json").read_text())
        ck=verify(root/s["checkpoint"])
        if s["status"]!="complete" or s["start_batch"]!=0 or ck["checkpoint_id"]!=s["checkpoint_id"]: raise ValueError("require complete uninterrupted experiment")
        ident=ck["identity"]
        if any(s[k]!=ident[k] for k in ("algorithm","dataset_id","export_id","sft_checkpoint_id","base_revision","code_revision","mode","top_tables","config","device","fixture")): raise ValueError("summary provenance mismatch")
        for k in ("candidates","generated_tokens","sql_calls","optimizer_updates","optimized_tokens","attempted_groups","accepted_groups","rejected_groups","short_batches"):
            if type(s[k]) is not int or s[k]<0: raise ValueError("invalid costs")
        if s["candidates"]!=s["attempted_groups"]*s["config"]["group_size"] or s["attempted_groups"]!=s["accepted_groups"]+s["rejected_groups"] or s["generated_tokens"]>s["max_token_budget"]: raise ValueError("cost mismatch")
        runs.append(s)
    if len(runs)<2: raise ValueError("at least two experiments required")
    keys=("dataset_id","export_id","sft_checkpoint_id","base_revision","code_revision","mode","top_tables","device","quantization","fixture")
    if any(any(s[k]!=runs[0][k] for k in keys) for s in runs): raise ValueError("unmatched experiment lineage")
    cost_keys=("max_candidate_budget","max_token_budget","candidates","generated_tokens","sql_calls","optimizer_updates","optimized_tokens")
    return {"fixture":runs[0]["fixture"],"model_accuracy_measured":False,"matched":{k:len({s[k] for s in runs})==1 for k in cost_keys},"runs":[{k:s[k] for k in ("algorithm","checkpoint_id","config","elapsed_seconds","peak_cuda_bytes","exact_candidates","mixed_exact_groups","zero_variance_groups","accepted_groups","rejected_groups","short_batches",*cost_keys)} for s in runs],"limitations":"Equal ceilings do not imply equal observed cost. Training exact counts are not held-out accuracy. No automatic winner."}

def paired(base,other,dataset,replicates=2000,seed=2026):
    if not base["eligible_model_benchmark"] or not other["eligible_model_benchmark"]: raise ValueError("require complete non-fixture evaluations")
    if any(base[k]!=other[k] for k in ("dataset_id","split","mode","top_tables")) or base["dataset_id"]!=manifest(dataset)["dataset_id"]: raise ValueError("unmatched evaluations")
    a=base["generation_config"]; b=other["generation_config"]
    if not a or not b or {k:v for k,v in a.items() if k!="adapter_id"}!={k:v for k,v in b.items() if k!="adapter_id"}: raise ValueError("unmatched decoding/base")
    left={r["id"]:r for r in base["per_task"] if r["answerable"]}; right={r["id"]:r for r in other["per_task"] if r["answerable"]}
    gold={r["id"]:r["family_id"] for r in read_split(dataset,base["split"],"oracle") if r["answerability"]=="answerable"}
    if set(left)!=set(right) or set(left)!=set(gold) or not left: raise ValueError("task mismatch")
    clusters={}
    for k,p in left.items(): clusters.setdefault(gold[k],[]).append(int(right[k]["all_worlds_exact"])-int(p["all_worlds_exact"]))
    groups=list(clusters.values()); rng=random.Random(seed); samples=[]
    for _ in range(replicates):
        draw=[v for g in rng.choices(groups,k=len(groups)) for v in g]
        samples.append(100*statistics.mean(draw))
    samples.sort()
    return {"families":len(groups),"tasks":len(left),"delta_pp":100*statistics.mean(v for g in groups for v in g),"family_bootstrap_95_pp":[samples[int(.025*replicates)],samples[min(replicates-1,int(.975*replicates))]],"replicates":replicates,"seed":seed,"limitations":"Small number of correlated template families; descriptive interval, not generalization guarantee."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",action="append",required=True); p.add_argument("--output",required=True)
    a=p.parse_args()
    if Path(a.output).exists(): raise FileExistsError(a.output)
    report=summarize(a.run); write_json(a.output,report); print(report)
if __name__=="__main__": main()
