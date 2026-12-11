"""Bounded execution-first reward, with explicit invalid group semantics."""
import json
import re
from medsql.provenance import digest
from .comparator import compare

def invalid(detail):
    return {"valid":False,"reward":None,"status":detail,"exact":False}

def candidate_error(status, penalty=-0.2):
    return {"valid":True,"reward":penalty,"status":status,"exact":False,"components":{}}

def jaccard(a,b):
    a=set(a); b=set(b)
    return len(a&b)/len(a|b) if a or b else 1.0

def bigrams(sql):
    t=re.findall(r"[a-z_][a-z_0-9]*|\d+|[^\s]",sql.lower())
    return set(zip(t,t[1:]))

def parse(completion):
    if not isinstance(completion,str) or len(completion.encode("utf-8"))>28000: raise ValueError("invalid completion")
    obj=json.loads(completion)
    if not isinstance(obj,dict): raise ValueError("invalid completion")
    if set(obj)=={"status","sql"} and obj["status"]=="sql" and isinstance(obj["sql"],str):
        return obj
    if set(obj)=={"status","reason"} and obj["status"]=="unanswerable" and isinstance(obj["reason"],str):
        return obj
    raise ValueError("invalid completion")

def score(task,completion,verifier,shaped=True):
    try:
        answerability=task["answerability"]
        gold=task["gold_results"]
        if digest(gold)!=task["oracle_digest"] or answerability not in {"answerable","unanswerable"}: return invalid("ORACLE_ERROR")
        if answerability=="answerable":
            if set(gold)!=set(task["snapshot_ids"]) or not gold or len(task["snapshot_ids"])<2: return invalid("ORACLE_ERROR")
            for ref in gold.values(): compare(ref,ref,task["shape"])
        elif gold or not task.get("reason"): return invalid("ORACLE_ERROR")
    except Exception:
        return invalid("ORACLE_ERROR")
    if answerability=='answerable' and not verifier.healthy(task['snapshot_ids']): return invalid('INFRA_ERROR')
    try: obj=parse(completion)
    except (ValueError,TypeError): return candidate_error("FORMAT",0.0 if not shaped else -0.2)
    if answerability=="unanswerable":
        exact=obj["status"]=="unanswerable" and obj["reason"]==task["reason"]
        return {"valid":True,"reward":3.0 if exact else 0.0,"status":"ABSTENTION","exact":exact,"components":{"execution":0.0,"abstention":3.0 if exact else 0.0}}
    if obj["status"]!="sql": return candidate_error("INCORRECT_ABSTENTION",0.0)
    sql=obj["sql"]; matches=[]; reads=set(); candidate_failure=None
    for sid,ref in gold.items():
        result=verifier.execute(sid,sql)
        status=result["status"]
        if status=="INFRA_ERROR": return invalid("INFRA_ERROR")
        if status!="OK":
            candidate_failure=candidate_failure or status
            continue
        matches.append(compare(result,ref,task["shape"])); reads.update(result.get("tables",[]))
    if candidate_failure:
        return candidate_error(candidate_failure,-0.2 if shaped and candidate_failure=="POLICY" else 0.0)
    exact=all(x["exact"] for x in matches)
    partial=sum(x["partial"] for x in matches)/len(matches)
    components={"execution":3.0*exact,"partial":0.10*(not exact)*partial,"format":0.05,"syntax_execution":0.10,"schema":0.08*jaccard(reads,task["required_tables"]),"ngram":0.04*jaccard(bigrams(sql),bigrams(task["gold_sql"]))}
    if not shaped: components={k:v if k=="execution" else 0.0 for k,v in components.items()}
    return {"valid":True,"status":"OK","exact":exact,"reward":sum(components.values()),"components":components,"worlds":matches}

def score_group(task,completions,verifier,shaped=True):
    scores=[score(task,c,verifier,shaped) for c in completions]
    return {"valid":bool(scores) and all(s["valid"] for s in scores),"scores":scores}
