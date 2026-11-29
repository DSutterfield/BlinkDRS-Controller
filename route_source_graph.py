"""Source-specific, observed body continuations can split a drifted component.

Original photographs are vertices. Fresh locations connect them; existing
component IDs are tentative and cannot erase simultaneous body separation.
"""
from collections import defaultdict


def repair(tracks,owners,data,presence,weak_supported=(),velocity_hints=None):
    from cat_vector_tracker import sources,center,diagonal,coverage,cost
    from animal_review_routes import overlap,cosine
    from animal_vector_links import separated_sources
    from pc_helper_wire import sha
    import numpy as np
    fps=data['fps'];features=getattr(presence,'evidence',{});rows=defaultdict(list);hints=velocity_hints or {}
    for p in data.get('proposals',[]):
        if p['confidence']>=.35 or(p['frame'],tuple(p['box']))in weak_supported:rows[p['frame']].append(p)
    times=sorted(rows);photos={t['key']:sources(t,fps)for t in tracks};known={}
    for t in tracks:
        answer=presence(t['crop_jpeg']);at=round(t['crop_seconds']*fps);box=t['review_crop_box']
        # Unknown Type does not erase a freshly observed animal body. This
        # only associates an existing source; it cannot discover an animal
        # or turn the detector's proposed species into a confirmed Type.
        body=any(p.get('subject_type')in('Cat','Dog')and p['confidence']>=.55 and min(coverage(box,p['box']),coverage(p['box'],box))>=.6 for p in rows.get(at,[]))
        known[t['key']]=not answer.get('person_veto')and(t['subject_type']in('Cat','Dog')or answer.get('animal_supported',False)or body)
    def unique(values):
        result=[]
        for p in sorted(values,key=lambda p:-p['confidence']):
            if not any(min(coverage(p['box'],q['box']),coverage(q['box'],p['box']))>=.6 or max(coverage(p['box'],q['box']),coverage(q['box'],p['box']))>=.85 for q in result):result.append(p)
        return result
    def match(body,box,part=False):
        if min(coverage(body,box),coverage(box,body))>=.6:return True
        if not part:return False
        area=lambda b:(b[2]-b[0])*(b[3]-b[1]);pad=.2*max(body[2]-body[0],body[3]-body[1]);expanded=np.asarray(body)+[-pad,-pad,pad,pad]
        return area(box)<.5*area(body)and coverage(expanded,box)>=.8
    edges=[]
    for a in tracks:
        if not known[a['key']]:continue
        lo,box=max(photos[a['key']],key=lambda v:v[0]);velocity=np.zeros(2)
        prior=[v for v in photos[a['key']]if fps*.1<=lo-v[0]<=fps*1.1]
        if not prior:
            prior=[v for t in tracks if t is not a and owners.get(t['key'])is not None and owners.get(t['key'])==owners.get(a['key'])for v in photos[t['key']]if fps*.1<=lo-v[0]<=fps*1.1]
        if prior:
            at,previous=max(prior,key=lambda v:v[0]);velocity=(center(box)-center(previous))/((lo-at)/fps)
        if lo==round(a['crop_seconds']*fps):
            hint=hints.get((lo,tuple(a['review_crop_box'])))
            if hint is not None:velocity=np.asarray(hint)
        path=dict(box=list(box),velocity=velocity,seen=lo/fps,samples=3,conservation=True,
                  history={lo:dict(box=list(box),observed=True,ambiguous=False)})
        targets=defaultdict(list)
        for b in tracks:
            at=round(b['crop_seconds']*fps)
            if a is b or not known[b['key']]or not 0<=at-lo<=fps*8 or separated_sources([a,b],fps):continue
            targets[at].append(b)
        if not targets:continue
        count=0;strong=0;history=[];stop=max(targets)
        for at in sorted(set(t for t in times if lo<=t<=stop)|set(targets)):
            if at/fps-path['seen']>.5:break
            if at>lo and at in rows:
                candidates=unique([p for p in rows[at]if cost(path,p,at/fps,True,.5)is not None])
                if len(candidates)>1:
                    candidates.sort(key=lambda p:cost(path,p,at/fps,True,.5))
                    if cost(path,candidates[1],at/fps,True,.5)-cost(path,candidates[0],at/fps,True,.5)<.15:break
                    candidates=candidates[:1]
                if candidates:
                    p=candidates[0];body=p['box'];conflict=False
                    for other in tracks:
                        if other is a or not separated_sources([a,other],fps):continue
                        if any(abs(frame-at)<=max(1,round(fps*.1))and min(coverage(body,ob),coverage(ob,body))>=.3 for frame,ob in photos[other['key']]):conflict=True;break
                    if conflict:break
                    elapsed=at/fps-path['seen'];v=(center(body)-center(path['box']))/max(.125,elapsed)
                    path.update(box=body,seen=at/fps,velocity=.5*path['velocity']+.5*v,samples=path['samples']+1)
                    path['history'][at]=dict(box=body,observed=True,ambiguous=False);history.append(dict(frame=at,box=body,confidence=p['confidence']));count+=1;strong+=p['confidence']>=.35
            for b in targets.get(at,[]):
                age=at/fps-path['seen'];shared=at==lo
                if shared:
                    f=features.get(sha(a['crop_jpeg']),{});g=features.get(sha(b['crop_jpeg']),{});score=cosine(f.get('embedding',a.get('embedding')),g.get('embedding',b.get('embedding')))
                    if score<.65:continue
                elif count<3 or strong<2:continue
                if age>.5 or not match(path['box'],b['review_crop_box'],part=True):continue
                edges.append(dict(left=a['key'],right=b['key'],frames=list(history),gap_seconds=(at-lo)/fps,method='exclusive_observed_source_continuation'))
    # Construct only physically compatible source components. This graph is
    # independent of old point/box component IDs, so a drift can be peeled out.
    keys={t['key']:i for i,t in enumerate(tracks)};parent=list(range(len(tracks)))
    def root(i):
        while parent[i]!=i:i=parent[i]
        return i
    accepted=[]
    for edge in sorted(edges,key=lambda e:(e['gap_seconds'],e['left'],e['right'])):
        left,right=root(keys[edge['left']]),root(keys[edge['right']])
        if left==right:continue
        members=[t for i,t in enumerate(tracks)if root(i)in(left,right)]
        if separated_sources(members,fps):continue
        parent[right]=left;accepted.append(edge)
    components=defaultdict(list)
    for i,t in enumerate(tracks):components[root(i)].append(t)
    linked={c:g for c,g in components.items()if len(g)>=2}
    token_choices=defaultdict(list)
    for c,g in linked.items():
        for token in{owners.get(t['key'])for t in g}-{None}:
            token_choices[token].append((min(t['crop_seconds']for t in g if owners.get(t['key'])==token),c))
    # Preserve the earliest observed prefix of a prior component; later
    # incompatible bodies receive a different token instead of all siblings.
    token_owner={}
    for token,choices in token_choices.items():
        compatible=[]
        for _,c in sorted(choices):
            if all(not separated_sources(linked[c]+linked[other],fps)for other in compatible):compatible.append(c)
        token_owner[token]=set(compatible)
    updated=dict(owners);next_owner=max((v for v in owners.values()if v is not None),default=-1)+1;changes=[]
    for c,g in sorted(linked.items(),key=lambda p:min(t['crop_seconds']for t in p[1])):
        tokens={owners.get(t['key'])for t in g}-{None};available=[v for v in tokens if c in token_owner[v]]
        target=min(available,key=lambda v:min(t['crop_seconds']for t in g if owners.get(t['key'])==v))if available else next_owner
        if not available:next_owner+=1
        for t in g:
            before=updated.get(t['key']);updated[t['key']]=target
            if before!=target:changes.append(dict(key=t['key'],before=before,component=target))
    return updated,dict(changes=changes,edges=accepted)
