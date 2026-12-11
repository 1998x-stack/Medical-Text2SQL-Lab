"""Authorized shortest paths; never invent join edges."""
from collections import deque
from medsql.data.schema import LINKS

def edges_for(allowed):
    edges=[]
    for edge in LINKS:
        p,pc=edge["parent"].rsplit(".",1); c,cc=edge["child"].rsplit(".",1)
        if pc in allowed.get(p,[]) and cc in allowed.get(c,[]):
            edges.append((p,pc,c,cc))
    return edges

def expand(seeds,allowed,max_tables=14):
    edges=edges_for(allowed); graph={t:set() for t in allowed}
    for p,_,c,_ in edges: graph[p].add(c); graph[c].add(p)
    selected=list(dict.fromkeys(seeds))
    if len(selected)>max_tables: raise ValueError("too many seeds")
    connected=set(selected[:1])
    for target in selected[1:]:
        queue=deque((t,[t]) for t in sorted(connected)); seen=set(connected); path=None
        while queue:
            t,trail=queue.popleft()
            if t==target: path=trail; break
            for nxt in sorted(graph[t]):
                if nxt not in seen: seen.add(nxt); queue.append((nxt,trail+[nxt]))
        if path and len(set(selected)|set(path))<=max_tables:
            for t in path:
                if t not in selected: selected.append(t)
            connected.update(path)
        else: connected.add(target)
    return selected,[{"parent":p+"."+pc,"child":c+"."+cc} for p,pc,c,cc in edges if p in selected and c in selected]
