"""Short whole-body handoffs with continuous fresh location evidence."""
from collections import defaultdict


def bridges(tracks,owners,data,weak_supported=()):
    from animal_review_routes import overlap
    from animal_vector_links import separated_sources
    from cat_vector_tracker import coverage,center,diagonal,sources,cost
    import numpy as np
    fps=data['fps'];groups=defaultdict(list)
    for t in tracks:
        if owners.get(t['key'])is not None:groups[owners[t['key']]].append(t)
    choices=[]
    for left,first in groups.items():
        for right,second in groups.items():
            if left==right or separated_sources(first+second,fps):continue
            earlier=max((v for t in first for v in sources(t,fps)),key=lambda v:v[0])
            later=min((v for t in second for v in sources(t,fps)),key=lambda v:v[0])
            lo,a=earlier;hi,b=later
            if not 0<hi-lo<=fps*2.25:continue
            rows=defaultdict(list)
            for p in data.get('proposals',[]):
                if not lo<p['frame']<hi or (p['confidence']<.35 and(p['frame'],tuple(p['box']))not in weak_supported):continue
                box=p['box']
                rows[p['frame']].append(p)
            if len(rows)<3:continue
            times=[lo,*sorted(rows),hi]
            if max(y-x for x,y in zip(times,times[1:]))>fps*.5:continue
            clean=True;previous=a;proof=[]
            path=dict(box=list(a),velocity=np.zeros(2),seen=lo/fps,samples=3,conservation=True,
                      history={lo:dict(box=list(a),observed=True,ambiguous=False)})
            prior=[v for t in first for v in sources(t,fps)if fps*.1<=lo-v[0]<=fps*1.1]
            if prior:
                before,box=max(prior,key=lambda v:v[0]);path['velocity']=(center(a)-center(box))/((lo-before)/fps)
            for at,values in sorted(rows.items()):
                unique=[]
                possible=[p for p in values if cost(path,p,at/fps,True,.5)is not None]
                for p in sorted(possible,key=lambda p:-p['confidence']):
                    if not any(min(coverage(p['box'],q['box']),coverage(q['box'],p['box']))>=.6 or
                               max(coverage(p['box'],q['box']),coverage(q['box'],p['box']))>=.85 and
                               np.linalg.norm(center(p['box'])-center(q['box']))<=.35*max(diagonal(p['box']),diagonal(q['box']))for q in unique):unique.append(p)
                if not unique:continue
                if len(unique)!=1:clean=False;break
                box=unique[0]['box']
                # A separately observed animal in this footprint makes the
                # handoff ambiguous, regardless of matching species labels.
                for t in tracks:
                    if owners.get(t['key'])in(left,right):continue
                    if any(abs(frame-at)<=max(1,round(fps*.1))and overlap(other,box)>.3 for frame,other in sources(t,fps)):
                        clean=False;break
                if not clean:break
                elapsed=at/fps-path['seen'];velocity=(center(box)-center(path['box']))/max(.125,elapsed)
                path.update(box=box,seen=at/fps,velocity=.5*path['velocity']+.5*velocity,samples=path['samples']+1)
                path['history'][at]=dict(box=box,observed=True,ambiguous=False)
                proof.append(dict(frame=at,box=box,confidence=unique[0]['confidence']));previous=box
            endpoint=(cost(path,dict(box=b),hi/fps,True,.5)is not None or
                      proof and hi-proof[-1]['frame']<=fps*.1 and overlap(previous,b)>=.5 and
                      previous[0]<=center(b)[0]<=previous[2]and previous[1]<=center(b)[1]<=previous[3])
            if clean and len(proof)>=3 and sum(p['confidence']>=.35 for p in proof)>=2 and endpoint and overlap(previous,b)>=.3:
                choices.append(dict(left=left,right=right,left_key=first[0]['key'],right_key=second[0]['key'],frames=proof,gap_seconds=(hi-lo)/fps,method='fresh_short_body_bridge'))
    return [p for p in choices if sum(q['left']==p['left']for q in choices)==1 and sum(q['right']==p['right']for q in choices)==1]
