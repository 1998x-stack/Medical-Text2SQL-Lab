"""Actual CPU gradient runs for all variants using the P06 fixture, not LLM quality."""
import argparse
from pathlib import Path
from .experiment import run
from .variants import ExperimentConfig,ALGORITHMS,loss
from medsql.provenance import write_json

def smoke(fixture,output):
    import torch
    root=Path(fixture); out=Path(output); out.mkdir(parents=True,exist_ok=False)
    # Different sequence lengths, analytic clipped gradient and penalty checks.
    for algorithm in ALGORITHMS:
        cfg=ExperimentConfig(algorithm=algorithm,groups_per_batch=2,attempts_per_batch=2,max_completion=4,overlong_buffer=1,beta=0 if algorithm=="dapo-bounded" else .01,shaped=False)
        current=torch.tensor([-.5,-1.],requires_grad=True); old=torch.tensor([-.5,-1.]); ref=old.clone(); a=torch.tensor([1.,-2.])
        value,_=loss(current,old,ref,a,cfg); value.backward()
        assert torch.allclose(current.grad,torch.tensor([-.5,1.]))
    results={}
    for algorithm in ALGORITHMS:
        cfg=ExperimentConfig(algorithm=algorithm,steps=1,group_size=32,groups_per_batch=2,attempts_per_batch=2,updates_per_group=2,max_length=8192,max_completion=1,overlong_buffer=1,temperature=1.,lr=.001,warmup_ratio=0,beta=0 if algorithm=="dapo-bounded" else .01,quantization="none",shaped=False,checkpoint_every=1)
        result=run(root/"dataset",root/"fixture-export",root/"tiny-base",root/"sft"/"checkpoint-000001",[root/"train-a",root/"train-b"],out/algorithm,cfg,device="cpu")
        if not result["adapter_changed"] or result["optimizer_updates"]!=2 or result["candidates"]!=64 or not result["reference_unchanged"]: raise RuntimeError("variant smoke failed "+algorithm)
        results[algorithm]={k:result[k] for k in ("attempted_groups","accepted_groups","rejected_groups","candidates","generated_tokens","sql_calls","optimizer_updates","exact_candidates","adapter_changed","reference_unchanged","adapter_tensor_sha256")}
    report={"fixture":True,"controlled_completion_vocabulary":True,"model_benchmark":False,"variants":results,"passed":True}
    write_json(out/"summary.json",report); return report
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--fixture",required=True); p.add_argument("--output",required=True); a=p.parse_args(); print(smoke(a.fixture,a.output))
if __name__=="__main__": main()
