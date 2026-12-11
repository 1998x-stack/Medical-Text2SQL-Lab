"""Typed scalar, ordered sequence, and multiset comparison."""
from collections import Counter
import math

def valid_value(v):
    return v is None or type(v) in (int,str) or (type(v) is float and math.isfinite(v))

def valid_result(x):
    return isinstance(x,dict) and type(x.get("columns")) is int and x["columns"]>0 and isinstance(x.get("rows"),list) and all(isinstance(r,list) and len(r)==x["columns"] and all(valid_value(v) for v in r) for r in x["rows"])

def equal_value(a,b):
    if type(a) is not type(b): return False
    if type(a) is float: return math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-6)
    return a==b

def equal_row(a,b):
    return len(a)==len(b) and all(equal_value(x,y) for x,y in zip(a,b))

def key(row):
    # Preserve type: True/1, integer/float, NULL/string are not interchangeable.
    return tuple((type(v).__name__,v) for v in row)

def compare(actual,gold,shape):
    if shape not in {"scalar_int","scalar_real","rows","ordered"}: raise ValueError("unknown shape")
    if not valid_result(gold): raise ValueError("invalid oracle")
    if shape.startswith("scalar"):
        if gold["columns"]!=1 or len(gold["rows"])!=1: raise ValueError("bad scalar oracle")
        v=gold["rows"][0][0]
        if shape=="scalar_int" and type(v) is not int: raise ValueError("expected integer oracle")
        if shape=="scalar_real" and v is not None and type(v) not in (int,float): raise ValueError("expected real oracle")
    if not valid_result(actual) or actual["columns"]!=gold["columns"]: return {"exact":False,"partial":0.0}
    a=actual["rows"]; b=gold["rows"]
    if shape.startswith("scalar"):
        exact=len(a)==1 and equal_row(a[0],b[0])
        return {"exact":exact,"partial":float(exact)}
    if shape=="ordered":
        hits=sum(equal_row(x,y) for x,y in zip(a,b))
    else:
        # Canonical typed multiset: exact values for row results, preserving duplicates.
        hits=sum((Counter(map(key,a)) & Counter(map(key,b))).values())
    exact=hits==len(a)==len(b)
    return {"exact":exact,"partial":1.0 if not a and not b else 2*hits/(len(a)+len(b))}
