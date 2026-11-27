"""Re-identify a loose original crop against reachable, established paths."""
from collections import defaultdict

def attach(tracks,owners,fps,presence):
    from pc_helper_wire import sha
    from animal_review_routes import cosine
    from animal_vector_links import separated_sources
    from cat_vector_tracker import center,diagonal
    import numpy as np
    features=getattr(presence,'evidence',{})
    def descriptor(t):
        item=features.get(sha(t['crop_jpeg']),{})
        return item.get('embedding'),item.get('embedding_model'),item.get('quality_score',0)
    updated=dict(owners);audit=[];groups=defaultdict(list)
    for t in tracks:
        if updated.get(t['key'])is not None:groups[updated[t['key']]].append(t)
    for target in tracks:
        current=updated.get(target['key'])
        if current is not None and len(groups[current])>1:continue
        if not target['key'].startswith('motion-animal:'):continue
        vector,model,quality=descriptor(target)
        if vector is None or quality<.2:continue
        candidates=[]
        for component,members in groups.items():
            if component==current:continue
            # At least two distinct native times establish the candidate path.
            prototypes=[t for t in members if not t['key'].startswith('motion-animal:')]
            if len({t['crop_seconds']for t in prototypes})<2:continue
            nearest=min(members,key=lambda t:abs(t['crop_seconds']-target['crop_seconds']))
            gap=abs(nearest['crop_seconds']-target['crop_seconds'])
            reach=float(np.linalg.norm(center(nearest['review_crop_box'])-center(target['review_crop_box'])))/max(1,diagonal(nearest['review_crop_box']),diagonal(target['review_crop_box']))
            if gap>2.25 or reach>1.25 or separated_sources(members+[target],fps):continue
            scores=[cosine(descriptor(t)[0],vector)for t in prototypes if descriptor(t)[1]==model and abs(t['crop_seconds']-target['crop_seconds'])<=2.25]
            if not scores:continue
            candidates.append((max(scores),component,sorted(scores,reverse=True)))
        candidates.sort(reverse=True)
        if not candidates:continue
        score,component,scores=candidates[0]
        # Reachable singleton/partial paths still count as competitors.
        competitors=[]
        for other,members in groups.items():
            if other in (current,component):continue
            # A nearby conserved animal remains a competitor even when its
            # last clear photograph is older than the candidate's endpoints.
            # This adds comparison evidence; it never permits a wider join.
            near=[t for t in members if abs(t['crop_seconds']-target['crop_seconds'])<=3.25 and float(np.linalg.norm(center(t['review_crop_box'])-center(target['review_crop_box'])))<=1.25*max(diagonal(t['review_crop_box']),diagonal(target['review_crop_box']))]
            competitors.extend(cosine(descriptor(t)[0],vector)for t in near if descriptor(t)[1]==model)
        margin=score-max(competitors)if competitors else None
        if len(scores)<2 or scores[0]<.55 or scores[1]<.45 or margin is None or margin<.15:continue
        updated[target['key']]=component
        audit.append(dict(key=target['key'],component=component,scores=scores[:2],competitor_margin=margin,method='reachable_path_endpoint_reidentification'))
    return updated,audit
