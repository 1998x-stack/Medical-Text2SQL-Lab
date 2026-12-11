"""Single-device, completion-token-weighted SFT with immutable resume checkpoints."""
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import random
import subprocess
import time
from medsql.provenance import canonical_json,digest,write_json
from .config import SFTConfig
from .dataset import load_export
from .collator import encode,collate
from .model import load_trainable,tree_hash,offline
from .checkpoint import save,verify,restore

def batch_indices(n,seed,step,size):
    # One deterministic shuffled pass per epoch, no random replacement within an epoch.
    result=[]; offset=step*size
    while len(result)<size:
        epoch,pos=divmod(offset,n); order=list(range(n)); random.Random(seed+epoch).shuffle(order)
        take=min(n-pos,size-len(result)); result+=order[pos:pos+take]; offset+=take
    return result

def lr_multiplier(step,cfg):
    warm=int(cfg.steps*cfg.warmup_ratio)
    if warm and step<warm: return (step+1)/warm
    progress=(step-warm)/max(1,cfg.steps-warm)
    return .5*(1+math.cos(math.pi*min(1,max(0,progress))))

def tensor_digest(named):
    h=hashlib.sha256()
    for n,p in sorted(named,key=lambda kv:kv[0]):
        h.update(n.encode()); h.update(p.detach().float().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()

def git_revision():
    try: return subprocess.check_output(["git","rev-parse","HEAD"],stderr=subprocess.DEVNULL,text=True).strip()
    except (OSError,subprocess.CalledProcessError): return None

def run(export_dir,base,output,cfg,resume=None,stop_after=None,device=None):
    offline()
    import torch
    from torch.optim import AdamW
    from torch.optim.lr_scheduler import LambdaLR
    if int(os.environ.get("WORLD_SIZE","1"))!=1: raise ValueError("P05 only supports single-device training")
    device=device or ("cuda:0" if torch.cuda.is_available() else "cpu")
    if device=="cuda": device="cuda:0"
    if device!="cpu" and not device.startswith("cuda:"): raise ValueError("unsupported device")
    if cfg.quantization=="nf4" and device=="cpu": raise ValueError("NF4 requires CUDA")
    base=Path(base).resolve(); output=Path(output).resolve()
    if output.is_relative_to(base): raise ValueError("output cannot be inside base weights")
    m,rows=load_export(export_dir)
    random.seed(cfg.seed); torch.manual_seed(cfg.seed)
    if torch.cuda.is_available(): torch.cuda.manual_seed_all(cfg.seed)
    if device=="cpu": torch.set_num_threads(1)
    base_revision=tree_hash(base)
    runtime={n:importlib.metadata.version(n) for n in ("torch","transformers","peft","accelerate","tokenizers","safetensors")}
    if cfg.quantization=="nf4": runtime["bitsandbytes"]=importlib.metadata.version("bitsandbytes")
    identity={"base_revision":base_revision,"export_id":m["export_id"],"dataset_id":m["dataset_id"],"mode":m["mode"],"top_tables":m["top_tables"],"config":cfg.as_dict(),"runtime":runtime,"device":device,"hardware":torch.cuda.get_device_name(torch.device(device)) if device.startswith("cuda") else platform.machine(),"fixture":(base/"medsql_fixture.json").exists(),"code_revision":git_revision()}
    if resume and {k:v for k,v in verify(resume)["identity"].items() if k!="tokenized_sha256"}!=identity: raise ValueError("resume identity mismatch")
    model,tokenizer=load_trainable(base,cfg,device,Path(resume)/"adapter" if resume else None)
    capacity=getattr(model.config,"max_position_embeddings",None)
    if capacity is not None and cfg.max_length>capacity: raise ValueError("configured context exceeds model capacity")
    encoded=[encode(tokenizer,row,cfg.max_length,cfg.max_completion) for row in rows]
    identity["tokenized_sha256"]=digest(encoded)
    # Compare the full identity after encoding. Initial quick check above omits tokenized digest.
    trainable=[(n,p) for n,p in model.named_parameters() if p.requires_grad]
    opt=AdamW([p for _,p in trainable],lr=cfg.lr)
    sched=LambdaLR(opt,lambda s:lr_multiplier(s,cfg))
    start=restore(resume,opt,sched,identity) if resume else 0
    end=cfg.steps if stop_after is None else stop_after
    if type(end) is not int or not start<end<=cfg.steps: raise ValueError("invalid stop-after update")
    output.mkdir(parents=True,exist_ok=False)
    write_json(output/"run.json",{"identity":identity,"start_step":start,"requested_end":end,"resume_checkpoint":verify(resume)["checkpoint_id"] if resume else None,"trainable_parameters":sum(p.numel() for _,p in trainable),"total_parameters":sum(p.numel() for p in model.parameters()),"training_examples":len(rows),"max_sequence_tokens":max(len(x["input_ids"]) for x in encoded),"supervised_tokens":sum(x["target_tokens"] for x in encoded),"status":"running"})
    initial=tensor_digest(trainable); model.train()
    if device.startswith("cuda"): torch.cuda.reset_peak_memory_stats(torch.device(device))
    tick=time.monotonic(); last=None; total_target=0
    with (output/"metrics.jsonl").open("w",encoding="utf-8") as log:
        for step in range(start,end):
            indices=batch_indices(len(rows),cfg.seed,step,cfg.batch_size*cfg.accumulation)
            total=sum(encoded[i]["target_tokens"] for i in indices)
            opt.zero_grad(set_to_none=True); mean_loss=0.
            lr=opt.param_groups[0]["lr"]
            for j in range(0,len(indices),cfg.batch_size):
                group=[encoded[i] for i in indices[j:j+cfg.batch_size]]
                weight=sum(x["target_tokens"] for x in group)/total
                batch={k:torch.tensor(v,dtype=torch.long,device=device) for k,v in collate(group,tokenizer.pad_token_id).items()}
                loss=model(**batch,use_cache=False).loss
                if not torch.isfinite(loss): raise RuntimeError("nonfinite loss")
                (loss*weight).backward(); mean_loss+=float(loss.detach())*weight
            norm=torch.nn.utils.clip_grad_norm_([p for _,p in trainable],1.,error_if_nonfinite=True)
            if any(p.grad is not None for p in model.parameters() if not p.requires_grad): raise RuntimeError("base gradients detected")
            opt.step(); sched.step(); total_target+=total
            metric={"step":step+1,"loss":mean_loss,"lr":lr,"gradient_norm":float(norm),"target_tokens":total,"sample_ids":[rows[i]["id"] for i in indices]}
            log.write(canonical_json(metric)+"\n"); log.flush()
            if (step+1)%cfg.checkpoint_every==0 or step+1==end:
                last,cm=save(output,step+1,model,tokenizer,opt,sched,identity)
    final=tensor_digest(trainable)
    if final==initial: raise RuntimeError("adapter did not update")
    summary={"status":"complete" if end==cfg.steps else "paused","fixture":identity["fixture"],"start_step":start,"end_step":end,"updates":end-start,"adapter_changed":True,"adapter_tensor_sha256":final,"checkpoint":last.name,"checkpoint_id":cm["checkpoint_id"],"target_tokens":total_target,"elapsed_seconds":round(time.monotonic()-tick,3),"peak_cuda_bytes":torch.cuda.max_memory_allocated(torch.device(device)) if device.startswith("cuda") else None,"device":device,"quantization":cfg.quantization,"dataset_id":m["dataset_id"],"mode":m["mode"],"top_tables":m["top_tables"]}
    write_json(output/"summary.json",summary); return summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--export",required=True); p.add_argument("--base",required=True); p.add_argument("--output",required=True); p.add_argument("--config",required=True); p.add_argument("--resume"); p.add_argument("--stop-after",type=int); p.add_argument("--device")
    a=p.parse_args(); print(run(a.export,a.base,a.output,SFTConfig.load(a.config),a.resume,a.stop_after,a.device))
if __name__=="__main__": main()
