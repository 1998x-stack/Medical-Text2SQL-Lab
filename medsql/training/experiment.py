"""P07 batched on-policy collection and controlled RL algorithm experiments."""
import argparse
from dataclasses import asdict,replace
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import time
from medsql.provenance import canonical_json,digest,write_json
from medsql.verifier.supervisor import Verifier
from medsql.verifier.reward import score_group,score
from .variants import ExperimentConfig,prepare,weights,loss,mixed_exact
from .advantage import group_statistics

from .rollout import prompt_ids,sample,token_logps
from .rl_data import load_tasks,ScopedVerifier
from .model import load_trainable,tree_hash,offline
from .checkpoint import save,verify,restore
from .sft import batch_indices,lr_multiplier,tensor_digest,git_revision

def run(dataset,export_dir,base,sft_checkpoint,dbs,output,cfg,resume=None,stop_after=None,device=None):
    offline()
    import torch
    from torch.optim import AdamW
    from torch.optim.lr_scheduler import LambdaLR
    if int(os.environ.get("WORLD_SIZE","1"))!=1: raise ValueError("single device only")
    device=device or ("cuda:0" if torch.cuda.is_available() else "cpu")
    if device=="cuda": device="cuda:0"
    if device=="cpu": torch.set_num_threads(1)
    elif not device.startswith("cuda:"): raise ValueError("unsupported device")
    if cfg.quantization=="nf4" and device=="cpu": raise ValueError("NF4 requires CUDA")
    base=Path(base).resolve(); output=Path(output).resolve()
    if any(output.is_relative_to(Path(p).resolve()) for p in [base,sft_checkpoint,dataset,export_dir,*dbs]): raise ValueError("output overlaps immutable inputs")
    sft=verify(sft_checkpoint); si=sft["identity"]
    if si.get("algorithm","sft")!="sft" or si["base_revision"]!=tree_hash(base) or si["config"]["quantization"]!=cfg.quantization: raise ValueError("SFT/base/quantization mismatch")
    dm,em,tasks=load_tasks(dataset,export_dir,si)
    verifier=Verifier(dbs)
    if set(verifier.worlds)!=set(dm["worlds"]["train"]) or not verifier.healthy(dm["worlds"]["train"]): raise ValueError("require exactly the train worlds")
    torch.manual_seed(cfg.seed)
    if torch.cuda.is_available(): torch.cuda.manual_seed_all(cfg.seed)
    runtime={n:importlib.metadata.version(n) for n in ("torch","transformers","peft","accelerate","tokenizers","safetensors")}
    if cfg.quantization=="nf4": runtime["bitsandbytes"]=importlib.metadata.version("bitsandbytes")
    identity={"algorithm":"p07-"+cfg.algorithm,"base_revision":si["base_revision"],"sft_checkpoint_id":sft["checkpoint_id"],"dataset_id":dm["dataset_id"],"export_id":em["export_id"],"mode":em["mode"],"top_tables":em["top_tables"],"snapshot_ids":sorted(verifier.worlds),"verifier_budget":asdict(verifier.budget),"config":cfg.as_dict(),"runtime":runtime,"device":device,"hardware":torch.cuda.get_device_name(torch.device(device)) if device.startswith("cuda:") else platform.machine(),"fixture":si["fixture"],"code_revision":git_revision()}
    model,tok=load_trainable(base,cfg,device,Path(resume or sft_checkpoint)/"adapter")
    ref,_=load_trainable(base,cfg,device,Path(sft_checkpoint)/"adapter")
    model.eval(); ref.eval()
    ref_named=[(n,p) for n,p in ref.named_parameters() if p.requires_grad]
    ref_hash=tensor_digest(ref_named)
    for p in ref.parameters(): p.requires_grad_(False)
    trainable=[(n,p) for n,p in model.named_parameters() if p.requires_grad]
    if not resume and tensor_digest(trainable)!=ref_hash: raise RuntimeError("initial/reference adapters differ")
    capacity=getattr(model.config,"max_position_embeddings",None)
    if capacity is not None and cfg.max_length>capacity: raise ValueError("context exceeds model capacity")
    prefixes=[prompt_ids(tok,x["messages"],cfg) for x in tasks]
    identity["prompt_token_sha256"]=digest(prefixes)
    identity["reference_tensor_sha256"]=ref_hash
    opt=AdamW([p for _,p in trainable],lr=cfg.lr,weight_decay=0.)
    schedule_cfg=replace(cfg,steps=cfg.steps*cfg.updates_per_group)
    sched=LambdaLR(opt,lambda s:lr_multiplier(s,schedule_cfg))
    start=restore(resume,opt,sched,identity) if resume else 0
    end=cfg.steps if stop_after is None else stop_after
    if type(end) is not int or not start<end<=cfg.steps: raise ValueError("invalid stop-after")
    output.mkdir(parents=True,exist_ok=False)
    write_json(output/"run.json",{"identity":identity,"start_batch":start,"end_batch":end,"status":"running","resume":verify(resume)["checkpoint_id"] if resume else None})
    initial=tensor_digest(trainable)
    counts={"attempted_groups":0,"accepted_groups":0,"rejected_groups":0,"zero_variance_groups":0,"mixed_exact_groups":0,"exact_candidates":0,"candidates":0,"generated_tokens":0,"sql_calls":0,"optimizer_updates":0,"optimized_tokens":0,"short_batches":0}
    tick=time.monotonic(); last=None
    if device.startswith("cuda:"): torch.cuda.reset_peak_memory_stats(torch.device(device))
    class Counted(ScopedVerifier):
        def execute(self,sid,sql):
            counts["sql_calls"]+=1
            return super().execute(sid,sql)
    with (output/"rollouts.jsonl").open("w",encoding="utf-8") as roll,(output/"metrics.jsonl").open("w",encoding="utf-8") as metrics:
        for step in range(start,end):
            groups=[]; before=counts.copy()
            indices=batch_indices(len(tasks),cfg.seed,step,cfg.attempts_per_batch)
            for attempt,idx in enumerate(indices):
                row=tasks[idx]; task=row["task"]; prefix=prefixes[idx]; scoped=Counted(verifier,row["allowed"])
                target={"status":"sql","sql":task["gold_sql"]} if task["answerability"]=="answerable" else {"status":"unanswerable","reason":task["reason"]}
                oracle=score(task,canonical_json(target),scoped,cfg.shaped)
                if not oracle["valid"] or not oracle["exact"]:
                    write_json(output/"failure.json",{"batch":step+1,"attempt":attempt+1,"status":"oracle_preflight_failed"})
                    raise RuntimeError("oracle preflight failed; batch not updated")
                candidates=[sample(model,prefix,tok,cfg,device) for _ in range(cfg.group_size)]
                g=score_group(task,[c["text"] for c in candidates],scoped,cfg.shaped)
                if not g["valid"]:
                    write_json(output/"failure.json",{"batch":step+1,"attempt":attempt+1,"status":"invalid_reward_group","scores":g["scores"]})
                    raise RuntimeError("invalid reward group; batch not updated")
                stats=group_statistics(g["scores"],cfg.advantage_epsilon)
                counts["attempted_groups"]+=1; counts["candidates"]+=len(candidates); counts["generated_tokens"]+=sum(len(c["tokens"]) for c in candidates)
                counts["zero_variance_groups"]+=int(stats["zero_variance"]); counts["mixed_exact_groups"]+=int(stats["mixed_exact"]); counts["exact_candidates"]+=stats["exact_count"]
                accepted=(mixed_exact(g) if cfg.algorithm=="dapo-bounded" else True)
                refs=[]
                if accepted:
                    with torch.no_grad():
                        for c in candidates:
                            old=torch.tensor(c["sampled_logps"],device=device)
                            check=token_logps(model,prefix,c["tokens"],cfg.temperature,device)
                            if float((old-check).abs().max())>.2: raise RuntimeError("logprob mismatch")
                            refs.append(token_logps(ref,prefix,c["tokens"],cfg.temperature,device).tolist())
                    groups.append({"prefix":prefix,"task_id":task["id"],"scores":g["scores"],"candidates":candidates,"refs":refs})
                    counts["accepted_groups"]+=1
                else: counts["rejected_groups"]+=1
                roll.write(canonical_json({"batch":step+1,"attempt":attempt+1,"task_id":task["id"],"prompt_sha256":row["prompt_sha256"],"accepted":accepted,"candidates":candidates,"scores":g["scores"],"reference_logps":refs})+"\n"); roll.flush()
                if len(groups)==cfg.groups_per_batch: break
            # DAPO bounded: never silently optimize a partial accepted batch.
            short=len(groups)<cfg.groups_per_batch
            if short: counts["short_batches"]+=1
            rows=prepare(groups,cfg) if groups and not short else []
            updates=[]
            # No KL-only/momentum-only update if the whole batch has no advantage.
            if rows and any(abs(a)>cfg.advantage_epsilon for row in rows for a in row["adv"]):
                w=weights(rows,cfg)
                for repeat in range(cfg.updates_per_group):
                    opt.zero_grad(set_to_none=True); total_loss=0.; total_kl=0.; total_clip=0.
                    for row,weight in zip(rows,w):
                        c=row["candidate"]
                        current=token_logps(model,row["prefix"],c["tokens"],cfg.temperature,device)
                        old=torch.tensor(c["sampled_logps"],device=device); reference=torch.tensor(row["reference"],device=device); adv=torch.tensor(row["adv"],device=device)
                        value,detail=loss(current,old,reference,adv,cfg)
                        (value*weight).backward(); total_loss+=float(value.detach())*weight
                        total_kl+=detail["sampled_k3"]*len(c["tokens"]); total_clip+=detail["clip_fraction"]*len(c["tokens"])
                    norm=torch.nn.utils.clip_grad_norm_([p for _,p in trainable],1.,error_if_nonfinite=True)
                    if any(p.grad is not None for p in model.parameters() if not p.requires_grad) or any(p.grad is not None for p in ref.parameters()): raise RuntimeError("frozen gradient")
                    tokens=sum(len(row["adv"]) for row in rows); lr=opt.param_groups[0]["lr"]
                    opt.step(); sched.step(); counts["optimizer_updates"]+=1; counts["optimized_tokens"]+=tokens
                    updates.append({"loss":total_loss,"sampled_k3":total_kl/tokens,"clip_fraction":total_clip/tokens,"grad_norm":float(norm),"lr":lr})
            metrics.write(canonical_json({"batch":step+1,"cost":{k:v-before[k] for k,v in counts.items()},"short_batch":short,"updates":updates})+"\n"); metrics.flush()
            if (step+1)%cfg.checkpoint_every==0 or step+1==end: last,cm=save(output,step+1,model,tok,opt,sched,identity)
    final=tensor_digest(trainable)
    if tensor_digest(ref_named)!=ref_hash: raise RuntimeError("reference changed")
    result={"status":"complete" if end==cfg.steps else "paused","algorithm":identity["algorithm"],"fixture":si["fixture"],"device":device,"quantization":cfg.quantization,"start_batch":start,"end_batch":end,"config":cfg.as_dict(),"dataset_id":dm["dataset_id"],"sft_checkpoint_id":sft["checkpoint_id"],"export_id":em["export_id"],"base_revision":si["base_revision"],"code_revision":identity["code_revision"],"mode":em["mode"],"top_tables":em["top_tables"],"max_candidate_budget":(end-start)*cfg.attempts_per_batch*cfg.group_size,"max_token_budget":(end-start)*cfg.attempts_per_batch*cfg.group_size*cfg.max_completion,"adapter_changed":initial!=final,"adapter_tensor_sha256":final,"reference_unchanged":True,"checkpoint":last.name,"checkpoint_id":cm["checkpoint_id"],"elapsed_seconds":round(time.monotonic()-tick,3),"peak_cuda_bytes":torch.cuda.max_memory_allocated(torch.device(device)) if device.startswith("cuda:") else None,**counts}
    write_json(output/"summary.json",result); return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("dataset","export","base","sft-checkpoint","output","config"): p.add_argument("--"+name,required=True)
    p.add_argument("--db",action="append",required=True); p.add_argument("--resume"); p.add_argument("--stop-after",type=int); p.add_argument("--device")
    a=p.parse_args(); print(run(a.dataset,a.export,a.base,a.sft_checkpoint,a.db,a.output,ExperimentConfig.load(a.config),a.resume,a.stop_after,a.device))
if __name__=="__main__": main()
