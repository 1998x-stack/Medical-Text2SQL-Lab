"""Paired SFT vs GRPO comparison; exact checkpoint lineage required."""
import argparse
import json
from pathlib import Path
from medsql.training.checkpoint import verify
from medsql.provenance import write_json

def compare(sft,grpo,sft_checkpoint,grpo_checkpoint):
    a=verify(sft_checkpoint); b=verify(grpo_checkpoint)
    if b["identity"].get("sft_checkpoint_id")!=a["checkpoint_id"] or b["identity"].get("algorithm") not in {"grpo-response-mean-v1","p07-grpo","p07-dr-grpo","p07-dapo-bounded","p07-reinforce-plus-plus"}: raise ValueError("wrong policy lineage")
    if not sft["eligible_model_benchmark"] or not grpo["eligible_model_benchmark"]: raise ValueError("require valid full model benchmarks")
    if any(sft[k]!=grpo[k] for k in ("dataset_id","split","mode","top_tables")): raise ValueError("context mismatch")
    x=sft["generation_config"]; y=grpo["generation_config"]
    if x["adapter_id"]!=a["checkpoint_id"] or y["adapter_id"]!=b["checkpoint_id"] or {k:v for k,v in x.items() if k!="adapter_id"}!={k:v for k,v in y.items() if k!="adapter_id"}: raise ValueError("model or decoding mismatch")
    left={p["id"]:p for p in sft["per_task"] if p["answerable"]}
    right={p["id"]:p for p in grpo["per_task"] if p["answerable"]}
    if set(left)!=set(right) or not left: raise ValueError("task mismatch")
    gains=sum(not p["all_worlds_exact"] and right[k]["all_worlds_exact"] for k,p in left.items())
    losses=sum(p["all_worlds_exact"] and not right[k]["all_worlds_exact"] for k,p in left.items())
    return {"dataset_id":sft["dataset_id"],"split":sft["split"],"mode":sft["mode"],"answerable_tasks":len(left),"sft_test_suite_accuracy":sft["test_suite_accuracy"],"grpo_test_suite_accuracy":grpo["test_suite_accuracy"],"delta_pp":100*(gains-losses)/len(left),"gains":gains,"losses":losses,"sft_run_id":sft["run_id"],"grpo_run_id":grpo["run_id"],"limitations":"descriptive paired comparison; small correlated task families"}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("sft","grpo","sft-checkpoint","grpo-checkpoint","output"): p.add_argument("--"+k,required=True)
    a=p.parse_args()
    if Path(a.output).exists(): raise FileExistsError(a.output)
    result=compare(json.loads(Path(a.sft).read_text()),json.loads(Path(a.grpo).read_text()),a.sft_checkpoint,a.grpo_checkpoint)
    write_json(a.output,result); print(result)
if __name__=="__main__": main()
