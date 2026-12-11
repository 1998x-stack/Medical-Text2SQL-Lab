"""Exact chat-template prefix masking; never truncate a supervised target."""
from medsql.verifier.reward import parse

def encode(tokenizer,row,max_length,max_completion):
    parse(row["completion"])
    messages=row["messages"]
    if [m["role"] for m in messages]!=["system","user"]: raise ValueError("unexpected prompt roles")
    prefix=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
    full=tokenizer.apply_chat_template(messages+[{"role":"assistant","content":row["completion"]}],tokenize=True,add_generation_prompt=False)
    n=len(prefix)
    if n==0 or full[:n]!=prefix or len(full)<=n: raise ValueError("chat template prefix mismatch or empty target: "+row["id"])
    suffix=full[n:]
    if tokenizer.eos_token_id is None or tokenizer.eos_token_id not in suffix: raise ValueError("assistant terminator missing: "+row["id"])
    # Decode target content, verify no unknown-token corruption or template mutation.
    if tokenizer.decode(suffix,skip_special_tokens=True,clean_up_tokenization_spaces=False).strip()!=row["completion"].strip():
        raise ValueError("completion round-trip mismatch: "+row["id"])
    if len(full)>max_length or len(suffix)>max_completion: raise ValueError("sequence budget exceeded: "+row["id"])
    return {"input_ids":full,"labels":[-100]*n+suffix,"target_tokens":len(suffix),"prompt_tokens":n}

def collate(rows,pad_id):
    if not rows or pad_id is None: raise ValueError("invalid batch")
    width=max(len(r["input_ids"]) for r in rows)
    ids=[]; labels=[]; attention=[]
    for r in rows:
        n=width-len(r["input_ids"])
        ids.append(r["input_ids"]+[pad_id]*n); labels.append(r["labels"]+[-100]*n); attention.append([1]*len(r["input_ids"])+[0]*n)
    return {"input_ids":ids,"labels":labels,"attention_mask":attention}
