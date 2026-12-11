"""Single-device autoregressive GRPO with real P03 execution rewards."""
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
from .grpo_config import GRPOConfig
from .advantage import group_statistics
from .grpo_loss import response_loss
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
    identity={"algorithm":"grpo-response-mean-v1","base_revision":si["base_revision"],"sft_checkpoint_id":sft["checkpoint_id"],"dataset_id":dm["dataset_id"],"export_id":em["export_id"],"mode":em["mode"],"top_tables":em["top_tables"],"snapshot_ids":sorted(verifier.worlds),"verifier_budget":asdict(verifier.budget),"config":cfg.as_dict(),"runtime":runtime,"device":device,"hardware":torch.cuda.get_device_name(torch.device(device)) if device.startswith("cuda:") else platform.machine(),"fixture":si["fixture"],"code_revision":git_revision()}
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
    write_json(output/"run.json",{"identity":identity,"start_group":start,"end_group":end,"status":"running","resume":verify(resume)["checkpoint_id"] if resume else None})
    initial=tensor_digest(trainable); updates=0; zero=0; mixed=0; proxy=0; exact=0; generated=0; log_delta=0.; last=None
    tick=time.monotonic()
    if device.startswith("cuda:"): torch.cuda.reset_peak_memory_stats(torch.device(device))
    with (output/"rollouts.jsonl").open("w",encoding="utf-8") as roll,(output/"metrics.jsonl").open("w",encoding="utf-8") as metrics:
        for step in range(start,end):
            idx=batch_indices(len(tasks),cfg.seed,step,1)[0]; row=tasks[idx]; task=row["task"]; prefix=prefixes[idx]
            scoped=ScopedVerifier(verifier,row["allowed"])
            # Gold is verifier-only. Validate the known answer and health before generating.
            target={"status":"sql","sql":task["gold_sql"]} if task["answerability"]=="answerable" else {"status":"unanswerable","reason":task["reason"]}
            oracle=score(task,canonical_json(target),scoped,cfg.shaped)
            if not oracle["valid"] or not oracle["exact"]:
                write_json(output/"failure.json",{"group":step+1,"status":"oracle_preflight_failed","task_id":task["id"],"detail":oracle["status"]})
                raise RuntimeError("oracle preflight failed; no update")
            candidates=[sample(model,prefix,tok,cfg,device) for _ in range(cfg.group_size)]
            group=score_group(task,[c["text"] for c in candidates],scoped,cfg.shaped)
            if not group["valid"]:
                write_json(output/"failure.json",{"group":step+1,"task_id":task["id"],"status":"invalid_reward_group","scores":group["scores"]})
                raise RuntimeError("invalid reward group; no update")
            stats=group_statistics(group["scores"],cfg.advantage_epsilon)
            fixed=[]
            with torch.no_grad():
                for c in candidates:
                    old=torch.tensor(c["sampled_logps"],dtype=torch.float32,device=device)
                    check=token_logps(model,prefix,c["tokens"],cfg.temperature,device)
                    discrepancy=float((old-check).abs().max())
                    if discrepancy>.2: raise RuntimeError("sampling vs recomputed logprob mismatch")
                    log_delta=max(log_delta,discrepancy)
                    reference=token_logps(ref,prefix,c["tokens"],cfg.temperature,device).detach()
                    fixed.append((old,reference))
            roll.write(canonical_json({"group":step+1,"task_id":task["id"],"prompt_sha256":row["prompt_sha256"],"policy_version_group":step,"candidates":[{**c,"reference_logps":f[1].tolist(),"reward":s,"advantage":a} for c,f,s,a in zip(candidates,fixed,group["scores"],stats["advantages"])]})+"\n"); roll.flush()
            zero+=int(stats["zero_variance"]); mixed+=int(stats["mixed_exact"]); proxy+=int(stats["proxy_only_variance"]); exact+=stats["exact_count"]; generated+=sum(len(c["tokens"]) for c in candidates)
            update_stats=[]
            # Explicit zero-variance skip: no momentum-only or KL-only update for such groups.
            if not stats["zero_variance"]:
                for repeat in range(cfg.updates_per_group):
                    opt.zero_grad(set_to_none=True); losses=[]; details=[]
                    for c,(old,reference),adv in zip(candidates,fixed,stats["advantages"]):
                        current=token_logps(model,prefix,c["tokens"],cfg.temperature,device)
                        loss,detail=response_loss(current,old,reference,adv,cfg.clip_epsilon,cfg.beta)
                        (loss/cfg.group_size).backward(); losses.append(float(loss.detach())); details.append(detail)
                    norm=torch.nn.utils.clip_grad_norm_([p for _,p in trainable],1.,error_if_nonfinite=True)
                    if any(p.grad is not None for p in model.parameters() if not p.requires_grad) or any(p.grad is not None for p in ref.parameters()): raise RuntimeError("frozen parameter gradient")
                    lr=opt.param_groups[0]["lr"]; opt.step(); sched.step(); updates+=1
                    update_stats.append({"repeat":repeat+1,"loss":sum(losses)/len(losses),"kl":sum(d["kl"] for d in details)/len(details),"clip_fraction":sum(d["clip_fraction"] for d in details)/len(details),"mean_ratio":sum(d["mean_ratio"] for d in details)/len(details),"grad_norm":float(norm),"lr":lr})
            metrics.write(canonical_json({"group":step+1,"task_id":task["id"],**stats,"generated_tokens":sum(len(c["tokens"]) for c in candidates),"mean_entropy":sum(c["entropy"] for c in candidates)/len(candidates),"length_cap_count":sum(not c["terminated"] for c in candidates),"unique_token_sequences":len({tuple(c["tokens"]) for c in candidates}),"updates":update_stats})+"\n"); metrics.flush()
            if (step+1)%cfg.checkpoint_every==0 or step+1==end:
                last,cm=save(output,step+1,model,tok,opt,sched,identity)
    final=tensor_digest(trainable)
    if tensor_digest(ref_named)!=ref_hash: raise RuntimeError("reference changed")
    result={"status":"complete" if end==cfg.steps else "paused","algorithm":identity["algorithm"],"fixture":si["fixture"],"device":device,"quantization":cfg.quantization,"groups":end-start,"candidates":(end-start)*cfg.group_size,"optimizer_updates":updates,"zero_variance_groups":zero,"mixed_exact_groups":mixed,"proxy_only_groups":proxy,"exact_candidates":exact,"generated_tokens":generated,"max_sampling_logprob_discrepancy":log_delta,"adapter_changed":initial!=final,"adapter_tensor_sha256":final,"reference_unchanged":True,"checkpoint":last.name,"checkpoint_id":cm["checkpoint_id"],"dataset_id":dm["dataset_id"],"elapsed_seconds":round(time.monotonic()-tick,3),"peak_cuda_bytes":torch.cuda.max_memory_allocated(torch.device(device)) if device.startswith("cuda:") else None}
    write_json(output/"summary.json",result); return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("dataset","export","base","sft-checkpoint","output","config"): p.add_argument("--"+name,required=True)
    p.add_argument("--db",action="append",required=True); p.add_argument("--resume"); p.add_argument("--stop-after",type=int); p.add_argument("--device")
    a=p.parse_args(); print(run(a.dataset,a.export,a.base,a.sft_checkpoint,a.db,a.output,GRPOConfig.load(a.config),a.resume,a.stop_after,a.device))
if __name__=="__main__": main()
