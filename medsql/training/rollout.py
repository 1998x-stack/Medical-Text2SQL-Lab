"""Unconstrained autoregressive sampling with one consistent temperature.

The actual sampling distribution and recomputed token logprobs share the
same temperature, no top-k/p, no repetition penalty, no forced answer.
"""
def prompt_ids(tokenizer,messages,cfg):
    ids=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
    if not ids or len(ids)+cfg.max_completion>cfg.max_length: raise ValueError("prompt plus rollout exceeds budget")
    return ids

def sample(model,prefix,tokenizer,cfg,device):
    import torch
    model.eval()
    tokens=[]; logps=[]; entropy=[]; cache=None
    with torch.no_grad():
        inp=torch.tensor([prefix],dtype=torch.long,device=device)
        for _ in range(cfg.max_completion):
            out=model(input_ids=inp,past_key_values=cache,use_cache=True,logits_to_keep=1)
            cache=out.past_key_values
            lp=torch.log_softmax(out.logits[0,-1].float()/cfg.temperature,dim=-1)
            if not torch.isfinite(lp).all(): raise RuntimeError("nonfinite rollout distribution")
            token=int(torch.multinomial(lp.exp(),1).item())
            tokens.append(token); logps.append(float(lp[token])); entropy.append(float(-(lp.exp()*lp).sum()))
            if token==tokenizer.eos_token_id: break
            inp=torch.tensor([[token]],dtype=torch.long,device=device)
    return {"tokens":tokens,"sampled_logps":logps,"text":tokenizer.decode(tokens,skip_special_tokens=True,clean_up_tokenization_spaces=False),"terminated":tokens[-1]==tokenizer.eos_token_id,"entropy":sum(entropy)/len(entropy)}

def token_logps(model,prefix,tokens,temperature,device):
    import torch
    # Input ends at the prefix of the last sampled token; retain only necessary logits.
    inp=torch.tensor([prefix+tokens[:-1]],dtype=torch.long,device=device)
    logits=model(input_ids=inp,use_cache=False,logits_to_keep=len(tokens)).logits[0].float()/temperature
    if logits.shape[0]!=len(tokens): raise ValueError("token/logit alignment")
    ids=torch.tensor(tokens,dtype=torch.long,device=device)
    return torch.log_softmax(logits,dim=-1).gather(-1,ids[:,None]).squeeze(-1)
