"""Evaluate retrieval without calling a model. Gold is used only after retrieval."""
import argparse
from pathlib import Path
from medsql.retrieval.examples import Examples,read_split,manifest
from medsql.retrieval.prompt import Retriever,MODES
from medsql.provenance import write_json

def diagnose(dataset,split,top_tables=8):
    public=read_split(dataset,split,"questions"); gold={r["id"]:r for r in read_split(dataset,split,"oracle")}
    retriever=Retriever(examples=Examples(dataset),top_tables=top_tables)
    results={}
    for mode in MODES:
        per=[]
        for row in public:
            ctx=retriever.build(row["question"],mode,row["family_id"])
            t=gold[row["id"]]
            if t["answerability"]!="answerable": continue
            required=set(t["required_tables"]); domains={t.split(".")[0] for t in required}
            per.append({"id":row["id"],"table_hits":len(required&set(ctx["tables"])),"table_total":len(required),"domain_hits":len(domains&set(ctx["routed_domains"])),"domain_total":len(domains),"all_required":required<=set(ctx["tables"]),"prompt_bytes":ctx["prompt_bytes"],"selected_tables":len(ctx["tables"]),"examples":len(ctx["example_ids"])})
        n=len(per)
        results[mode]={"tasks":n,"micro_table_recall":sum(x["table_hits"] for x in per)/sum(x["table_total"] for x in per),"micro_domain_recall":sum(x["domain_hits"] for x in per)/sum(x["domain_total"] for x in per),"all_required_rate":sum(x["all_required"] for x in per)/n,"mean_prompt_bytes":sum(x["prompt_bytes"] for x in per)/n,"mean_tables":sum(x["selected_tables"] for x in per)/n,"mean_examples":sum(x["examples"] for x in per)/n,"per_task":per}
    return {"dataset_id":manifest(dataset)["dataset_id"],"split":split,"top_tables":top_tables,"model_used":False,"modes":results}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--dataset",required=True); p.add_argument("--split",choices=["train","validation","test"],default="validation"); p.add_argument("--top-tables",type=int,default=8); p.add_argument("--output",required=True)
    a=p.parse_args()
    if Path(a.output).exists(): raise FileExistsError(a.output)
    result=diagnose(a.dataset,a.split,a.top_tables); write_json(a.output,result)
    print({m:{k:v for k,v in d.items() if k!="per_task"} for m,d in result["modes"].items()})

if __name__=="__main__": main()
