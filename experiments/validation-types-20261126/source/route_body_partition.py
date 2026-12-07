"""Keep repeated, interleaved incompatible bodies out of one review card."""
import hashlib
from animal_review_routes import cosine


def observed_pair(groups,vectors,presence,data,jpeg_at,body_support):
    """Lighting/pose changes alone cannot prove a second physical body."""
    if not data or jpeg_at is None or body_support is None:return False
    from collections import defaultdict
    from cat_vector_tracker import coverage,center,diagonal
    import numpy as np
    frames=defaultdict(list)
    for p in data.get('proposals',[]):
        if p.get('proposal_source')=='observed-body' and p['confidence']>=.55:frames[p['frame']].append(p)
    def label(frame,box):
        image=jpeg_at(frame,box)
        if image is None:return None
        raw=image.tobytes()if hasattr(image,'tobytes')else image
        digest=hashlib.sha256(raw).hexdigest();evidence=getattr(presence,'evidence',{})
        if digest not in evidence and len(evidence)>=256:return None
        if presence(raw).get('person_veto'):return None
        f=evidence.get(digest,{})
        if f.get('quality_score',0)<.2 or not f.get('embedding'):return None
        scores=[max(cosine(f['embedding'],vectors[t['key']])for t in group)for group in groups]
        supported=[any(body_support(t,frame,box)for t in group)for group in groups]
        return scores,supported
    for at,rows in sorted(frames.items()):
        for i,a in enumerate(rows):
            for b in rows[:i]:
                x,y=a['box'],b['box']
                if max(coverage(x,y),coverage(y,x))>=.85:continue
                if np.linalg.norm(center(x)-center(y))<.25*max(diagonal(x),diagonal(y)):continue
                left,right=label(at,x),label(at,y)
                if left is None or right is None:continue
                # Overlap can contaminate one body crop with the other body.
                # Resolve the two original-pixel observations together, with
                # exclusive ownership and a clear combined assignment margin.
                # Neither observation may prefer the opposite identity.
                a,sa=left;b,sb=right
                for i,j in ((0,1),(1,0)):
                    if (a[i]>=.6 and b[j]>=.6 and a[i]>=a[j] and b[j]>=b[i]
                            and a[i]+b[j]-a[j]-b[i]>=.3 and sa[i] and sb[j]):return True
    return False


def partition(tracks, owners, presence, *, data=None,jpeg_at=None,body_support=None):
    updated = dict(owners)
    audit = []
    next_owner = max((v for v in owners.values() if v is not None),default=-1)+1
    for component in sorted({v for v in owners.values() if v is not None}):
        members = [t for t in tracks if owners.get(t['key']) == component]
        if len(members) < 2:
            continue
        vectors = {}
        largest = max((t['review_crop_box'][2]-t['review_crop_box'][0])*
                      (t['review_crop_box'][3]-t['review_crop_box'][1]) for t in members)
        useful = []
        observations=[]
        seen=set()
        for t in members:
            observations.append(t)
            observations.extend(dict(t,**dict(v,key=t['key']+'#view:'+str(v['seconds']),
                crop_seconds=v['seconds'],review_crop_box=v['box']))
                for v in t.get('views',[]) if v.get('box'))
        for t in observations:
            digest=hashlib.sha256(t['crop_jpeg']).hexdigest()
            if digest in seen:continue
            seen.add(digest)
            a,b,c,d = t['review_crop_box']
            if min(c-a,d-b)<48 or (c-a)*(d-b)<largest*.25:
                continue
            evidence=getattr(presence,'evidence',{})
            if digest not in evidence and len(evidence)>=256:continue
            presence(t['crop_jpeg'])
            feature = getattr(presence,'evidence',{}).get(hashlib.sha256(t['crop_jpeg']).hexdigest(),{})
            if feature.get('quality_score',0) < .2 or not feature.get('embedding'):
                continue
            vectors[t['key']] = feature['embedding']
            useful.append(t)
        clusters = []
        for t in sorted(useful,key=lambda t:(t['crop_seconds'],t['key'])):
            compatible = [g for g in clusters if all(cosine(vectors[t['key']],vectors[p['key']])>=.6 for p in g)]
            if len(compatible)==1:
                compatible[0].append(t)
            else:
                clusters.append([t])
        strong = [g for g in clusters if len(g)>=2 and
                  max(t['crop_seconds'] for t in g)-min(t['crop_seconds'] for t in g)>=.5]
        if len(strong)!=2:
            continue
        left,right = strong
        if max(cosine(vectors[a['key']],vectors[b['key']]) for a in left for b in right)>.4:
            continue
        # Repeated different appearances in sequence may be different views
        # of one animal. Require both observed appearance lifetimes to overlap.
        overlap = min(max(t['crop_seconds']for t in g)for g in strong)-max(min(t['crop_seconds']for t in g)for g in strong)
        if overlap < .5:
            continue
        if not observed_pair(strong,vectors,presence,data,jpeg_at,body_support):continue
        targets = [component,next_owner]
        next_owner += 1
        assigned = [[],[]]
        for t in members:
            feature = getattr(presence,'evidence',{}).get(hashlib.sha256(t['crop_jpeg']).hexdigest(),{})
            vector = feature.get('embedding')
            scores = [max((cosine(vector,vectors[p['key']])for p in g),default=-1)for g in strong]
            winner = 0 if scores[0]>=scores[1] else 1
            if scores[winner]<.6 or scores[winner]-scores[1-winner]<.15:
                updated[t['key']] = next_owner
                next_owner += 1
            else:
                updated[t['key']] = targets[winner]
                assigned[winner].append(t['key'])
        audit.append(dict(component=component,groups=assigned,reason='repeated interleaved incompatible bodies'))
    return updated,audit
