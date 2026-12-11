"""Known-answer and selected semantic mutant validation."""
import argparse
import json
from pathlib import Path
from medsql.provenance import file_hash,write_json
from .supervisor import Verifier
from .reward import score

def load_tasks(dataset,split):
    root=Path(dataset)
    manifest=json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    path=root/split/"oracle.jsonl"
    if file_hash(path)!=manifest["files"][split+"/oracle.jsonl"]: raise ValueError("oracle file digest mismatch")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

def completion(sql): return json.dumps({"status":"sql","sql":sql})

def mutants(tasks):
    by_id={t["id"]:t for t in tasks}
    if "OP04-01" in by_id:
        t=by_id["OP04-01"]; yield "dedup",t,t["gold_sql"].replace("COUNT(DISTINCT z.pid)","COUNT(z.pid)")
    if "DM02-02" in by_id:
        t=by_id["DM02-02"]
        yield "first_diagnosis",t,t["gold_sql"].replace("AND d.is_gdm=0 GROUP BY", "AND d.is_gdm=0 AND substr(z.diag_dt,1,4)='2025' GROUP BY")
        yield "day30",t,t["gold_sql"].replace("r.rx_date<date","r.rx_date<=date")
    if "RX03-01" in by_id:
        t=by_id["RX03-01"]; yield "dispense",t,t["gold_sql"].replace("AND d.status='COMPLETED'","")
    if "FIN03-01" in by_id:
        t=by_id["FIN03-01"]
        yield "fanout",t,"SELECT f.fee_id,ROUND(COALESCE(SUM(p.amount),0),2),ROUND(COALESCE(SUM(CASE WHEN c.status='APPROVED' THEN c.covered_amount ELSE 0 END),0),2) FROM fin.fee_order f LEFT JOIN fin.fee_pay p USING(fee_id) LEFT JOIN fin.claim c USING(fee_id) WHERE f.fee_id<=5 GROUP BY f.fee_id"

def run(dataset,paths,split,all_tasks=False):
    tasks=load_tasks(dataset,split); v=Verifier(paths)
    required={s for t in tasks for s in t["snapshot_ids"]}
    if not required<=set(v.worlds): raise ValueError("missing required worlds")
    selected=tasks if all_tasks else [t for t in tasks if t["id"].endswith("-01") or t["answerability"]=="unanswerable"]
    results=[]
    for t in selected:
        c=completion(t["gold_sql"]) if t["answerability"]=="answerable" else json.dumps({"status":"unanswerable","reason":t["reason"]})
        s=score(t,c,v)
        results.append({"id":t["id"],"passed":s["valid"] and s["exact"],"status":s["status"]})
    mutation=[]
    for name,t,sql in mutants(tasks):
        s=score(t,completion(sql),v)
        mutation.append({"id":name,"killed":s["valid"] and s["status"]=="OK" and not s["exact"],"status":s["status"]})
    return {"split":split,"oracle_count":len(results),"results":results,"mutants":mutation,"passed":all(x["passed"] for x in results) and all(x["killed"] for x in mutation)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",required=True); p.add_argument("--db",action="append",required=True)
    p.add_argument("--split",choices=["train","validation","test"],required=True); p.add_argument("--all",action="store_true")
    p.add_argument("--output",required=True); a=p.parse_args()
    report=run(a.dataset,a.db,a.split,a.all); write_json(a.output,report)
    print(report); raise SystemExit(0 if report["passed"] else 1)

if __name__=="__main__": main()
