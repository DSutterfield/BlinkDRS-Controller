"""Link an unassigned compact body into a later, larger source crop.

The larger crop can include another animal. Follow the compact original body's
pixels and repeated detector locations; never choose its owner by whole-crop
similarity alone. Established paths are outside this repair's scope.
"""

def attach(tracks, owners, routes, data):
    import numpy as np
    from animal_review_routes import cosine
    from animal_vector_links import separated_sources
    from cat_vector_tracker import area, center, coverage
    from route_motion_points import support
    fps=data['fps'];choices=[];updated=dict(owners)
    def free(t):
        component=owners.get(t['key'])
        return component is None or sum(v==component for v in owners.values())==1
    for a in tracks:
        if not free(a) or a['subject_type'] not in ('Cat','Dog'):continue
        seed=round(a['crop_seconds']*fps);box=a['review_crop_box']
        histories=[h for meta,h in routes if meta.get('refinement') and meta['seed']==seed and list(meta['box'])==list(box)]
        for b in tracks:
            if a is b or not free(b) or a['subject_type']!=b['subject_type']:continue
            gap=b['first_seen_seconds']-a['last_seen_seconds']
            end=round(b['crop_seconds']*fps);target=b['review_crop_box']
            if not .1<=gap<=1.25 or not seed<end<=seed+fps*2.25:continue
            if not .25<=area(box)/max(1.,area(target))<=.75:continue
            if a.get('embedding_model')!=b.get('embedding_model') or not str(a.get('embedding_model','')).startswith('dinov2-small-cls-v1:'):continue
            if cosine(a.get('embedding'),b.get('embedding'))<.5 or separated_sources([a,b],fps):continue
            for history in histories:
                if seed not in history or end not in history:continue
                value=history[end];n,fraction=support(history,end,target)
                if n<8 or fraction<.9 or value['count']<.25*history[seed]['count']:continue
                if coverage(target,value['box'])<.85 or np.linalg.norm(center(value['box'])-center(box))<8:continue
                observed=set()
                for p in data['proposals']:
                    at=p['frame']
                    if not seed<=at<=end or p['confidence']<.35 or at not in history:continue
                    predicted=history[at]['box'];ratio=area(p['box'])/max(1.,area(predicted))
                    if .25<=ratio<=1.75 and min(coverage(predicted,p['box']),coverage(p['box'],predicted))>=.35:
                        observed.add(at)
                if len(observed)<3 or max(observed)-min(observed)<fps*.4 or max(observed)<end-fps*.15:continue
                choices.append(dict(left=a['key'],right=b['key'],frames=sorted(observed),points=n,method='contained_body_continuity'))
                break
    # Resolve jointly. A shared large crop or competing handoff stays pending.
    counts={t['key']:sum(t['key']in(c['left'],c['right'])for c in choices)for t in tracks}
    accepted=[];component=max((v for v in owners.values()if v is not None),default=-1)+1
    for c in choices:
        if counts[c['left']]!=1 or counts[c['right']]!=1:continue
        updated[c['left']]=updated[c['right']]=component;component+=1;accepted.append(c)
    return updated,accepted
