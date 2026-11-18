"""Recheck detector Person proposals against original-pixel animal evidence."""
from subject_type_check import rank_types
from animal_review_routes import overlap


def supported_kind(ranks, quality):
    if quality < .2 or len(ranks) != 3:
        return None
    top = ranks[0]
    support = top['independent_similarities']
    if (top['subject_type'] in ('Cat', 'Dog') and top['score'] >= .65
            and top['score']-ranks[1]['score'] >= .3
            and len(support) >= 2 and support[1] >= .5):
        return top['subject_type']
    return None


def correct(scene, frame, detections):
    """A detected face or independent Person agreement always keeps Person."""
    import os
    if os.environ.get('BLINK_ANIMAL_REVIEW_ROUTES') != '1':
        return detections
    h, w = frame.shape[:2]
    output = []
    for item in detections:
        if item['subject_type'] != 'Person' or item.get('person_model_consensus'):
            output.append(item)
            continue
        a,b,c,d = map(int,item['box'])
        a,b,c,d = max(0,a),max(0,b),min(w,c),min(h,d)
        if min(c-a,d-b) < 48:
            output.append(item)
            continue
        crop = frame[b:d,a:c]
        vector, model, quality = scene.animal_type_embedding(crop)
        kind = supported_kind(rank_types(getattr(scene.models,'type_references',[]),vector,model),quality)
        if kind is None:
            output.append(item)
            continue
        face, _, _ = scene.models.embedding(crop,'Person')
        if face is not None:
            output.append(item)
            continue
        # The second detector must locate this whole animal, rather than a
        # pet next to a person. Its Cat/Dog label is not an identity vote.
        proposals = list(getattr(scene,'scene_proposals',[]))
        def located():
            return any(p['confidence'] >= .6 and overlap(p['box'],[a,b,c,d]) >= .5 for p in proposals)
        for size in (256,512):
            if located():break
            size = min(size,w,h)
            x = max(0,min(w-size,round((a+c-size)/2)))
            y = max(0,min(h-size,round((b+d-size)/2)))
            scene.checkpoint()
            proposals.extend(dict(p,box=[p['box'][0]+x,p['box'][1]+y,p['box'][2]+x,p['box'][3]+y])
                             for p in scene.proposal_detector.detect(frame[y:y+size,x:x+size]))
        if not located():
            output.append(item)
            continue
        output.append(dict(item,subject_type=kind,person_animal_corrected=True))
    return output
