"""Paired comparison of actual full-split base and adapter evaluation reports."""
import argparse
import json
from pathlib import Path
from medsql.provenance import write_json

def compare(base,sft):
    if not base["eligible_model_benchmark"] or not sft["eligible_model_benchmark"]: raise ValueError("require complete, non-fixture, valid actual model runs")
    keys=("dataset_id","split","mode","top_tables")
    if any(base[k]!=sft[k] for k in keys): raise ValueError("unmatched benchmark context")
    b=base["generation_config"]; s=sft["generation_config"]
    if not b or not s or b["adapter_id"] is not None or not s["adapter_id"]: raise ValueError("require local base and SFT adapter")
    if {k:v for k,v in b.items() if k!="adapter_id"}!={k:v for k,v in s.items() if k!="adapter_id"}: raise ValueError("unmatched model/decoding configuration")
    left={p["id"]:p for p in base["per_task"] if p["answerable"]}
    right={p["id"]:p for p in sft["per_task"] if p["answerable"]}
    if set(left)!=set(right) or not left: raise ValueError("task mismatch")
    gains=sum(not p["all_worlds_exact"] and right[k]["all_worlds_exact"] for k,p in left.items())
    losses=sum(p["all_worlds_exact"] and not right[k]["all_worlds_exact"] for k,p in left.items())
    return {"dataset_id":base["dataset_id"],"split":base["split"],"mode":base["mode"],"answerable_tasks":len(left),"base_test_suite_accuracy":base["test_suite_accuracy"],"sft_test_suite_accuracy":sft["test_suite_accuracy"],"delta_pp":100*(gains-losses)/len(left),"gains":gains,"losses":losses,"base_run_id":base["run_id"],"sft_run_id":sft["run_id"],"limitations":"Descriptive paired comparison; small correlated template benchmark, no causal claim or confidence interval."}
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--base",required=True); p.add_argument("--sft",required=True); p.add_argument("--output",required=True); a=p.parse_args()
    if Path(a.output).exists(): raise FileExistsError(a.output)
    result=compare(json.loads(Path(a.base).read_text()),json.loads(Path(a.sft).read_text())); write_json(a.output,result); print(result)
if __name__=="__main__": main()
