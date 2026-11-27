"""Corroborate Type for existing paths; never discover or join an animal."""


def corroborate(candidates, presence, data):
    if not data:
        return None
    from cat_proposals import MODEL_SHA256
    from cat_vector_tracker import coverage
    fps=data['fps']; largest=max(_area(t['review_crop_box']) for t in candidates)
    usable=[]
    for t in candidates:
        box=t['review_crop_box']
        if _area(box)<largest*.25 or min(box[2]-box[0],box[3]-box[1])<48:
            continue
        answer=presence(t['crop_jpeg']); ranks=answer.get('type_ranks', [])
        if len(ranks)!=3 or answer.get('quality_score',0)<.2 or answer.get('person_veto'):
            continue
        at=round(t['crop_seconds']*fps); matched=[]
        for r in data['proposals']:
            if abs(r['frame']-at)>.5 or r['confidence']<.6:
                continue
            if min(coverage(box,r['box']),coverage(r['box'],box))<.5:
                continue
            model=r.get('detector_model','')
            family=('yolo' if model=='yolo11s-cat-onnx-v1:'+MODEL_SHA256 else
                    'ssd' if r.get('proposal_source') in ('native-ssd','native-ssd-context') and
                    (not model or model.startswith('ssdlite-coco:')) else None)
            if family:
                matched.append(dict(frame=at,family=family,kind=r['subject_type'],confidence=r['confidence']))
        usable.append((t,ranks,matched))
    # A strong contradiction in a useful view is not resolved by vote counting.
    kinds={r['kind'] for _,_,rows in usable for r in rows}
    if len(kinds)!=1:
        return None
    kind=next(iter(kinds)); evidence=[r for _,_,rows in usable for r in rows]
    for t,ranks,rows in usable:
        by_type={r['subject_type']:r for r in ranks}; chosen=by_type[kind]
        support=chosen['independent_similarities']
        if (chosen['score']<.3 or chosen['score']-by_type['Person']['score']<.2 or
                len(support)<2 or support[1]<.5):
            continue
        if {r['family'] for r in rows}=={'ssd','yolo'}:
            return kind,dict(source=t['key'],method='independent_detector_type_support',detectors=rows)
        # Two separate frames are independent observations, not duplicate tiles
        # of one frame. This route already has validated animal membership.
        times={r['frame'] for r in evidence if r['family']=='ssd'}
        if (len(times)>=2 and max(times)-min(times)>=fps*.5 and ranks[0]['subject_type']==kind and
                chosen['score']>=.45 and chosen['score']-ranks[1]['score']>=.1):
            return kind,dict(source=t['key'],method='temporal_detector_and_type_support',detectors=evidence)
    return None


def _area(box):
    return (box[2]-box[0])*(box[3]-box[1])
