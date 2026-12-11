"""Immutable PEFT checkpoints plus trusted local optimizer/scheduler/RNG state."""
import json
import os
from pathlib import Path
import shutil
import tempfile
from medsql.provenance import digest,file_hash,write_json

def inventory(root):
    return {str(p.relative_to(root)):file_hash(p) for p in sorted(root.rglob("*")) if p.is_file() and p!=root/"manifest.json"}

def save(root,step,model,tokenizer,optimizer,scheduler,identity):
    import torch
    root=Path(root); final=root/f"checkpoint-{step:06d}"
    if final.exists(): raise FileExistsError(final)
    work=Path(tempfile.mkdtemp(prefix=".checkpoint-",dir=root))
    try:
        model.save_pretrained(work/"adapter",safe_serialization=True)
        tokenizer.save_pretrained(work/"tokenizer")
        torch.save({"step":step,"optimizer":optimizer.state_dict(),"scheduler":scheduler.state_dict(),"cpu_rng":torch.get_rng_state(),"cuda_rng":torch.cuda.get_rng_state_all() if torch.cuda.is_available() else []},work/"state.pt")
        m={"version":"p05-checkpoint-v1","identity":identity,"step":step,"files":inventory(work)}
        m["checkpoint_id"]=digest(m); write_json(work/"manifest.json",m)
        os.rename(work,final); return final,m
    finally:
        if work.exists(): shutil.rmtree(work)

def verify(path):
    root=Path(path).resolve()
    m=json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    if m.get("version")!="p05-checkpoint-v1" or m["checkpoint_id"]!=digest({k:v for k,v in m.items() if k!="checkpoint_id"}) or m["files"]!=inventory(root): raise ValueError("checkpoint provenance mismatch")
    return m

def restore(path,optimizer,scheduler,identity):
    import torch
    m=verify(path)
    if m["identity"]!=identity: raise ValueError("resume identity mismatch (config/data/model/runtime)")
    # Only checkpoints created by this trusted local lab are supported.
    state=torch.load(Path(path)/"state.pt",map_location="cpu",weights_only=True)
    if state["step"]!=m["step"]: raise ValueError("checkpoint step mismatch")
    optimizer.load_state_dict(state["optimizer"]); scheduler.load_state_dict(state["scheduler"])
    torch.set_rng_state(state["cpu_rng"])
    if state["cuda_rng"]: torch.cuda.set_rng_state_all(state["cuda_rng"])
    return state["step"]
