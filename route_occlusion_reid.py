"""Bounded endpoint re-identification after an observed motion interruption.

No locations are invented inside the gap. Two original endpoint photographs,
measured source motion, Type agreement and all competing paths must agree.
"""
from collections import defaultdict


def reconnect(tracks,owners,fps,presence,velocity_hints):
    from animal_review_routes import cosine
    from animal_vector_links import separated_sources
    from cat_vector_tracker import center,diagonal
    from pc_helper_wire import sha
    from route_species import resolve
    import numpy as np
    groups=defaultdict(list);features=getattr(presence,'evidence',{})
    for t in tracks:
        if owners.get(t['key'])is not None:groups[owners[t['key']]].append(t)
    pictures={}
    for component,members in groups.items():
        photos=[]
        for t in members:
            for v in [dict(seconds=t['crop_seconds'],box=t['review_crop_box'],crop_jpeg=t['crop_jpeg'],embedding=t.get('embedding'),embedding_model=t.get('embedding_model'),quality_score=t.get('quality_score',0))]+t.get('views',[]):
                f=features.get(sha(v['crop_jpeg']),v)
                if f.get('quality_score',0)>=.2 and f.get('embedding')and v.get('box')is not None:photos.append((v,f))
        pictures[component]=photos
    kinds={c:resolve(g,presence)[0]for c,g in groups.items()}
    choices=[]
    for left,first in groups.items():
        photos=pictures[left]
        if len({round(v['seconds']*fps)for v,f in photos})<2 or kinds[left]not in('Cat','Dog'):continue
        anchor=max((t for t in first),key=lambda t:t['crop_seconds']);at=round(anchor['crop_seconds']*fps)
        velocity=velocity_hints.get((at,tuple(anchor['review_crop_box'])))
        if velocity is None:continue
        velocity=np.asarray(velocity);speed=float(np.linalg.norm(velocity));box=anchor['review_crop_box']
        if speed<.15*diagonal(box):continue
        for right,second in groups.items():
            if left==right or kinds[right]!=kinds[left]or separated_sources(first+second,fps):continue
            candidates=pictures[right]
            if len({round(v['seconds']*fps)for v,f in candidates})<2:continue
            gap=min(t['first_seen_seconds']for t in second)-max(t['last_seen_seconds']for t in first)
            if not 3.25<gap<=8:continue
            near=min(second,key=lambda t:t['crop_seconds'])
            if np.linalg.norm(center(near['review_crop_box'])-center(box))>3.25*max(diagonal(box),diagonal(near['review_crop_box'])):continue
            votes=[]
            for view,f in candidates:
                elapsed=view['seconds']-anchor['crop_seconds']
                if not 0<elapsed<=8:continue
                delta=center(view['box'])-center(box);expected=velocity*elapsed;length=float(np.linalg.norm(expected))
                along=float(delta@expected)/max(1.,length)
                perpendicular=float(np.linalg.norm(delta-expected*(along/max(1.,length))))
                scale=max(diagonal(box),diagonal(view['box']))
                if not 0<along<=2*length or perpendicular>.65*scale:continue
                scores=sorted([(cosine(f['embedding'],g['embedding']),v)for v,g in photos if f['embedding_model']==g['embedding_model']],key=lambda p:p[0],reverse=True)
                if not scores:continue
                best,photo=scores[0];secondary=next((s for s,v in scores[1:]if abs(v['seconds']-photo['seconds'])>=.5 and v['crop_jpeg']!=photo['crop_jpeg']),-1.)
                if best<.6 or secondary<.55:continue
                competitors=[]
                for other,values in pictures.items():
                    if other in(left,right)or kinds[other]in('Cat','Dog')and kinds[other]!=kinds[left]:continue
                    competitors.extend(cosine(f['embedding'],g['embedding'])for v,g in values if f['embedding_model']==g['embedding_model'])
                if not competitors or best-max(competitors)<.15:continue
                votes.append(dict(seconds=view['seconds'],similarity=best,secondary=secondary,competitor_margin=best-max(competitors),perpendicular_body_lengths=perpendicular/scale))
            if votes:choices.append(dict(left=left,right=right,gap_seconds=gap,votes=votes,method='motion_bounded_endpoint_reidentification'))
    # Ambiguous many-to-one or one-to-many associations remain separate.
    selected=[p for p in choices if sum(q['left']==p['left']for q in choices)==1 and sum(q['right']==p['right']for q in choices)==1]
    updated=dict(owners);audit=[]
    for p in selected:
        left=updated[groups[p['left']][0]['key']];right=updated[groups[p['right']][0]['key']]
        members=[t for t in tracks if updated.get(t['key'])in(left,right)]
        if separated_sources(members,fps):continue
        for t in members:updated[t['key']]=left
        audit.append(p)
    return updated,audit
