"""Reviewed template registry; no arbitrary user SQL interpolation."""
import json
import re
from pathlib import Path
from medsql.data.schema import TABLES

TEMPLATES = json.loads(Path(__file__).with_name("templates.json").read_text(encoding="utf-8"))
BY_ID = {x["id"]:x for x in TEMPLATES}

def literal(value):
    if type(value) is int:
        return str(value)
    if isinstance(value,str):
        return "'" + value.replace("'","''") + "'"
    raise TypeError("unsupported template parameter")

def render(template, index):
    params={k:v[index] for k,v in template["params"].items()}
    sql=re.sub(r":([a-z_]+)",lambda m:literal(params[m[1]]),template["sql"])
    question=template["question"].format(**params)
    return question,sql,params

def validate_registry():
    if len(BY_ID)!=31 or len(TEMPLATES)!=31:
        raise ValueError("expected 31 families")
    signatures=set()
    for t in TEMPLATES:
        if t["family_id"]!=t["id"] or t["split"] not in ("train","validation","test"):
            raise ValueError("invalid family")
        if not set(t["tables"])<=set(TABLES):
            raise ValueError("unknown table")
        if any(len(v)!=5 for v in t["params"].values()):
            raise ValueError("expected five variants")
        # Explicit semantic family assignment + structural signature guard, not a general AST equivalence proof.
        sig=re.sub(r":[a-z_]+","?",re.sub(r"\s+"," ",t["sql"].lower())).strip()
        if sig in signatures:
            raise ValueError("duplicate template structure")
        signatures.add(sig)
        rendered=[render(t,i)[:2] for i in range(5)]
        if len(set(rendered))!=5:
            raise ValueError("duplicate variant")
