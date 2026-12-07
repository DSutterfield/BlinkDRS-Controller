"""Reconcile original photographs against conserved, competing animal paths.

No suggested name or identity label enters these comparisons. A correction
moves one source observation; it never inherits siblings of a drifted track.
"""
from collections import defaultdict


def reconcile(tracks, owners, fps, presence, data=None,weak_supported=(),velocity_hints=None):
    from animal_review_routes import cosine,overlap
    from animal_vector_links import separated_sources
    from cat_vector_tracker import center,diagonal,sources
    from pc_helper_wire import sha
    import numpy as np
    updated=dict(owners);audit=[];features=getattr(presence,'evidence',{})
    if data:
        from route_source_graph import repair
        updated,graph=repair(tracks,updated,data,presence,weak_supported,velocity_hints)
        if graph['changes']:audit.append(dict(method='observed_source_graph',**graph))
    def photos(t):
        result=[]
        for v in [dict(crop_jpeg=t['crop_jpeg'],seconds=t['crop_seconds'],box=t['review_crop_box'],
                       embedding=t.get('embedding'),embedding_model=t.get('embedding_model'),quality_score=t.get('quality_score',0))]+t.get('views',[]):
            f=features.get(sha(v['crop_jpeg']),{})
            if not f.get('embedding'):
                f=dict(embedding=v.get('embedding'),embedding_model=v.get('embedding_model'),quality_score=v.get('quality_score',0))
            if f.get('quality_score',0)<.2 or not f.get('embedding'):continue
            result.append((v,f))
        return result
    pictures={t['key']:photos(t)for t in tracks}
    def score(a,b):
        return max((cosine(x['embedding'],y['embedding'])for _,x in pictures[a['key']]for _,y in pictures[b['key']]
                    if x['embedding_model']==y['embedding_model']),default=-1.)
    def groups():
        result=defaultdict(list)
        for t in tracks:
            if updated.get(t['key'])is not None:result[updated[t['key']]].append(t)
        return result
    # A later detector can occupy a departed animal's old pixel route. Only
    # two distinct photographs of a competing path can correct that source.
    initial=groups()
    for target in tracks:
        own=updated.get(target['key']);current=[t for t in initial.get(own,[])if t is not target]
        if len(current)<2:continue
        own_score=max((score(target,t)for t in current),default=-1.)
        candidates=[]
        for component,members in initial.items():
            if component==own or len(members)<2 or separated_sources(members+[target],fps):continue
            near=min(members,key=lambda t:abs(t['crop_seconds']-target['crop_seconds']))
            gap=abs(near['crop_seconds']-target['crop_seconds'])
            reach=float(np.linalg.norm(center(near['review_crop_box'])-center(target['review_crop_box'])))/max(1.,diagonal(near['review_crop_box']),diagonal(target['review_crop_box']))
            if gap>2.25 or reach>2.5:continue
            ranked=sorted(((score(target,t),t)for t in members),key=lambda v:v[0],reverse=True)
            if ranked[0][0]<.65:continue
            second=next((s for s,t in ranked[1:]if abs(t['crop_seconds']-ranked[0][1]['crop_seconds'])>=.5),-1.)
            if second<.55:continue
            candidates.append((ranked[0][0],component,second))
        candidates.sort(reverse=True)
        if not candidates:continue
        best,component,second=candidates[0]
        other=max([own_score,*[v[0]for v in candidates[1:]]])
        if best-other<.15:continue
        updated[target['key']]=component;audit.append(dict(key=target['key'],before=own,component=component,similarity=best,secondary=second,competitor_margin=best-other,method='competing_source_photographs'))
    # A long stationary native observation and a later duplicate photograph
    # may straddle a reservation. Original endpoint geometry and a clear
    # appearance match identify the duplicate without releasing the crossing.
    next_owner=max((v for v in updated.values()if v is not None),default=-1)+1
    for i,a in enumerate(tracks):
        for b in tracks[:i]:
            if updated.get(a['key'])is not None and updated.get(a['key'])==updated.get(b['key']):continue
            early,late=sorted((a,b),key=lambda t:t['crop_seconds'])
            if not early['first_seen_seconds']<=late['crop_seconds']<=early['last_seen_seconds']:continue
            first,last=early.get('first_box'),early.get('box')
            if first is None or last is None or overlap(first,last)<.7 or overlap(first,late['review_crop_box'])<.7:continue
            similarity=score(a,b)
            if similarity<.75:continue
            ga,gb=updated.get(a['key']),updated.get(b['key']);current=groups()
            members=[t for t in tracks if t in(a,b)or updated.get(t['key'])in{v for v in(ga,gb)if v is not None}]
            if separated_sources(members,fps):continue
            competitors=[score(a,t)for t in tracks if t not in members]
            if competitors and similarity-max(competitors)<.15:continue
            component=ga if ga is not None else gb
            if component is None:component=next_owner;next_owner+=1
            for t in members:updated[t['key']]=component
            audit.append(dict(keys=[a['key'],b['key']],component=component,similarity=similarity,method='stationary_source_alias'))
    # A native track can contain several clear saved photographs. Those
    # independent times establish an endpoint even with only one card source.
    for target in sorted(tracks,key=lambda t:(t['crop_seconds'],t['key'])):
        current=groups();own=updated.get(target['key'])
        fragment=current.get(own,[target])if own is not None else [target]
        if len(fragment)>2:continue
        choices=[]
        for component,members in current.items():
            if component==own or separated_sources(members+fragment,fps):continue
            pairs=[(v,f,t)for t in members for v,f in pictures[t['key']]]
            if len({round(v['seconds']*fps)for v,f,t in pairs})<2:continue
            nearby=sorted(pairs,key=lambda p:abs(p[0]['seconds']-target['crop_seconds']))
            view,_,source=nearby[0];gap=abs(view['seconds']-target['crop_seconds'])
            reach=float(np.linalg.norm(center(view['box'])-center(target['review_crop_box'])))/max(1.,diagonal(view['box']),diagonal(target['review_crop_box']))
            if gap>3.25 or reach>1.25:continue
            scores=[]
            for v,fv,t in pairs:
                best=max((cosine(f['embedding'],fv['embedding'])for _,f in pictures[target['key']]if f['embedding_model']==fv['embedding_model']),default=-1.)
                scores.append((best,v))
            scores.sort(key=lambda v:v[0],reverse=True)
            if not scores:continue
            best,photo=scores[0];second=next((s for s,v in scores[1:]if abs(v['seconds']-photo['seconds'])>=.5),-1.)
            stationary=overlap(view['box'],target['review_crop_box'])>=.6
            scale=max(diagonal(v['box'])for v,f,t in pairs)
            stable=(stationary and reach<=.15 and all(np.linalg.norm(center(v['box'])-center(pairs[0][0]['box']))<=.2*scale for v,f,t in pairs))
            if gap>2.25 and not stable:continue
            # A small stationary fragment may contain a head view followed by
            # a body view. Move the whole fragment only when every source
            # remains in the same established footprint, never its siblings
            # from a moving or drifted component.
            if len(fragment)>1 and(not stable or any(np.linalg.norm(center(t['review_crop_box'])-center(target['review_crop_box']))>.5*scale for t in fragment)):continue
            if best<(.5 if stable else .55 if stationary else .65)or second<.5:continue
            from route_species import resolve
            kind=resolve(members,presence,data)[0]
            competitors=[]
            for other,others in current.items():
                if other in(own,component):continue
                times=[v['seconds']for t in others for v,f in pictures[t['key']]]
                established=times and max(times)-min(times)>=.5
                if not established and not separated_sources(members+others,fps):continue
                alternative=resolve(others,presence,data)[0]
                if kind in('Cat','Dog')and alternative in('Cat','Dog')and kind!=alternative:continue
                competitors.extend(score(target,t)for t in others)
            margin=best-max(competitors)if competitors else None
            if margin is None and not stationary:continue
            if margin is not None and margin<.15:continue
            choices.append((best,component,second,margin))
        choices.sort(reverse=True)
        if not choices or len(choices)>1 and choices[0][0]-choices[1][0]<.15:continue
        best,component,second,margin=choices[0]
        for t in fragment:updated[t['key']]=component
        audit.append(dict(key=target['key'],before=own,component=component,similarity=best,secondary=second,competitor_margin=margin,method='saved_photograph_endpoint'))
    if data:
        from route_observed_bridge import bridges
        for link in bridges(tracks,updated,data,weak_supported):
            left,right=updated[link['left_key']],updated[link['right_key']]
            if left==right:continue
            members=[t for t in tracks if updated.get(t['key'])in(left,right)]
            if separated_sources(members,fps):continue
            for key,component in list(updated.items()):
                if component==right:updated[key]=left
            audit.append(dict(link,component=left))
    if velocity_hints:
        from route_occlusion_reid import reconnect
        updated,occlusion=reconnect(tracks,updated,fps,presence,velocity_hints)
        audit.extend(occlusion)
    return updated,audit
