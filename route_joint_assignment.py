"""Factor independent location assignments, retaining exact crossing ambiguity.

The four mutually competing path/eight box bound is unchanged per connected
group. Distant animals do not consume that group's combinatorial budget.
"""
def factored(paths,detections,seconds,allow_parts,max_gap,cost,enumerate_group):
    from cat_vector_tracker import coverage
    n=len(paths);m=len(detections);parent=list(range(n+m))
    def root(i):
        while parent[i]!=i:i=parent[i]
        return i
    def union(a,b):parent[root(b)]=root(a)
    for i,p in enumerate(paths):
        for j,d in enumerate(detections):
            if cost(p,d,seconds,allow_parts,max_gap)is not None:union(i,n+j)
    if allow_parts and any(p.get('conservation')for p in paths):
        for i,a in enumerate(detections):
            for j,b in enumerate(detections[:i]):
                if max(coverage(a['box'],b['box']),coverage(b['box'],a['box']))>=.8:union(n+i,n+j)
    groups=[]
    for component in sorted({root(i)for i in range(n)}):
        pi=[i for i in range(n)if root(i)==component];di=[j for j in range(m)if root(n+j)==component]
        if len(pi)>4 or len(di)>8:return None
        choices=enumerate_group([paths[i]for i in pi],[detections[j]for j in di],seconds,allow_parts,max_gap)
        if not choices:return None
        groups.append((pi,di,choices))
    baseline=[None]*n;total=0.
    for pi,di,choices in groups:
        total+=choices[0][0]
        for i,j in zip(pi,choices[0][1]):baseline[i]=None if j is None else di[j]
    result=[(total,tuple(baseline))]
    # Every differing assignment inside the ambiguity margin appears in a
    # single-group variation. Combinations cannot introduce another changed
    # path or a shared box because the groups are disjoint.
    for pi,di,choices in groups:
        for value,order in choices[1:]:
            delta=value-choices[0][0]
            if delta>=.15:break
            combined=list(baseline)
            for i,j in zip(pi,order):combined[i]=None if j is None else di[j]
            result.append((total+delta,tuple(combined)))
    result.sort(key=lambda v:v[0]);return result
