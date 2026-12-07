"""Independent whole-object detector agreement, separate from identity ranks."""
from animal_review_routes import overlap


def agreement(box, proposals, minimum=.75):
    scores={kind:{} for kind in ('Cat','Dog')}
    for p in proposals:
        kind=p.get('source_subject_type',p['subject_type'])
        if kind not in scores or p['confidence']<.4 or overlap(box,p['box'])<.5:continue
        model=p.get('source_detector_model',p.get('detector_model',''))
        engine=model.split(':')[0]
        if engine not in ('ssdlite-coco','fasterrcnn-mobilenet-v3-large-fpn','yolo11s-cat-onnx-v1'):continue
        scores[kind][engine]=max(scores[kind].get(engine,0),p['confidence'])
    answers=[]
    for kind,models in scores.items():
        values=sorted(models.values(),reverse=True)
        if len(values)>=2 and values[0]>=minimum:answers.append(kind)
    return answers[0] if len(answers)==1 else None



def reference_conflict(kind, ranks, quality):
    """Detector votes cannot erase an existing strong contrary Type check."""
    if kind not in ('Cat','Dog') or quality<.2 or len(ranks)!=3:return False
    top=ranks[0];support=top.get('independent_similarities',[])
    original=next((r for r in ranks if r['subject_type']==kind),{})
    alternatives=original.get('independent_similarities',[])
    return (top['subject_type']!=kind and top['subject_type'] in ('Cat','Dog','Person')
            and top['score']>=.75 and top['score']-ranks[1]['score']>=.3
            and len(support)>=2 and support[1]>=.5 and bool(alternatives)
            and support[1]-alternatives[0]>=.05)


def track_reference_conflict(kind, track, references):
    from subject_type_check import rank_types
    model=track.get('type_embedding_model',track.get('embedding_model'))
    views=[dict(embedding=track.get('type_embedding',track.get('embedding')),embedding_model=model,
                quality_score=track.get('type_quality_score',track.get('quality_score',0)))]+track.get('type_views',track.get('views',[]))
    return any(v.get('embedding_model')==model and reference_conflict(kind,
        rank_types(references,v.get('embedding'),model),v.get('quality_score',0)) for v in views)


def annotate(scene,frame,rows):
    import os
    if os.environ.get('BLINK_ANIMAL_REVIEW_ROUTES')!='1':return rows
    from subject_type_check import in_person_region,rank_types
    proposals=list(rows)+list(getattr(scene,'scene_proposals',[]))
    for values in getattr(scene,'raw_cache',{}).values():proposals.extend(values)
    result=[];h,w=frame.shape[:2]
    for row in rows:
        if row['subject_type']not in ('Cat','Dog') or in_person_region(row,rows):
            result.append(row);continue
        kind=agreement(row['box'],proposals)
        if kind is None:result.append(row);continue
        a,b,c,d=map(int,row['box']);a,b,c,d=max(0,a),max(0,b),min(w,c),min(h,d)
        vector,model,quality=scene.animal_type_embedding(frame[b:d,a:c])
        ranks=rank_types(getattr(scene.models,'type_references',[]),vector,model)
        if quality<.2 or len(ranks)!=3 or ranks[0]['subject_type']=='Person' or reference_conflict(kind,ranks,quality):
            result.append(row);continue
        result.append(dict(row,subject_type=kind,species_consensus=kind))
    return context_corrections(scene,frame,result)


def context_supported(kind,ranks,quality):
    if quality<.2 or len(ranks)!=3:return False
    top=ranks[0];support=top['independent_similarities']
    return (top['subject_type']==kind and top['score']>=.55 and top['score']-ranks[1]['score']>=.2
            and len(support)>=2 and support[1]>=.5)


def context_corrections(scene,frame,rows):
    """Correct a misleading tight box only with an independent scene label.

    The one fixed body-context view is Type evidence, not ID zoom, and cannot
    replace a strong contrary reference result or include another animal.
    """
    from subject_type_check import rank_types,in_person_region
    h,w=frame.shape[:2];result=[];candidates=list(rows)
    # A location can be reliable even when the detectors disagree on Type.
    # Reconsider that blocked location only if the fixed context check below
    # resolves the disagreement; never publish an unsupported new proposal.
    proposal_sets=[getattr(scene,'raw_animal_locations',[])]+list(getattr(scene,'raw_cache',{}).values())
    for proposals in proposal_sets:
        for row in proposals:
            if row['subject_type']not in ('Cat','Dog') or row['confidence']<.3:continue
            if any(overlap(row['box'],p['box'])>=.35 for p in candidates):continue
            supported=any(p['subject_type']in('Cat','Dog') and p['subject_type']!=row['subject_type']
                          and p['confidence']>=.6 and overlap(row['box'],p['box'])>=.5
                          for p in getattr(scene,'scene_proposals',[]))
            if supported:candidates.append(dict(row,_context_location_only=True))
    rows=candidates
    for row in rows:
        original=row.get('source_subject_type',row['subject_type'])
        if (original not in ('Cat','Dog') or row.get('species_consensus') or
                row['subject_type']not in ('Cat','Dog') or in_person_region(row,rows)):
            result.append(row);continue
        matches=[p for p in getattr(scene,'scene_proposals',[])if overlap(row['box'],p['box'])>=.5]
        scores={k:max((p['confidence']for p in matches if p['subject_type']==k),default=0)for k in ('Cat','Dog')}
        kind=max(scores,key=scores.get);other='Dog'if kind=='Cat'else'Cat'
        if kind==original or scores[kind]<.6 or scores[kind]-scores[other]<.2:
            result.append(row);continue
        a,b,c,d=map(int,row['box']);a,b,c,d=max(0,a),max(0,b),min(w,c),min(h,d)
        vector,model,quality=scene.animal_type_embedding(frame[b:d,a:c])
        ranks=rank_types(getattr(scene.models,'type_references',[]),vector,model)
        if quality<.2 or len(ranks)!=3 or ranks[0]['subject_type']=='Person':
            result.append(row);continue
        top=ranks[0];support=top['independent_similarities']
        if (top['subject_type']!=kind and top['score']>=.75 and top['score']-ranks[1]['score']>=.3
                and len(support)>=2 and support[1]>=.5):
            result.append(row);continue
        dx=(c-a)*.5;dy=(d-b)*.5
        box=[max(0,round(a-dx)),max(0,round(b-dy)),min(w,round(c+dx)),min(h,round(d+dy))]
        if any(p is not row and p['subject_type']in('Cat','Dog','Person') and overlap(p['box'],row['box'])<.3
               and box[0]<(p['box'][0]+p['box'][2])/2<box[2]
               and box[1]<(p['box'][1]+p['box'][3])/2<box[3] for p in rows):
            result.append(row);continue
        x,y,z,v=box
        vector,model,quality=scene.animal_type_embedding(frame[y:v,x:z])
        ranks=rank_types(getattr(scene.models,'type_references',[]),vector,model)
        result.append(dict(row,subject_type=kind,species_consensus=kind)
                      if context_supported(kind,ranks,quality)else row)
    return [r for r in result if not r.get('_context_location_only') or r.get('species_consensus')]
