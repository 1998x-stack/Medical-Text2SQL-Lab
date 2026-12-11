"""Real CPU gradient/checkpoint integration test with locally initialized tiny Qwen2.

No pretrained weights, no network, not a model quality benchmark.
"""
import argparse
from pathlib import Path
from medsql.provenance import canonical_json,digest,file_hash,write_json
from .config import SFTConfig
from .sft import run
from .checkpoint import verify

def smoke(output):
    import torch
    from tokenizers import Tokenizer,models,pre_tokenizers,decoders
    from transformers import PreTrainedTokenizerFast,Qwen2Config,Qwen2ForCausalLM
    root=Path(output); root.mkdir(parents=True,exist_ok=False)
    base=root/"tiny-base"; base.mkdir()
    specials=["<|pad|>","<|im_end|>","<|im_start|>","<|unk|>"]
    vocab={t:i for i,t in enumerate(specials+sorted(pre_tokenizers.ByteLevel.alphabet()))}
    raw=Tokenizer(models.BPE(vocab=vocab,merges=[],unk_token=specials[3]))
    raw.pre_tokenizer=pre_tokenizers.ByteLevel(add_prefix_space=False); raw.decoder=decoders.ByteLevel()
    tok=PreTrainedTokenizerFast(tokenizer_object=raw,pad_token=specials[0],eos_token=specials[1],unk_token=specials[3],additional_special_tokens=[specials[2]])
    tok.chat_template="{% for m in messages %}{{ '<|im_start|>' + m['role'] + '\\n' + m['content'] + '<|im_end|>\\n' }}{% endfor %}{% if add_generation_prompt %}{{ '<|im_start|>assistant\\n' }}{% endif %}"
    tok.save_pretrained(base)
    torch.manual_seed(123); model=Qwen2ForCausalLM(Qwen2Config(vocab_size=len(tok),hidden_size=32,intermediate_size=64,num_hidden_layers=1,num_attention_heads=4,num_key_value_heads=2,max_position_embeddings=512,bos_token_id=2,eos_token_id=1,pad_token_id=0))
    model.save_pretrained(base,safe_serialization=True)
    write_json(base/"medsql_fixture.json",{"kind":"random-initialized-tiny-qwen2","not_model_benchmark":True})
    del model
    export=root/"tiny-export"; export.mkdir()
    rows=[]
    for i in range(3):
        messages=[{"role":"system","content":"Return SQL JSON."},{"role":"user","content":f"Synthetic query {i}."}]
        rows.append({"id":f"fixture-{i}","family_id":"fixture","split":"train","messages":messages,"completion":canonical_json({"status":"sql","sql":f"SELECT {i}"}),"prompt_sha256":digest(messages),"example_ids":[]})
    (export/"train.jsonl").write_text("".join(canonical_json(r)+"\n" for r in rows),encoding="utf-8")
    m={"version":"p05-export-v1","synthetic":True,"split":"train","dataset_id":"tiny-fixture","mode":"B0","top_tables":8,"count":3,"source_count":3,"dropped":[],"train_sha256":file_hash(export/"train.jsonl")}; m["export_id"]=digest(m); write_json(export/"manifest.json",m)
    cfg=SFTConfig(steps=3,accumulation=2,max_length=512,max_completion=128,rank=4,alpha=8,dropout=.05,quantization="none",checkpoint_every=1,gradient_checkpointing=False)
    uninterrupted=run(export,base,root/"continuous",cfg,device="cpu")
    first=run(export,base,root/"paused",cfg,stop_after=1,device="cpu")
    resumed=run(export,base,root/"resumed",cfg,resume=root/"paused"/first["checkpoint"],device="cpu")
    if uninterrupted["adapter_tensor_sha256"]!=resumed["adapter_tensor_sha256"]: raise RuntimeError("resume did not reproduce continuous adapter")
    from medsql.models.providers import LocalProvider
    a=LocalProvider(base,max_tokens=8,context_tokens=512,adapter=root/"resumed"/resumed["checkpoint"])
    b=LocalProvider(base,max_tokens=8,context_tokens=512,adapter=root/"continuous"/uninterrupted["checkpoint"])
    if a.generate(rows[0]["messages"]).text!=b.generate(rows[0]["messages"]).text: raise RuntimeError("reload predictions differ")
    result={"fixture":True,"device":"cpu","quantization":"none","actual_optimizer_updates":3+1+2,"resume_exact_tensor_match":True,"reload_prediction_match":True,"adapter_changed":uninterrupted["adapter_changed"],"checkpoint_id":resumed["checkpoint_id"],"adapter_tensor_sha256":resumed["adapter_tensor_sha256"],"passed":True}
    write_json(root/"summary.json",result); return result

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--output",required=True); a=p.parse_args(); print(smoke(a.output))
if __name__=="__main__": main()
