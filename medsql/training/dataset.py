"""Export SFT supervision using inference-visible P04 context, train split only."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
import os
from medsql.retrieval.examples import manifest,read_split,Examples
from medsql.retrieval.prompt import Retriever,MODES,ContextOverflow
from medsql.provenance import canonical_json,digest,file_hash,write_json

def export(dataset,output,mode="B0",top_tables=8,allow_drop=False):
    m=manifest(dataset)
    questions=read_split(dataset,"train","questions")
    oracle={r["id"]:r for r in read_split(dataset,"train","oracle")}
    if set(oracle)!={r["id"] for r in questions}: raise ValueError("train IDs mismatch")
    retriever=Retriever(examples=Examples(dataset) if mode=="B3" else None,top_tables=top_tables)
    rows=[]; dropped=[]
    for q in questions:
        t=oracle[q["id"]]
        if any(t[k]!=q[k] for k in ("id","question","split","family_id","snapshot_ids")) or digest(t["gold_results"])!=t["oracle_digest"]:
            raise ValueError("inconsistent training oracle")
        try: ctx=retriever.build(q["question"],mode,q["family_id"])
        except ContextOverflow:
            dropped.append({"id":q["id"],"reason":"context_overflow"}); continue
        if t["answerability"]=="answerable":
            if not set(t["required_tables"])<=set(ctx["tables"]):
                dropped.append({"id":q["id"],"reason":"schema_coverage"}); continue
            target={"status":"sql","sql":t["gold_sql"]}
        elif t["answerability"]=="unanswerable":
            target={"status":"unanswerable","reason":t["reason"]}
        else: raise ValueError("unknown answerability")
        rows.append({"id":q["id"],"family_id":q["family_id"],"split":"train","messages":ctx["messages"],"completion":canonical_json(target),"prompt_sha256":ctx["prompt_sha256"],"example_ids":ctx["example_ids"]})
    if dropped and not allow_drop: raise ValueError("incomplete context for "+str(len(dropped))+" tasks; use B0 or explicitly allow drops")
    if not rows: raise ValueError("no training rows")
    output=Path(output).absolute()
    if output.exists(): raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix=".sft-",dir=output.parent))
    try:
        path=work/"train.jsonl"
        with path.open("w",encoding="utf-8") as f:
            for row in rows: f.write(canonical_json(row)+"\n")
        report={"version":"p05-export-v1","synthetic":True,"split":"train","dataset_id":m["dataset_id"],"mode":mode,"top_tables":top_tables,"count":len(rows),"source_count":len(questions),"dropped":dropped,"train_sha256":file_hash(path)}
        report["export_id"]=digest(report); write_json(work/"manifest.json",report)
        os.rename(work,output); return report
    finally:
        if work.exists(): shutil.rmtree(work)

def load_export(root):
    root=Path(root); m=json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    path=root/"train.jsonl"
    if m.get("synthetic") is not True or m.get("split")!="train" or m["export_id"]!=digest({k:v for k,v in m.items() if k!="export_id"}) or file_hash(path)!=m["train_sha256"]: raise ValueError("export provenance")
    rows=[json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    if len(rows)!=m["count"] or len({r["id"] for r in rows})!=len(rows) or any(r["split"]!="train" or digest(r["messages"])!=r["prompt_sha256"] for r in rows): raise ValueError("export rows invalid")
    return m,rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",required=True); p.add_argument("--output",required=True); p.add_argument("--mode",choices=MODES,default="B0"); p.add_argument("--top-tables",type=int,default=8); p.add_argument("--allow-drop",action="store_true")
    a=p.parse_args(); print(export(a.dataset,a.output,a.mode,a.top_tables,a.allow_drop))
if __name__=="__main__": main()
