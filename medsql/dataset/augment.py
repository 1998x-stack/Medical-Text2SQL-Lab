"""Opt-in DeepSeek Flash paraphrase proposals; never generate or modify gold SQL.

Only send the canonical synthetic TRAIN question, never schema, rows, SQL,
held-out questions, credentials in logs, or actual patient data. Proposals are
quarantined for manual semantic review, not used by the training loader.
"""
import argparse
import json
import os
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from medsql.provenance import file_hash, write_json
from .templates import BY_ID, render

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def load_env(path):
    # Explicit file; shell values take precedence. Not a shell interpreter.
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            k,sep,v=line.partition("=")
            if sep and k in {"DEEPSEEK_API_KEY","DEEPSEEK_BASE_URL","DEEPSEEK_MODEL","MEDSQL_ALLOW_SYNTHETIC_API"}:
                os.environ.setdefault(k,v.strip())

def paraphrase(question):
    if os.environ.get("MEDSQL_ALLOW_SYNTHETIC_API")!="1":
        raise RuntimeError("external synthetic API is disabled")
    key=os.environ.get("DEEPSEEK_API_KEY","")
    if not key or "replace-with" in key: raise ValueError("real API key required")
    base=os.environ.get("DEEPSEEK_BASE_URL","https://api.deepseek.com").rstrip("/")
    if base not in ("https://api.deepseek.com","https://api.deepseek.com/v1"):
        raise ValueError("only official DeepSeek HTTPS endpoint is allowed")
    model=os.environ.get("DEEPSEEK_MODEL","deepseek-flash")
    payload={"model":model,"messages":[{"role":"system","content":"改写以下完全合成的中文统计问题。保留所有过滤、统计粒度、日期边界和否定条件。只返回一条改写问题，不要SQL、答案或解释。"},{"role":"user","content":question}],"stream":False,"max_tokens":512,"temperature":0.3,"thinking":{"type":"disabled"}}
    req=Request(base+"/chat/completions",data=json.dumps(payload,ensure_ascii=False).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+key},method="POST")
    try:
        with build_opener(NoRedirect()).open(req,timeout=30) as response:
            raw=response.read(256001)
        if len(raw)>256000: raise ValueError("oversized response")
        result=json.loads(raw)
        text=result["choices"][0]["message"]["content"].strip()
        if not text or len(text)>500 or "\n" in text: raise ValueError("invalid proposal")
        return {"question":text,"model_requested":model,"model_reported":result.get("model"),"response_id":result.get("id")}
    except Exception as exc:
        raise RuntimeError("DeepSeek request failed: "+type(exc).__name__) from None

def augment(dataset,output,limit=5,client=paraphrase):
    dataset=Path(dataset)
    manifest=json.loads((dataset/"manifest.json").read_text(encoding="utf-8"))
    source=dataset/"train"/"questions.jsonl"
    if manifest.get("synthetic") is not True or file_hash(source)!=manifest["files"]["train/questions.jsonl"]: raise ValueError("dataset integrity")
    if type(limit) is not int or not 1<=limit<=105: raise ValueError("limit 1..105")
    output=Path(output)
    if output.exists(): raise FileExistsError(output)
    candidates=[]
    for line in source.read_text(encoding="utf-8").splitlines():
        item=json.loads(line)
        t=BY_ID.get(item["family_id"])
        if not t: continue
        if t["split"]!="train" or item["split"]!="train": raise ValueError("not training question")
        # Re-render known synthetic source, not arbitrary file content.
        idx=int(item["id"].rsplit("-",1)[1])-1
        if not 0<=idx<5 or item["id"]!=f'{t["id"]}-{idx+1:02}' or item["question"]!=render(t,idx)[0]: raise ValueError("unknown synthetic question")
        candidates.append(item)
    proposals=[]
    for item in candidates[:limit]:
        response=client(item["question"])
        proposals.append({"source_id":item["id"],"family_id":item["family_id"],"split":"train","source_question":item["question"],"proposal":response,"review_status":"pending"})
    write_json(output,{"dataset_id":manifest["dataset_id"],"proposals":proposals,"usable_for_training":False})
    return len(proposals)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",required=True); p.add_argument("--output",required=True)
    p.add_argument("--limit",type=int,default=5); p.add_argument("--env-file",default=".env")
    a=p.parse_args()
    load_env(a.env_file)
    print("pending proposals:",augment(a.dataset,a.output,a.limit))

if __name__=="__main__": main()
