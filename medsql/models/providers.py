"""Explicitly opt-in external synthetic benchmark and offline local model."""
from dataclasses import dataclass
import json
import os
from urllib.request import Request,build_opener,HTTPRedirectHandler,ProxyHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

@dataclass(frozen=True)
class Completion:
    text: str
    model: str
    response_id: str|None=None
    usage: dict|None=None

class FixtureProvider:
    name="fixture-not-a-model"
    revision="fixed-negative-control-v1"
    def generate(self,messages):
        return Completion('{"status":"sql","sql":"SELECT -1"}',self.name)

class DeepSeekProvider:
    name="deepseek"
    def __init__(self,max_tokens=1024):
        if os.environ.get("MEDSQL_ALLOW_SYNTHETIC_BASELINE_API")!="1":
            raise ValueError("explicit synthetic benchmark API consent required")
        self.key=os.environ.get("DEEPSEEK_API_KEY","")
        if not self.key or "replace-with" in self.key: raise ValueError("real DeepSeek key required")
        self.base=os.environ.get("DEEPSEEK_BASE_URL","https://api.deepseek.com").rstrip("/")
        if self.base not in ("https://api.deepseek.com","https://api.deepseek.com/v1"): raise ValueError("official HTTPS endpoint required")
        self.revision=os.environ.get("DEEPSEEK_MODEL","deepseek-flash")
        if not 1<=max_tokens<=4096: raise ValueError("invalid generation limit")
        self.max_tokens=max_tokens
    def generate(self,messages):
        payload={"model":self.revision,"messages":messages,"stream":False,"temperature":0,"max_tokens":self.max_tokens,"thinking":{"type":"disabled"},"response_format":{"type":"json_object"}}
        req=Request(self.base+"/chat/completions",data=json.dumps(payload,ensure_ascii=False).encode(),headers={"Authorization":"Bearer "+self.key,"Content-Type":"application/json"},method="POST")
        try:
            with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=60) as f: raw=f.read(1000001)
            if len(raw)>1000000: raise ValueError("oversized response")
            obj=json.loads(raw); choice=obj["choices"][0]
            text=choice["message"].get("content") or ""
            if not isinstance(text,str) or len(text.encode())>28000: raise ValueError("invalid response")
            # A truncated or empty model response is preserved as invalid completion, not silently repaired.
            return Completion(text if choice.get("finish_reason")=="stop" else "",str(obj.get("model",self.revision)),obj.get("id"),obj.get("usage"))
        except Exception as e:
            raise RuntimeError("provider failure: "+type(e).__name__) from None

class LocalProvider:
    name="local-hf"
    def __init__(self,path,max_tokens=1024,context_tokens=8192):
        from pathlib import Path
        root=Path(path).resolve()
        if not root.is_dir(): raise ValueError("local weights directory required")
        os.environ["HF_HUB_OFFLINE"]="1"
        os.environ["TRANSFORMERS_OFFLINE"]="1"
        import torch
        from transformers import AutoTokenizer,AutoModelForCausalLM
        from medsql.provenance import digest,file_hash
        self.revision=digest({str(f.relative_to(root)):file_hash(f) for f in sorted(root.rglob("*")) if f.is_file()})
        self.tokenizer=AutoTokenizer.from_pretrained(str(root),local_files_only=True,trust_remote_code=False)
        self.model=AutoModelForCausalLM.from_pretrained(str(root),local_files_only=True,trust_remote_code=False,torch_dtype="auto")
        self.model.to("cuda" if torch.cuda.is_available() else "cpu").eval()
        self.torch=torch; self.max_tokens=max_tokens; self.context_tokens=context_tokens
    def generate(self,messages):
        ids=self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,return_tensors="pt")
        if ids.shape[-1]+self.max_tokens>self.context_tokens: raise ValueError("local token budget exceeded")
        ids=ids.to(self.model.device)
        with self.torch.inference_mode():
            out=self.model.generate(input_ids=ids,attention_mask=self.torch.ones_like(ids),do_sample=False,max_new_tokens=self.max_tokens,pad_token_id=self.tokenizer.pad_token_id if self.tokenizer.pad_token_id is not None else self.tokenizer.eos_token_id)
        generated=out[0,ids.shape[-1]:]
        return Completion(self.tokenizer.decode(generated,skip_special_tokens=True),self.revision,usage={"prompt_tokens":int(ids.shape[-1]),"completion_tokens":int(generated.shape[-1])})
