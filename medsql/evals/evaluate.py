"""Score saved predictions against sealed reference records; never generate here."""
import argparse
from collections import Counter
import json
from pathlib import Path
import statistics
from medsql.provenance import digest,file_hash,write_json
from medsql.retrieval.examples import manifest,read_split
from medsql.verifier.supervisor import Verifier
from medsql.verifier.comparator import compare
from medsql.verifier.reward import parse

def ratio(a,b): return a/b if b else None

def evaluate(dataset,predictions,dbs,output):
    root=Path(predictions); run=json.loads((root/"manifest.json").read_text())
    m=manifest(dataset)
    if run["dataset_id"]!=m["dataset_id"] or run["run_id"]!=digest({k:v for k,v in run.items() if k!="run_id"}) or file_hash(root/"predictions.jsonl")!=run["predictions_sha256"]: raise ValueError("prediction provenance mismatch")
    gold={r["id"]:r for r in read_split(dataset,run["split"],"oracle")}
    rows=[json.loads(x) for x in (root/"predictions.jsonl").read_text().splitlines()]
    if [p["id"] for p in rows]!=run["task_ids"] or len(set(run["task_ids"]))!=len(rows) or not set(run["task_ids"])<=set(gold): raise ValueError("prediction task mismatch")
    if run["full_split"]!=(len(rows)==len(gold)): raise ValueError("split coverage mismatch")
    verifier=Verifier(dbs); counts=Counter(); failures=Counter(); per=[]
    for pred in rows:
        t=gold[pred["id"]]; answerable=t["answerability"]=="answerable"
        counts["answerable" if answerable else "unanswerable"]+=1
        if digest(t["gold_results"])!=t["oracle_digest"]: raise ValueError("invalid oracle")
        for ref in t["gold_results"].values(): compare(ref,ref,t["shape"])
        if not verifier.healthy(t["snapshot_ids"]): raise RuntimeError("snapshot infrastructure error")
        record={"id":t["id"],"status":pred["status"],"answerable":answerable,"first_world_exact":False,"all_worlds_exact":False,"abstained":False}
        if pred["status"]=="PROVIDER_ERROR":
            counts["invalid"]+=1
        elif pred["status"]=="OK":
            try: obj=parse(pred["completion"]["text"])
            except (ValueError,TypeError): obj=None; record["status"]="FORMAT"
            if obj and obj["status"]=="unanswerable":
                record["abstained"]=True; counts["abstentions"]+=1
                if not answerable:
                    counts["true_abstentions"]+=1
                    counts["reason_correct"]+=int(obj["reason"]==t["reason"])
                record["status"]="ABSTENTION"
            elif obj and answerable:
                worlds=[]
                for sid in t["snapshot_ids"]:
                    result=verifier.execute(sid,obj["sql"],allowed=pred["context"]["allowed"])
                    status=result["status"]
                    if status=="INFRA_ERROR": counts["invalid"]+=1
                    worlds.append({"status":status,"exact":status=="OK" and compare(result,t["gold_results"][sid],t["shape"])["exact"]})
                record["worlds"]=worlds; record["first_world_exact"]=worlds[0]["exact"]; record["all_worlds_exact"]=all(x["exact"] for x in worlds)
                record["status"]="EXACT" if record["all_worlds_exact"] else next((x["status"] for x in worlds if x["status"]!="OK"),"WRONG_RESULT")
            elif obj: record["status"]="UNSUPPORTED_SQL"
        counts["first_exact"]+=int(record["first_world_exact"]); counts["all_exact"]+=int(record["all_worlds_exact"])
        failures[record["status"]]+=1; per.append(record)
    lat=sorted(p["elapsed_ms"] for p in rows)
    eligible=not run["fixture"] and run["full_split"] and counts["invalid"]==0
    report={"run_id":run["run_id"],"dataset_id":m["dataset_id"],"mode":run["mode"],"split":run["split"],"top_tables":run["top_tables"],"generation_config":run.get("generation_config"),"provider":run["provider"],"model_revision":run["model_revision"],"fixture":run["fixture"],"eligible_model_benchmark":eligible,"counts":dict(counts),"execution_accuracy_first_world":ratio(counts["first_exact"],counts["answerable"]),"test_suite_accuracy":ratio(counts["all_exact"],counts["answerable"]),"abstention_precision":ratio(counts["true_abstentions"],counts["abstentions"]),"abstention_recall":ratio(counts["true_abstentions"],counts["unanswerable"]),"reason_accuracy":ratio(counts["reason_correct"],counts["unanswerable"]),"status_counts":dict(failures),"latency_ms":{"p50":statistics.median(lat),"p95":lat[max(0,(95*len(lat)+99)//100-1)]},"per_task":per}
    if Path(output).exists(): raise FileExistsError(output)
    write_json(output,report); return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",required=True); p.add_argument("--predictions",required=True); p.add_argument("--db",action="append",required=True); p.add_argument("--output",required=True)
    a=p.parse_args(); report=evaluate(a.dataset,a.predictions,a.db,a.output)
    print({k:v for k,v in report.items() if k!="per_task"})

if __name__=="__main__": main()
