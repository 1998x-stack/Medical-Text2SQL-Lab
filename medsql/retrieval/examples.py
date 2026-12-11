"""Index only train oracle rows; never open validation/test oracle paths."""
import json
from pathlib import Path
import re
from medsql.provenance import file_hash,digest
from .index import HybridIndex

def manifest(root):
    m=json.loads((Path(root)/"manifest.json").read_text(encoding="utf-8"))
    if m.get("synthetic") is not True or m.get("dataset_id")!=digest({k:v for k,v in m.items() if k!="dataset_id"}): raise ValueError("invalid dataset manifest")
    return m

def read_split(root,split,kind):
    if split not in ("train","validation","test") or kind not in ("questions","oracle"): raise ValueError("invalid dataset scope")
    m=manifest(root); name=f"{split}/{kind}.jsonl"; path=Path(root)/name
    if path.is_symlink() or file_hash(path)!=m["files"][name]: raise ValueError("dataset file digest mismatch")
    rows=[json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    if len({r["id"] for r in rows})!=len(rows) or any(r["split"]!=split for r in rows): raise ValueError("invalid split rows")
    return rows

class Examples:
    def __init__(self,root):
        self.items={}
        for r in read_split(root,"train","oracle"):
            if r["answerability"]!="answerable": continue
            if re.search(r"\bP\d{7}\b",r["gold_sql"],re.I): continue
            self.items[r["id"]]={"id":r["id"],"family_id":r["family_id"],"question":r["question"],"sql":r["gold_sql"],"tables":r["required_tables"]}
        self.index=HybridIndex({k:v["question"] for k,v in self.items.items()})
        self.version=digest(self.items)
    def select(self,question,family,allowed,limit=3):
        result=[]; seen=set()
        for k in self.index.rank(question):
            v=self.items[k]
            # Without a full-column grant, SQL examples cannot be proven column-safe here.
            from .catalog import scope
            full=scope()
            if v["family_id"]==family or v["family_id"] in seen or any(t not in allowed or set(allowed[t])!=set(full[t]) for t in v["tables"]): continue
            result.append({k:v[k] for k in ("id","question","sql")}); seen.add(v["family_id"])
            if len(result)>=limit: break
        return result
