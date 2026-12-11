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
    def __init__(self,path,max_tokens=1024,context_tokens=8192,adapter=None,quantization="none",device=None):
        from pathlib import Path
        from medsql.training.model import load_base,tree_hash
        from medsql.training.checkpoint import verify
        from medsql.provenance import digest
        root=Path(path).resolve()
        self.base_revision=tree_hash(root)
        self.fixture=(root/"medsql_fixture.json").exists()
        self.adapter_id=None
        if adapter is not None:
            m=verify(adapter)
            identity=m["identity"]
            if identity["base_revision"]!=self.base_revision or identity["config"]["quantization"]!=quantization: raise ValueError("adapter base or precision mismatch")
            self.adapter_id=m["checkpoint_id"]; self.fixture=self.fixture or identity["fixture"]
        self.model,self.tokenizer=load_base(root,quantization,device)
        if adapter is not None:
            from peft import PeftModel
            self.model=PeftModel.from_pretrained(self.model,str(Path(adapter)/"adapter"),is_trainable=False,local_files_only=True)
        self.model.eval(); self.model.config.use_cache=True
        import torch
        self.torch=torch; self.max_tokens=max_tokens; self.context_tokens=context_tokens; self.quantization=quantization
        self.revision=digest({"base":self.base_revision,"adapter":self.adapter_id,"quantization":quantization})
        self.generation_config={"max_tokens":max_tokens,"context_tokens":context_tokens,"quantization":quantization,"do_sample":False,"base_revision":self.base_revision,"adapter_id":self.adapter_id}
    def generate(self,messages):
        ids=self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,return_tensors="pt")
        if ids.shape[-1]+self.max_tokens>self.context_tokens: raise ValueError("local token budget exceeded")
        ids=ids.to(self.model.device)
        with self.torch.inference_mode():
            out=self.model.generate(input_ids=ids,attention_mask=self.torch.ones_like(ids),do_sample=False,max_new_tokens=self.max_tokens,pad_token_id=self.tokenizer.pad_token_id)
        generated=out[0,ids.shape[-1]:]
        return Completion(self.tokenizer.decode(generated,skip_special_tokens=True),self.revision,usage={"prompt_tokens":int(ids.shape[-1]),"completion_tokens":int(generated.shape[-1])})
