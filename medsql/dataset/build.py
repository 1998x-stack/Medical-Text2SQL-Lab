"""Build split-isolated datasets and precompute trusted results."""
import argparse
from collections import Counter
import os
from pathlib import Path
import shutil
import tempfile
from medsql.data.snapshot import verify_snapshot
from medsql.provenance import canonical_json,digest,write_json,file_hash
from .templates import TEMPLATES,render,validate_registry
from .oracle import execute

SPLITS=("train","validation","test")
UNANSWERABLE={
    "train":("无法从处方或发药记录确定患者实际服药次数。","missing_ingestion"),
    "validation":("统计所有患者一生中真正首次确诊糖尿病的日期。","missing_lifetime_history"),
    "test":("计算二甲双胍对患者病情的因果治疗效果。","missing_causal_design"),
}

def write_jsonl(path,rows):
    with path.open("w",encoding="utf-8") as f:
        for row in rows: f.write(canonical_json(row)+"\n")

def build(train_paths,eval_paths,output):
    validate_registry()
    train=[verify_snapshot(x) for x in train_paths]
    evaluation=[verify_snapshot(x) for x in eval_paths]
    ids=[m["snapshot_id"] for _,m in train+evaluation]
    if len(train)<2 or len(evaluation)<2 or len(set(ids))!=len(ids):
        raise ValueError("require two or more unique worlds per pool, no overlap")
    output=Path(output).absolute()
    if output.exists(): raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix=".dataset-",dir=output.parent))
    try:
        counts={}; empty={}; distributions={}; files={}
        for split in SPLITS:
            worlds=train if split=="train" else evaluation
            public=[]; private=[]
            for t in TEMPLATES:
                if t["split"]!=split: continue
                for i in range(5):
                    question,sql,params=render(t,i)
                    record={"id":f'{t["id"]}-{i+1:02}',"family_id":t["family_id"],"split":split,"question":question,"dialect":"sqlite","snapshot_ids":[m["snapshot_id"] for _,m in worlds]}
                    results={m["snapshot_id"]:execute(root,sql) for root,m in worlds}
                    public.append(record)
                    private.append({**record,"difficulty":t["difficulty"],"answerability":"answerable","shape":t["shape"],"params":params,"required_tables":t["tables"],"gold_sql":sql,"gold_results":results,"oracle_digest":digest(results)})
            question,reason=UNANSWERABLE[split]
            # Canonical question describes an unsupported inference, not the answer itself.
            if split=="train": question="统计患者实际服药次数。"
            item={"id":"UA-"+split,"family_id":"UA-"+split,"split":split,"question":question,"dialect":"sqlite","snapshot_ids":[m["snapshot_id"] for _,m in worlds]}
            public.append(item); private.append({**item,"answerability":"unanswerable","reason":reason,"shape":None,"gold_sql":None,"gold_results":{},"oracle_digest":digest({})})
            if len({x["question"] for x in public})!=len(public): raise ValueError("duplicate questions")
            folder=work/split; folder.mkdir()
            write_jsonl(folder/"questions.jsonl",public)
            write_jsonl(folder/"oracle.jsonl",private)
            counts[split]={"answerable":len(private)-1,"unanswerable":1}
            empty[split]=sum(not res["rows"] for t in private for res in t["gold_results"].values())
            distributions[split]=dict(Counter(str(t["difficulty"]) for t in private if t["answerability"]=="answerable"))
            for f in folder.iterdir(): files[str(f.relative_to(work))]=file_hash(f)
        m={"version":"p02-v1","synthetic":True,"template_sha256":digest(TEMPLATES),"splits":counts,"worlds":{"train":[m["snapshot_id"] for _,m in train],"evaluation":[m["snapshot_id"] for _,m in evaluation]},"empty_result_executions":empty,"difficulty_counts":distributions,"files":files}
        m["dataset_id"]=digest(m)
        write_json(work/"manifest.json",m)
        os.rename(work,output)
        return m
    finally:
        if work.exists(): shutil.rmtree(work)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--train-db",action="append",required=True)
    p.add_argument("--eval-db",action="append",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    print(build(a.train_db,a.eval_db,a.output))

if __name__=="__main__": main()
