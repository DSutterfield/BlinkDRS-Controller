"""Bound longer searches between two established, nonconcurrent fragments."""
from animal_review_routes import cosine



def observed_guides(native,observations,fps):
    """Schedule searches from real intermediate detections, never photo gaps.

    These boxes do not authorize association, discovery or an identity label.
    Weak, differently typed, off-path or out-of-lifetime detections cannot
    declare a known animal's interval covered.
    """
    from animal_review_routes import overlap
    from cat_vector_tracker import sources
    guides={}
    for p in observations:
        if p.get('proposal_source')!='observed-body'or p['confidence']<.55:continue
        at=p['frame'];seconds=at/fps
        if any(t['subject_type']==p['subject_type']and t['subject_type']in('Cat','Dog')
               and t.get('first_seen_seconds',t['crop_seconds'])<=seconds<=t.get('last_seen_seconds',t['crop_seconds'])
               and any(overlap(p['box'],box)>=.5 for _,box in sources(t,fps))for t in native):
            guides.setdefault(at,[]).append(p['box'])
    return guides


def extended_pair(first,second,completed,by_key):
    left=next((g for g in completed if first['key']in g),None)
    right=next((g for g in completed if second['key']in g),None)
    if not left or not right or left==right or min(len(left),len(right))<2:return False
    a=[by_key[k]for k in left];b=[by_key[k]for k in right]
    if ({t['subject_type']for t in a+b if t['subject_type']in('Cat','Dog')}!={first['subject_type']}
            or first['subject_type']not in ('Cat','Dog')):return False
    if max(t['last_seen_seconds']for t in a)>=min(t['first_seen_seconds']for t in b):return False
    if first['key']!=max(a,key=lambda t:t['last_seen_seconds'])['key']:return False
    if second['key']!=min(b,key=lambda t:t['first_seen_seconds'])['key']:return False
    return any(x.get('embedding_model')==y.get('embedding_model') and
               str(x.get('embedding_model','')).startswith('dinov2-small-cls-v1:') and
               min(x.get('quality_score',0),y.get('quality_score',0))>=.2 and
               cosine(x.get('embedding'),y.get('embedding'))>=.55 for x in a for y in b)
