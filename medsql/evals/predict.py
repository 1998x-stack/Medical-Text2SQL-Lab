"""Generate predictions from public questions + training examples only."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import time
from medsql.retrieval.examples import manifest,read_split,Examples
from medsql.retrieval.prompt import Retriever,MODES,ContextOverflow
from medsql.models.providers import FixtureProvider,DeepSeekProvider,LocalProvider
from medsql.provenance import canonical_json,digest,file_hash,write_json

def predict(dataset,split,mode,provider,output,limit=None,top_tables=8):
    m=manifest(dataset); rows=read_split(dataset,split,"questions")
    if limit is not None and not 1<=limit<=len(rows): raise ValueError("invalid limit")
    rows=rows if limit is None else rows[:limit]
    ex=Examples(dataset) if mode=="B3" else None
    retriever=Retriever(examples=ex,top_tables=top_tables)
    out=Path(output); out.mkdir(parents=True,exist_ok=False)
    path=out/"predictions.jsonl"
    with path.open("w",encoding="utf-8") as f:
        for row in rows:
            start=time.monotonic()
            pred={"id":row["id"],"status":"OK"}
            try:
                ctx=retriever.build(row["question"],mode,row["family_id"])
                pred["context"]={k:v for k,v in ctx.items() if k!="messages"}
                completion=provider.generate(ctx["messages"])
                pred["completion"]=asdict(completion)
            except ContextOverflow:
                pred["status"]="CONTEXT_OVERFLOW"
            except Exception as e:
                pred["status"]="PROVIDER_ERROR"; pred["error_class"]=type(e).__name__
            pred["elapsed_ms"]=round((time.monotonic()-start)*1000,3)
            f.write(canonical_json(pred)+"\n"); f.flush()
    run={"synthetic":True,"dataset_id":m["dataset_id"],"split":split,"mode":mode,"provider":provider.name,"model_revision":provider.revision,"fixture":provider.name=="fixture-not-a-model" or getattr(provider,"fixture",False),"generation_config":getattr(provider,"generation_config",None),"task_ids":[r["id"] for r in rows],"full_split":len(rows)==len(read_split(dataset,split,"questions")),"top_tables":top_tables,"predictions_sha256":file_hash(path)}
    run["run_id"]=digest(run); write_json(out/"manifest.json",run)
    return run

def load_env(path):
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        k,sep,v=line.partition("=")
        if sep and k in {"DEEPSEEK_API_KEY","DEEPSEEK_BASE_URL","DEEPSEEK_MODEL","MEDSQL_ALLOW_SYNTHETIC_BASELINE_API"}:
            os.environ.setdefault(k,v.strip())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",required=True); p.add_argument("--split",choices=["train","validation","test"],default="validation")
    p.add_argument("--mode",choices=MODES,required=True); p.add_argument("--provider",choices=["fixture","deepseek","local"],default="fixture")
    p.add_argument("--output",required=True); p.add_argument("--limit",type=int); p.add_argument("--local-model"); p.add_argument("--env-file",default=".env"); p.add_argument("--top-tables",type=int,default=8)
    p.add_argument("--adapter",help="verified P05 checkpoint directory"); p.add_argument("--local-quantization",choices=["none","nf4"],default="none"); p.add_argument("--max-tokens",type=int,default=1024); p.add_argument("--context-tokens",type=int,default=8192)
    a=p.parse_args()
    if a.provider=="deepseek":
        if Path(a.env_file).is_file(): load_env(a.env_file)
        provider=DeepSeekProvider(max_tokens=a.max_tokens)
    elif a.provider=="local":
        if not a.local_model: p.error("--local-model required")
        provider=LocalProvider(a.local_model,max_tokens=a.max_tokens,context_tokens=a.context_tokens,adapter=a.adapter,quantization=a.local_quantization)
    else: provider=FixtureProvider()
    print(predict(a.dataset,a.split,a.mode,provider,a.output,a.limit,a.top_tables))

if __name__=="__main__": main()
