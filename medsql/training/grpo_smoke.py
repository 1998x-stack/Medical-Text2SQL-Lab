"""Real autoregressive gradients + SQL rewards using a deliberately small token vocabulary.

The fixture includes whole JSON completion tokens to reliably exercise both
correct and incorrect execution. This is a constrained pedagogical test,
NOT a natural-language model benchmark or general SQL-generation experiment.
"""
import argparse
from pathlib import Path
from medsql.config import GenerationConfig
from medsql.data.generate import generate
from medsql.dataset.build import build
from medsql.provenance import canonical_json,digest,file_hash,write_json
from .dataset import export,load_export
from .config import SFTConfig
from .grpo_config import GRPOConfig
from .sft import run as sft
from .grpo import run

def smoke(output):
    import torch
    from tokenizers import Tokenizer,models,pre_tokenizers,AddedToken
    from transformers import PreTrainedTokenizerFast,Qwen2Config,Qwen2ForCausalLM
    root=Path(output).resolve(); root.mkdir(parents=True,exist_ok=False)
    worlds=[root/name for name in ("train-a","train-b","eval-a","eval-b")]
    for i,p in enumerate(worlds): generate(p,GenerationConfig(patients=20,seed=2026+i))
    dataset=root/"dataset"; build(worlds[:2],worlds[2:],dataset)
    full=root/"full-export"; export(dataset,full,"B0")
    m,rows=load_export(full)
    row=rows[0]
    # Explicit one-task fixture subset, no held-out answer used.
    ex=root/"fixture-export"; ex.mkdir()
    (ex/"train.jsonl").write_text(canonical_json(row)+"\n",encoding="utf-8")
    m={**m,"count":1,"dropped":[{"id":x["id"],"reason":"fixture_subset"} for x in rows[1:]],"train_sha256":file_hash(ex/"train.jsonl")}
    m.pop("export_id"); m["export_id"]=digest(m); write_json(ex/"manifest.json",m)
    base=root/"tiny-base"; base.mkdir()
    special=["<pad>","<end>","<start>","<unk>"]
    raw=Tokenizer(models.WordLevel(vocab={t:i for i,t in enumerate(special+["system","user","assistant","noise"])},unk_token="<unk>"))
    raw.pre_tokenizer=pre_tokenizers.WhitespaceSplit()
    tok=PreTrainedTokenizerFast(tokenizer_object=raw,pad_token="<pad>",eos_token="<end>",unk_token="<unk>",additional_special_tokens=["<start>"])
    tok.add_tokens([AddedToken(row["completion"],normalized=False),AddedToken(canonical_json({"status":"sql","sql":"SELECT -1"}),normalized=False)])
    tok.chat_template="{% for m in messages %}{{ '<start>' + m['role'] + ' ' + m['content'] + '<end> ' }}{% endfor %}{% if add_generation_prompt %}{{ '<start>assistant ' }}{% endif %}"
    tok.save_pretrained(base)
    torch.manual_seed(123)
    model=Qwen2ForCausalLM(Qwen2Config(vocab_size=len(tok),hidden_size=32,intermediate_size=64,num_hidden_layers=1,num_attention_heads=4,num_key_value_heads=2,max_position_embeddings=8192,bos_token_id=2,eos_token_id=1,pad_token_id=0))
    model.save_pretrained(base,safe_serialization=True); del model
    write_json(base/"medsql_fixture.json",{"kind":"tiny-qwen2-controlled-completion-vocabulary","not_model_benchmark":True})
    init=sft(ex,base,root/"sft",SFTConfig(steps=1,accumulation=1,max_length=8192,max_completion=16,rank=4,alpha=8,dropout=0,quantization="none",checkpoint_every=1,gradient_checkpointing=False,lr=.001),device="cpu")
    checkpoint=root/"sft"/init["checkpoint"]
    # Hide all held-out oracle files before RL training.
    for split in ("validation","test"): (dataset/split/"oracle.jsonl").unlink()
    cfg=GRPOConfig(steps=2,group_size=32,updates_per_group=2,max_length=8192,max_completion=1,temperature=1.,lr=.001,warmup_ratio=0,beta=.01,quantization="none",shaped=False,checkpoint_every=1)
    a=run(dataset,ex,base,checkpoint,worlds[:2],root/"continuous",cfg,device="cpu")
    b=run(dataset,ex,base,checkpoint,worlds[:2],root/"paused",cfg,stop_after=1,device="cpu")
    c=run(dataset,ex,base,checkpoint,worlds[:2],root/"resumed",cfg,resume=root/"paused"/b["checkpoint"],device="cpu")
    if not a["adapter_changed"] or a["mixed_exact_groups"]!=2 or a["optimizer_updates"]!=4 or a["adapter_tensor_sha256"]!=c["adapter_tensor_sha256"]: raise RuntimeError("GRPO integration did not exercise mixed rewards and exact resume")
    result={"fixture":True,"controlled_completion_vocabulary":True,"device":"cpu","sft_optimizer_updates":1,"grpo_optimizer_updates":a["optimizer_updates"]+b["optimizer_updates"]+c["optimizer_updates"],"continuous_candidates":a["candidates"],"continuous_exact_candidates":a["exact_candidates"],"continuous_mixed_groups":a["mixed_exact_groups"],"adapter_changed":a["adapter_changed"],"reference_unchanged":a["reference_unchanged"],"resume_exact_tensor_match":True,"held_out_oracles_removed":True,"passed":True}
    write_json(root/"summary.json",result); return result
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--output",required=True); a=p.parse_args(); print(smoke(a.output))
if __name__=="__main__": main()
