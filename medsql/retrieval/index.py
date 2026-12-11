"""Small deterministic Chinese lexical BM25 + hashed character-vector retrieval."""
from collections import Counter
import hashlib
import math
import re
import unicodedata

def tokens(text):
    text=unicodedata.normalize("NFKC",text).lower()
    result=[]
    for s in re.findall(r"[\u3400-\u9fff]+|[a-z0-9_]+",text):
        if re.fullmatch(r"[\u3400-\u9fff]+",s):
            result.extend(s); result.extend(s[i:i+2] for i in range(len(s)-1))
        else: result.append(s)
    return result

def vector(text,dim=512):
    out=Counter()
    for term in tokens(text):
        h=hashlib.sha256(term.encode()).digest()
        out[int.from_bytes(h[:4],"big")%dim]+=1 if h[4]&1 else -1
    norm=math.sqrt(sum(v*v for v in out.values()))
    return {k:v/norm for k,v in out.items()} if norm else {}

class HybridIndex:
    def __init__(self,documents):
        self.docs={k:Counter(tokens(v)) for k,v in documents.items()}
        self.vec={k:vector(v) for k,v in documents.items()}
        self.df=Counter(t for d in self.docs.values() for t in d)
        self.avg=sum(sum(d.values()) for d in self.docs.values())/max(1,len(self.docs))
    def rank(self,query):
        q=set(tokens(query)); qv=vector(query); n=len(self.docs)
        bm={}; dense={}
        for k,d in self.docs.items():
            dl=sum(d.values())
            bm[k]=sum(math.log(1+(n-self.df[t]+.5)/(self.df[t]+.5))*d[t]*2.5/(d[t]+1.5*(.25+.75*dl/max(1,self.avg))) for t in q if d[t])
            dense[k]=sum(v*self.vec[k].get(i,0) for i,v in qv.items())
        scores=Counter()
        for ranks in (bm,dense):
            for pos,(k,v) in enumerate(sorted(ranks.items(),key=lambda kv:(-kv[1],kv[0])),1):
                if v>0: scores[k]+=1/(60+pos)
        return sorted(scores,key=lambda k:(-scores[k],k))
