"""Generate reviewable, deterministic experiment plans; never launches training."""
import argparse
from dataclasses import replace
from pathlib import Path
from .variants import ExperimentConfig,ALGORITHMS
from medsql.provenance import digest,write_json

def plan(output,base,steps=48):
    if steps<2 or steps%2: raise ValueError("steps must be positive even")
    root=Path(output); root.mkdir(parents=True,exist_ok=False)
    entries=[]
    def add(name,cfg):
        path=root/(name+".json"); write_json(path,cfg.as_dict())
        entries.append({"id":name,"config":path.name,"config_sha256":digest(cfg.as_dict()),"candidate_ceiling":cfg.steps*cfg.attempts_per_batch*cfg.group_size,"token_ceiling":cfg.steps*cfg.attempts_per_batch*cfg.group_size*cfg.max_completion,"optimizer_ceiling":cfg.steps*cfg.updates_per_group})
    for seed in (2026,2027,2028):
        for alg in ALGORITHMS:
            add(f"{alg}-{seed}",replace(base,algorithm=alg,seed=seed,steps=steps,shaped=False,beta=0 if alg=="dapo-bounded" else .01,groups_per_batch=2,attempts_per_batch=2))
    control=replace(base,algorithm="grpo",steps=steps,seed=2026,groups_per_batch=2,attempts_per_batch=2,shaped=False,beta=.01)
    add("reward-shaped",replace(control,shaped=True))
    for b in (0.,.04): add(f"beta-{b}",replace(control,beta=b))
    for g in (4,16): add(f"group-{g}",replace(control,group_size=g,steps=steps*control.group_size//g))
    add("dapo-dynamic",replace(control,algorithm="dapo-bounded",beta=0,attempts_per_batch=4,steps=steps//2))
    report={"status":"planned","entries":entries,"selection_split":"validation","final_split":"test","note":"Matched candidate/token ceilings for group and dynamic ablations, different update ceilings; actual cost measured separately. No training launched."}
    write_json(root/"manifest.json",report); return report
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--base-config",required=True); p.add_argument("--output",required=True); p.add_argument("--steps",type=int,default=48); a=p.parse_args(); print(plan(a.output,ExperimentConfig.load(a.base_config),a.steps))
if __name__=="__main__": main()
