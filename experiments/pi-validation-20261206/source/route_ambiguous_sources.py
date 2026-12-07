"""Quarantine redundant crossing pictures whose individual is unresolved.

The original native picture stays in source proof. Both distinct animals
must retain clear, independently timed review pictures; none disappears.
"""
def quarantine(tracks,owners,association,fps,presence):
    from collections import defaultdict
    from animal_review_routes import cosine
    from animal_vector_links import separated_sources
    from cat_vector_tracker import center,diagonal
    from pc_helper_wire import sha
    import numpy as np
    audit=association[1]if association else {};events=audit.get('reservations',[])
    if not events and not audit.get('source_crossings'):return []
    groups=defaultdict(list);features=getattr(presence,'evidence',{})
    for t in tracks:
        if owners.get(t['key'])is not None:groups[owners[t['key']]].append(t)
    def useful(members):
        result=[]
        for t in members:
            f=features.get(sha(t['crop_jpeg']),{})
            if f.get('quality_score',0)>=.2 and f.get('embedding'):result.append(t)
        return result
    def established(members):
        return any(abs(a['crop_seconds']-b['crop_seconds'])>=.5 and sha(a['crop_jpeg'])!=sha(b['crop_jpeg'])for i,a in enumerate(members)for b in members[:i])
    def similarity(a,b):
        x=features.get(sha(a['crop_jpeg']),{});y=features.get(sha(b['crop_jpeg']),{})
        return cosine(x.get('embedding'),y.get('embedding'))if x.get('embedding_model')==y.get('embedding_model')else -1.
    result=[]
    for target in tracks:
        if target.get('confirmed')or target.get('analysis_excluded'):continue
        component=owners.get(target['key']);members=[t for t in groups.get(component,[])if t is not target]
        clear=useful(members)
        if not established(clear):continue
        at=round(target['crop_seconds']*fps);paths=audit.get('source_paths',{}).get(target['key'],[])
        reserved=audit.get('source_crossings',{}).get(target['key'],[])
        if not reserved:reserved=[e for e in events if abs(e['frame']-at)<=max(1,round(fps*.1))and set(paths).intersection(e['reserved'])]
        if not reserved:continue
        own=max((similarity(target,t)for t in clear),default=-1.)
        if own<.45:continue
        alternatives=[]
        for other,others in groups.items():
            if other==component or not separated_sources(members+others,fps):continue
            photos=useful(others)
            if not established(photos):continue
            nearby=[t for t in photos if abs(t['crop_seconds']-target['crop_seconds'])<=2.25 and
                    np.linalg.norm(center(t['review_crop_box'])-center(target['review_crop_box']))<=1.25*max(diagonal(t['review_crop_box']),diagonal(target['review_crop_box']))]
            score=max((similarity(target,t)for t in nearby),default=-1.)
            if score>=.45 and abs(own-score)<.15:alternatives.append(dict(component=other,similarity=score,clear_sources=sorted(t['key']for t in photos)))
        if alternatives:result.append(dict(key=target['key'],component=component,similarity=own,alternatives=alternatives,
                                           clear_sources=sorted(t['key']for t in clear),method='ambiguous_conserved_crossing_source'))
    # Decisions are simultaneous: every path must still have two useful
    # source times after all proposed quarantines, not just after each one.
    proposed={r['key']for r in result}
    preserved={component for component,members in groups.items()if established(useful([t for t in members if t['key']not in proposed]))}
    return [r for r in result if r['component']in preserved and all(a['component']in preserved for a in r['alternatives'])]
