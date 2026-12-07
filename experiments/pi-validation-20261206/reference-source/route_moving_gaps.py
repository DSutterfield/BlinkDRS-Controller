"""Link uniquely bracketed moving bodies, without re-identifying a weak middle view."""
from collections import defaultdict


def geometry(first,second,fps,size,maximum=1.1):
    import numpy as np
    from cat_vector_tracker import center,diagonal
    a,left=first;b,right=second
    if not a.get('detector')or not b.get('detector')or not left or not right:return None
    end,start=max(left),min(right);gap=(start-end)/fps
    if not 0<gap<=maximum or min(len(left),len(right))<max(4,round(fps*.25)):return None
    if a['seed']not in a.get('observed_boxes',{})or b['seed']not in b.get('observed_boxes',{}):return None
    x,y=left[end]['box'],right[start]['box'];scale=max(diagonal(x),diagonal(y));width,height=size
    for box in(x,y,a['box'],b['box']):
        if min(box[0],box[1],width-box[2],height-box[3])<diagonal(box):return None
    lo=max(min(left),end-max(3,round(fps*.24)));hi=min(max(right),start+max(3,round(fps*.24)))
    if lo==end or hi==start:return None
    va=(center(x)-center(left[lo]['box']))/((end-lo)/fps);vb=(center(right[hi]['box'])-center(y))/((hi-start)/fps)
    sa,sb=np.linalg.norm(va),np.linalg.norm(vb);shift=center(y)-center(x)
    if min(sa,sb)<scale*.25 or max(sa,sb)>2*min(sa,sb)or va@vb<.8*sa*sb or min(va@shift,vb@shift)<=0:return None
    forward=float(np.linalg.norm(center(x)+va*gap-center(y))/scale);backward=float(np.linalg.norm(center(y)-vb*gap-center(x))/scale)
    if max(forward,backward)>.6:return None
    return dict(end=end,start=start,gap_seconds=gap,left_box=list(x),right_box=list(y),forward_error=forward,backward_error=backward)


def view(meta,color,presence):
    raw=color.jpeg(meta['seed'],meta['box'])
    if raw is None:return None
    raw=raw.tobytes()if hasattr(raw,'tobytes')else bytes(raw);answer=presence(raw)
    if answer.get('person_veto')or answer.get('unavailable')or answer.get('quality_score',0)<.2:return None
    ranks=answer.get('type_ranks',[])
    if len(ranks)!=3:return None
    top=ranks[0];support=top.get('independent_similarities',[]);kind=None
    if (answer.get('animal_supported')and top['subject_type']in('Cat','Dog')and top['score']>=.75
            and top['score']-ranks[1]['score']>=.3 and len(support)>=2 and support[1]>=.45):kind=top['subject_type']
    from pc_helper_wire import sha
    return dict(strong_type=kind,source_sha256=sha(raw))


def unique(edges,left,right):
    return {b for a,b in edges if a==left}=={right}and {a for a,b in edges if b==right}=={left}


def inspect(routes,root,can_join,union,fps,color,presence,size):
    edges={};cache={}
    def info(i):
        if i not in cache:cache[i]=view(routes[i][0],color,presence)
        return cache[i]
    for i,a in enumerate(routes):
        for j,b in enumerate(routes):
            left,right=root(i),root(j)
            if left==right:continue
            proof=geometry(a,b,fps,size)
            if proof is not None:edges.setdefault((left,right),[]).append((i,j,proof))
    short={pair:items for pair,items in edges.items()if any(v[2]['gap_seconds']<=.36 for v in items)}
    proposals={}
    for (left,middle),items in short.items():
        if not unique(short,left,middle):continue
        for (mid,right),tail in short.items():
            if mid!=middle or len({left,middle,right})!=3 or not unique(short,middle,right):continue
            for i,j,first in items:
                if first['gap_seconds']>.36:continue
                for k,l,second in tail:
                    if second['gap_seconds']>.36 or second['start']-first['end']>fps*1.1:continue
                    outer_a,outer_b=info(i),info(l);interior=[info(n)for n in range(len(routes))if root(n)==middle]
                    if not outer_a or not outer_b or not outer_a['strong_type']or outer_a['strong_type']!=outer_b['strong_type']:continue
                    if not interior or any(v is None or v['strong_type']not in(None,outer_a['strong_type'])for v in interior):continue
                    if not all(can_join(a,b)for a,b in((left,middle),(middle,right),(left,right))):continue
                    proposals.setdefault((left,middle,right),dict(first=first,second=second,subject_type=outer_a['strong_type'],
                        source_sha256=[outer_a['source_sha256']]+[v['source_sha256']for v in interior]+[outer_b['source_sha256']]))
    accepted=[]
    for components,proof in sorted(proposals.items()):
        left,middle,right=components
        if not all(can_join(a,b)for a,b in((left,middle),(middle,right),(left,right))):continue
        if union(left,middle)and union(left,right):accepted.append(dict(components=list(components),**proof))
    # These pairs only schedule detector work, never authorize a path/card.
    searches=[]
    for (left,right),items in sorted(edges.items()):
        if root(left)==root(right)or not unique(edges,left,right)or not can_join(left,right):continue
        for i,j,proof in items:
            if proof['gap_seconds']<=.36:continue
            a,b=info(i),info(j)
            if a and b and a['strong_type']and a['strong_type']==b['strong_type']:
                searches.append(dict(**proof,subject_type=a['strong_type'],source_sha256=[a['source_sha256'],b['source_sha256']]))
                break
    return accepted,searches[:2]
