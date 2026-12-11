"""Local-only model loading, content-addressed base, LoRA or CUDA NF4."""
import os
from pathlib import Path
from medsql.provenance import digest,file_hash

TARGETS=("q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj")

def tree_hash(root):
    root=Path(root).resolve()
    if not root.is_dir(): raise ValueError("local model directory required")
    files={str(f.relative_to(root)):file_hash(f) for f in sorted(root.rglob("*")) if f.is_file()}
    if not files: raise ValueError("empty model directory")
    return digest(files)

def offline():
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",TOKENIZERS_PARALLELISM="false")

def load_base(path,quantization="none",device=None):
    offline()
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
    root=Path(path).resolve()
    if not root.is_dir(): raise ValueError("local weights directory required")
    device=device or ("cuda:0" if torch.cuda.is_available() else "cpu")
    kwargs={"local_files_only":True,"trust_remote_code":False,"use_safetensors":True}
    if quantization=="nf4":
        if not device.startswith("cuda") or not torch.cuda.is_available() or not torch.cuda.is_bf16_supported(): raise RuntimeError("NF4 recipe requires CUDA with BF16 support")
        kwargs.update(quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.bfloat16),device_map={"":device},torch_dtype=torch.bfloat16)
    elif quantization=="none": kwargs["torch_dtype"]=torch.float32
    else: raise ValueError("unknown quantization")
    tokenizer=AutoTokenizer.from_pretrained(str(root),local_files_only=True,trust_remote_code=False)
    if tokenizer.pad_token_id is None: tokenizer.pad_token=tokenizer.eos_token
    if tokenizer.eos_token_id is None or tokenizer.pad_token_id is None: raise ValueError("missing EOS/pad")
    model=AutoModelForCausalLM.from_pretrained(str(root),**kwargs)
    if quantization=="none": model.to(device)
    return model,tokenizer

def load_trainable(path,cfg,device,adapter=None):
    from peft import LoraConfig,get_peft_model,prepare_model_for_kbit_training,PeftModel
    model,tokenizer=load_base(path,cfg.quantization,device)
    names={n.rsplit(".",1)[-1] for n,_ in model.named_modules()}
    if not set(TARGETS)<=names: raise ValueError("base architecture missing Qwen-compatible LoRA targets")
    model.config.use_cache=False
    if cfg.quantization=="nf4":
        model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=cfg.gradient_checkpointing,gradient_checkpointing_kwargs={"use_reentrant":False})
    elif cfg.gradient_checkpointing:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant":False})
    if adapter is None:
        model=get_peft_model(model,LoraConfig(task_type="CAUSAL_LM",r=cfg.rank,lora_alpha=cfg.alpha,lora_dropout=cfg.dropout,target_modules=list(TARGETS),bias="none"))
    else: model=PeftModel.from_pretrained(model,str(adapter),is_trainable=True,local_files_only=True)
    trainable=[(n,p) for n,p in model.named_parameters() if p.requires_grad]
    if not trainable or any("lora_" not in n for n,_ in trainable): raise RuntimeError("unexpected trainable base parameters")
    return model,tokenizer
