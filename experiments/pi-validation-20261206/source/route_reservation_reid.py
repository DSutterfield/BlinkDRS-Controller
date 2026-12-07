"""Validate a conserved crossing with separated endpoints on original pixels."""
from itertools import permutations


def resolve(paths, audit, fps, jpeg, presence, source_size):
    import numpy as np
    from cat_vector_tracker import center,diagonal,coverage
    from animal_review_routes import cosine
    from pc_helper_wire import sha
    by_id={p['id']:p for p in paths}; events=audit.get('reservations',[])
    windows=[]
    for e in events:
        ids=tuple(sorted(e['reserved']))
        if windows and windows[-1]['ids']==ids and e['frame']-windows[-1]['end']<=fps*.5:
            windows[-1]['end']=e['frame'];windows[-1]['frames'].append(e['frame'])
        else:windows.append(dict(ids=ids,start=e['frame'],end=e['frame'],frames=[e['frame']]))
    accepted=[]
    def separated(boxes):
        def distinct(a,b):
            gap=max(a[0]-b[2],b[0]-a[2],a[1]-b[3],b[1]-a[3])
            short=min(a[2]-a[0],a[3]-a[1],b[2]-b[0],b[3]-b[1])
            return (min(coverage(a,b),coverage(b,a))<.01 and gap>=max(2.,.08*short) and
                    np.linalg.norm(center(a)-center(b))>.5*max(diagonal(a),diagonal(b)))
        return all(distinct(a,b)for i,a in enumerate(boxes)for b in boxes[:i])
    for window in windows[:4]:
        ids=window['ids']
        if not 2<=len(ids)<=4 or any(i not in by_id for i in ids):continue
        histories=[{at:v for at,v in by_id[i]['history'].items()if v.get('observed')and not v.get('ambiguous')}for i in ids]
        common=set.intersection(*(set(h)for h in histories))
        before=[at for at in common if window['start']-fps<=at<window['start'] and separated([h[at]['box']for h in histories])]
        after=[at for at in common if window['end']<at<=window['end']+fps*.75 and separated([h[at]['box']for h in histories])]
        if not before or not after:continue
        lo,hi=max(before),min(after)
        if hi-lo>fps*2.25:continue
        if any(lo<min(p['history'])<=hi for p in paths if p['id']not in ids):continue
        endpoints=[]
        for h in histories:
            at=max(t for t in h if lo<=t<window['start'])
            endpoints.append([(at,h[at]['box']),(hi,h[hi]['box'])])
        w,h=source_size
        if any(a<.04*w or b<.04*h or c>.96*w or d>.96*h for pair in endpoints for _,(a,b,c,d)in pair):continue
        features=[];unreliable=[]
        for pair in endpoints:
            row=[]
            for at,box in pair:
                pixels=jpeg(at,box)
                if pixels is None:break
                raw=pixels.tobytes()if hasattr(pixels,'tobytes')else pixels
                answer=presence(raw);f=getattr(presence,'evidence',{}).get(sha(raw),{})
                if f.get('quality_score',0)<.2 or not f.get('embedding'):break
                # These are existing conserved paths, not animal discovery.
                # A bad Type rank in a tiny endpoint cannot erase an animal.
                # It also cannot provide the clear match used below.
                if answer.get('person_veto'):unreliable.append(len(features))
                row.append(f)
            if len(row)!=2:break
            features.append(row)
        if len(features)!=len(ids):continue
        if len({f['embedding_model']for row in features for f in row})!=1:continue
        scores=[[cosine(a[0]['embedding'],b[1]['embedding'])for b in features]for a in features]
        strong=[i for i in range(len(ids))if i not in unreliable and scores[i][i]>=.45
                and scores[i][i]-max(v for j,v in enumerate(scores[i])if j!=i)>=.15
                and scores[i][i]-max(scores[j][i]for j in range(len(ids))if j!=i)>=.1]
        if len(strong)<len(ids)-1:continue
        expected=sum(scores[i][i]for i in strong)
        alternatives=[sum(scores[i][order[i]]for i in strong)for order in permutations(range(len(ids)))if tuple(order)!=tuple(range(len(ids)))]
        if expected-max(alternatives)<.15:continue
        # With all animals conserved inside the frame, N-1 unique matches
        # determine the last. No object is allowed to disappear or be born.
        accepted.append(dict(frames=window['frames'],reserved=list(ids),before=lo,after=hi,
                             scores=scores,clear_matches=[ids[i]for i in strong],unreliable_type_endpoints=[ids[i]for i in sorted(set(unreliable))],
                             assignment_margin=expected-max(alternatives),method='conserved_endpoint_reidentification'))
    return accepted
