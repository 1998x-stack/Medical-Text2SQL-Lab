"""One-command offline P01–P03 smoke pipeline (no model, no external API)."""
import argparse
from pathlib import Path
from medsql.config import GenerationConfig
from medsql.data.generate import generate
from medsql.dataset.build import build
from medsql.provenance import write_json
from medsql.verifier.preflight import run

def bootstrap(output,patients=200,seed=2026,all_tasks=True):
    root=Path(output).absolute()
    # A failed run remains available for investigation and cannot be overwritten.
    root.mkdir(parents=True,exist_ok=False)
    paths=[root/name for name in ("train-a","train-b","eval-a","eval-b")]
    snapshots=[generate(path,GenerationConfig(patients=patients,seed=seed+i)) for i,path in enumerate(paths)]
    dataset=build(paths[:2],paths[2:],root/"dataset")
    reports={}
    for split,worlds in (("train",paths[:2]),("validation",paths[2:]),("test",paths[2:])):
        report=run(root/"dataset",worlds,split,all_tasks=all_tasks)
        write_json(root/(split+"-preflight.json"),report)
        reports[split]=report
    summary={"synthetic":True,"patients_per_world":patients,"seed":seed,"dataset_id":dataset["dataset_id"],"snapshots":[{"id":s["snapshot_id"],"rows":s["row_count"]} for s in snapshots],"splits":dataset["splits"],"reference_tasks_checked":sum(r["oracle_count"] for r in reports.values()),"mutants_checked":sum(len(r["mutants"]) for r in reports.values()),"mutants_killed":sum(sum(m["killed"] for m in r["mutants"]) for r in reports.values()),"passed":all(r["passed"] for r in reports.values()),"all_tasks":all_tasks}
    write_json(root/"summary.json",summary)
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True); p.add_argument("--patients",type=int,default=200); p.add_argument("--seed",type=int,default=2026)
    p.add_argument("--representatives-only",action="store_true")
    a=p.parse_args()
    result=bootstrap(a.output,a.patients,a.seed,not a.representatives_only)
    print(result)
    raise SystemExit(0 if result["passed"] else 1)

if __name__=="__main__": main()
