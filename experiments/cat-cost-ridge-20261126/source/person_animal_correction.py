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
        ranks = rank_types(getattr(scene.models,'type_references',[]),vector,model)
        kind = supported_kind(ranks,quality)
        if kind is None:
            output.append(item)
            continue
        face, _, _ = scene.models.embedding(crop,'Person')
        if face is not None:
            output.append(item)
            continue
        # The second detector must locate this whole animal, rather than a
        # pet next to a person. Its Cat/Dog label is not an identity vote.
        proposals = list(getattr(scene,'scene_proposals',[]))+cached_whole_animals(scene,item,[a,b,c,d])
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
        if not located() and distributed_animal(scene, crop, kind, ranks):
            # A bent or rear-facing animal may only be localized in part.
            # Require semantic evidence across disjoint halves, plus a
            # substantial independently located animal inside this box.
            def partial():
                area = (c-a)*(d-b)
                for p in proposals:
                    x,y,z,t = p['box']
                    pa = max(0,z-x)*max(0,t-y)
                    inside = max(0,min(c,z)-max(a,x))*max(0,min(d,t)-max(b,y))
                    if p['confidence'] >= .6 and pa and inside/pa >= .8 and inside/area >= .2:
                        return True
                return False
            for size in (768,1024):
                if partial():break
                size = min(size,w,h)
                x = max(0,min(w-size,round((a+c-size)/2)))
                y = max(0,min(h-size,round((b+d-size)/2)))
                scene.checkpoint()
                proposals.extend(dict(p,box=[p['box'][0]+x,p['box'][1]+y,p['box'][2]+x,p['box'][3]+y])
                                 for p in scene.proposal_detector.detect(frame[y:y+size,x:x+size]))
            if partial():
                output.append(dict(item,subject_type=kind,person_animal_corrected=True))
                continue
        if (not located() and corroborated_parts(proposals+list(detections),[a,b,c,d])
                and distributed_animal(scene,crop,kind,ranks,animal_presence=True)):
            output.append(dict(item,subject_type=kind,person_animal_corrected=True))
            continue
        if not located():
            output.append(item)
            continue
        output.append(dict(item,subject_type=kind,person_animal_corrected=True))
    return output


def cached_whole_animals(scene, item, box):
    """Reuse whole-object evidence independently of local crop acceptance."""
    original=item.get('source_detector_model',item.get('detector_model',
        getattr(scene.models,'detector_version',''))).split(':')[0]
    if original not in ('ssdlite-coco','yolo11s-cat-onnx-v1'):return []
    found=[]
    for values in getattr(scene,'raw_cache',{}).values():
        for p in values:
            engine=p.get('source_detector_model',p.get('detector_model','')).split(':')[0]
            if (engine=='fasterrcnn-mobilenet-v3-large-fpn'
                    and p.get('source_subject_type',p['subject_type'])in('Cat','Dog')
                    and not p.get('body_location_only') and p['confidence']>=.6
                    and overlap(p['box'],box)>=.5):
                found.append(p)
    return found


def corroborated_parts(proposals, box):
    """Two independent engines must locate the same substantial animal part."""
    a,b,c,d=box;area=(c-a)*(d-b);found=[]
    for p in proposals:
        if (p.get('source_subject_type',p['subject_type']) not in ('Cat','Dog')
                or p.get('body_location_only') or p['confidence']<.4):continue
        engine=p.get('source_detector_model',p.get('detector_model','')).split(':')[0]
        if engine not in ('ssdlite-coco','fasterrcnn-mobilenet-v3-large-fpn','yolo11s-cat-onnx-v1'):continue
        x,y,z,t=p['box'];pa=max(0,z-x)*max(0,t-y)
        inside=max(0,min(c,z)-max(a,x))*max(0,min(d,t)-max(b,y))
        if not pa or inside/pa<.8 or inside/area<.2:continue
        if any(engine!=other and overlap(p['box'],previous)>=.5 for other,previous in found):return True
        found.append((engine,p['box']))
    return False


def distributed_animal(scene, crop, kind, ranks, *, animal_presence=False):
    """Reject a nearby pet deciding the type of an otherwise human crop."""
    by_type = {r['subject_type']:r for r in ranks}
    animal = by_type[kind]['independent_similarities']
    person = by_type['Person'].get('independent_similarities',[])
    if len(animal) < 2 or not person or animal[1]-person[0] < .12:
        return False
    middle = crop.shape[0]//2
    for part in (crop[:middle],crop[middle:]):
        if min(part.shape[:2]) < 24:return False
        scene.checkpoint()
        vector, model, quality = scene.animal_type_embedding(part)
        part_ranks = rank_types(getattr(scene.models,'type_references',[]),vector,model)
        if quality < .2 or len(part_ranks) != 3:return False
        evidence = {r['subject_type']:r for r in part_ranks}
        part_kind=part_ranks[0]['subject_type'] if animal_presence else kind
        if part_kind not in ('Cat','Dog'):return False
        support = evidence[part_kind]['independent_similarities']
        if (part_ranks[0]['subject_type'] != part_kind or evidence[part_kind]['score'] < .4
                or evidence[part_kind]['score']-evidence['Person']['score'] < .15
                or len(support) < 2 or support[1] < .4):
            return False
    return True


def route_reference_kind(ranks, quality):
    """One useful view must independently favor an animal beyond both rivals."""
    if quality<.2 or len(ranks)!=3:return None
    top=ranks[0];kind=top['subject_type'];support=top['independent_similarities']
    if kind not in('Cat','Dog'):return None
    by_type={r['subject_type']:r for r in ranks};people=by_type['Person']['independent_similarities']
    other=by_type['Dog'if kind=='Cat'else'Cat']['independent_similarities']
    strong=supported_kind(ranks,quality)
    if strong is not None and support and people and other and support[0]>max(people[0],other[0]):return strong
    if (len(support)<2 or not people or not other
            or not((support[0]>=.7 and support[1]>=.65)or(support[0]>=.8 and support[1]>=.55)
                   or(top['score']>=.6 and top['score']-ranks[1]['score']>=.3 and support[0]>=.65 and support[1]>=.6))
            or support[1]-people[0]<.12 or support[1]-other[0]<.05):return None
    return kind


def route_person_eligible(t):
    """The native aggregate vetoes any face, consensus, confirmation or ID."""
    veto=t.get('person_type_veto')
    if (t.get('subject_type')!='Person' or veto is True
            or(veto is not False and t.get('detail_person_only')is not True)
            or t.get('embedding')is not None or t.get('views') or t.get('confirmed')
            or t.get('analysis_excluded') or t.get('identity_id')is not None
            or t.get('quality_score',0)<.2):return False
    first,last=t.get('first_box',[]),t.get('box',[])
    return len(first)==len(last)==4 and overlap(first,last)>=.75


def route_parent(t, tracks, output, presence, fingerprint):
    """Require a unique existing animal path and two distinct accepted views."""
    import hashlib,re
    from animal_review_routes import group_for,bound,valid
    native={r['key']:r for r in tracks};by_key={r['key']:r for r in output};seen=set();parents=[]
    for row in output:
        group=group_for(row,output)
        if not group:continue
        keys=tuple(sorted(group))
        if keys in seen:continue
        seen.add(keys);members=[by_key[k]for k in keys];kind=members[0]['subject_type']
        if kind not in('Cat','Dog')or len(keys)>=16 or not valid(members)or not all(bound(r,fingerprint)for r in members):continue
        anchors=[];clear=False;located=False
        for key in keys:
            a=native.get(key)
            if not a or a['subject_type']not in(kind,'Unknown')or not re.match(r'^\d+:'+kind+':',key):continue
            info=presence(a['crop_jpeg']);ranks=info.get('type_ranks',[])
            if info.get('quality_score',0)<.2 or info.get('person_veto')or len(ranks)!=3:continue
            from detector_species import reference_conflict
            if reference_conflict(kind,ranks,info['quality_score']):continue
            if overlap(a['review_crop_box'],t['review_crop_box'])>=.25:located=True
            top=ranks[0];support=top['independent_similarities']
            if (top['subject_type']==kind and top['score']>=.65 and top['score']-ranks[1]['score']>=.2
                    and len(support)>=2 and support[1]>=.5):clear=True
            anchors.append(a)
        near=(anchors and max(min(a['crop_seconds']for a in anchors)-t['crop_seconds'],
                              t['crop_seconds']-max(a['crop_seconds']for a in anchors),0)<=3.25)
        if clear and near and located and any(abs(a['crop_seconds']-b['crop_seconds'])>=.5
                and hashlib.sha256(a['crop_jpeg']).digest()!=hashlib.sha256(b['crop_jpeg']).digest()
                for i,a in enumerate(anchors)for b in anchors[i+1:]):
            parents.append(dict(keys=keys,kind=kind))
    # Nearby paths can overlap spatially without sharing an individual. A
    # bracketed source may choose between them only through two independent,
    # strongly matching original views and a clear margin over every rival.
    from animal_review_routes import cosine
    features=getattr(presence,'evidence',{})
    if parents and features:
        presence(t['crop_jpeg'])
        target=features.get(hashlib.sha256(t['crop_jpeg']).hexdigest(),{})
        ranked=[]
        for parent in parents:
            anchors=[native[k]for k in parent['keys']if k in native]
            matching=[]
            for a in anchors:
                feature=features.get(hashlib.sha256(a['crop_jpeg']).hexdigest(),{})
                if target.get('embedding_model') and feature.get('embedding_model')==target['embedding_model']:
                    matching.append((cosine(target.get('embedding'),feature.get('embedding')),a))
            scores=sorted((score for score,a in matching),reverse=True)
            close=[a for score,a in matching if score>=.75 and overlap(a['review_crop_box'],t['review_crop_box'])>=.6]
            bracketed=(close and min(a['crop_seconds']for a in close)<t['crop_seconds']<max(a['crop_seconds']for a in close))
            strong=len(scores)>=2 and scores[0]>=.8 and scores[1]>=.75 and bracketed
            ranked.append((scores[0]if scores else -1.,strong,parent))
        strong=[r for r in ranked if r[1]]
        if len(strong)==1:
            best=strong[0];rivals=[r[0]for r in ranked if r is not best]
            if not rivals or best[0]-max(rivals)>=.2:
                return dict(best[2],appearance_supported=True)
    return parents[0]if len(parents)==1 else None


def route_context_animal(scene, frame, box, kind, checkpoint, *, strong_reference=False, reference_score=0.):
    """Query fresh original-pixel context; never reuse another frame's cache."""
    detail=getattr(scene,'raw_detail_detections',None)
    if not callable(detail):return None
    original=getattr(scene,'raw_cache',{});scene.raw_cache={};a,b,c,d=box;h,w=frame.shape[:2];seen=set();observed=[]
    try:
        for requested in(256,512,768):
            size=min(requested,w,h);x=max(0,min(w-size,round((a+c-size)/2)));y=max(0,min(h-size,round((b+d-size)/2)));region=(x,y,x+size,y+size)
            if region in seen:continue
            seen.add(region);checkpoint()
            for p in detail(frame,list(region)):
                engine=p.get('source_detector_model',p.get('detector_model','')).split(':')[0]
                if (engine=='fasterrcnn-mobilenet-v3-large-fpn'and p.get('source_subject_type',p['subject_type'])==kind
                        and not p.get('body_location_only')and p['confidence']>=.7 and overlap(p['box'],box)>=.75):return dict(p)
                if engine=='fasterrcnn-mobilenet-v3-large-fpn'and not p.get('body_location_only')and overlap(p['box'],box)>=.6:observed.append(p)
        if strong_reference and observed:
            best=max(observed,key=lambda p:p['confidence'])
            floor=.25 if reference_score>=.8 else .35
            if best.get('source_subject_type',best['subject_type'])==kind and best['confidence']>=floor:return dict(best)
    finally:scene.raw_cache=original
    return None


def route_source_candidate(video, t, kind, data, models, checkpoint, *, anchor_supported=False):
    """Check every sampled source view; preserve all identification features."""
    from identity_video_decode import ExactFrameReader
    from identity_worker import sampled_frame_indices
    from identity_motion_zones import permits
    from detector_species import reference_conflict
    fps=data['fps'];first=round(t['first_seen_seconds']*fps);last=round(t['last_seen_seconds']*fps);at=round(t['crop_seconds']*fps)
    indices,_=sampled_frame_indices(data['count']);indices=sorted({i for i in indices if first<=i<=last}|{first,last,at})
    if not first<=at<=last or len(indices)>24:return None
    reader=ExactFrameReader(video,models.cv2,checkpoint);proposal=None;refs=getattr(getattr(models,'models',models),'type_references',[])
    try:
        for index in indices:
            checkpoint();frame=reader.read(index);fraction=(index-first)/max(1,last-first)
            box=t['review_crop_box']if index==at else[round((1-fraction)*a+fraction*b)for a,b in zip(t['first_box'],t['box'])]
            a,b,c,d=map(int,box);h,w=frame.shape[:2]
            if not(0<=a<c<=w and 0<=b<d<=h)or min(c-a,d-b)<48 or not permits(models,box,frame.shape):return None
            crop=frame[b:d,a:c];face,_,_=getattr(models,'models',models).embedding(crop,'Person')
            if face is not None:return None
            vector,model,quality=models.animal_type_embedding(crop);ranks=rank_types(refs,vector,model)
            if quality<.2 or len(ranks)!=3 or reference_conflict(kind,ranks,quality):return None
            by_type={r['subject_type']:r['independent_similarities']for r in ranks};matches=by_type[kind]
            rivals=by_type['Person']+by_type['Dog'if kind=='Cat'else'Cat']
            if not matches or not rivals or matches[0]<=max(rivals):return None
            if index==at:
                anchored=False
                if anchor_supported:
                    support=by_type[kind]
                    anchored=(ranks[0]['subject_type']==kind and ranks[0]['score']>=.55
                              and ranks[0]['score']-next(r['score']for r in ranks if r['subject_type']=='Person')>=.3
                              and len(support)>=2 and support[1]>=.5 and support[1]-max(rivals)>=.15)
                if route_reference_kind(ranks,quality)!=kind and not anchored:return None
                top=ranks[0];support=top['independent_similarities']
                strong=(anchored or supported_kind(ranks,quality)==kind or(top['subject_type']==kind and top['score']>=.6
                        and top['score']-ranks[1]['score']>=.3 and len(support)>=2 and support[0]>=.8 and support[1]>=.55))
                proposal=route_context_animal(models,frame,box,kind,checkpoint,strong_reference=strong,reference_score=top['score'])
                if proposal is None:return None
                proposal.update(frame=index,proposal_source='person-animal-context',
                                _allow_unlinked_type=supported_kind(ranks,quality)==kind)
    finally:reader.close()
    return proposal


def route_trial_valid(original, recovered, selected, fingerprint):
    from animal_review_routes import group_for,bound
    from pc_helper_wire import encode_rows,canonical
    before={t['key']:t for t in original};after={t['key']:t for t in recovered}
    if set(before)!=set(after):return False
    def protected(t):
        row=encode_rows([t],True)[0];row.pop('subject_type',None);row.pop('_review_link_keys',None);return canonical(row)
    assigned={key:parent for key,parent in selected.items()}
    allowed={}
    for parent in assigned.values():
        keys=set(parent['keys'])|{k for k,p in assigned.items()if p['keys']==parent['keys']}
        for key in keys:allowed[key]=keys
    def units(rows):
        groups={tuple(sorted(group_for(t,rows)))for t in rows if group_for(t,rows)}
        return len(rows)-sum(len(g)-1 for g in groups)
    if units(recovered)>units(original):return False
    for key,t in before.items():
        other=after[key]
        if protected(t)!=protected(other):return False
        if key in assigned:
            parent=assigned[key];expected=set(parent['keys'])|{k for k,p in assigned.items()if p['keys']==parent['keys']}
            linked=set(group_for(other,recovered)or[])
            if other['subject_type']!=parent['kind']:return False
            if linked:
                if not linked<=expected or not linked.intersection(parent['keys'])or not bound(other,fingerprint):return False
            elif not parent.get('allow_unlinked_type'):return False
        else:
            if t['subject_type']!=other['subject_type']:return False
            linked=set(group_for(other,recovered)or[])
            if key in allowed:
                if not linked<=allowed[key]or(linked and not bound(other,fingerprint)):return False
            elif linked!=set(group_for(t,original)or[]):return False
    return True


def correct_routes(video, tracks, data, presence, models, checkpoint, output, audit):
    """Borrow Type only through an already-certified nearby animal path.

    Provisional Unknowns never vote for a species. A linked correction must
    join its original animal path; clear independent source Type evidence
    may also resolve a view without inventing a path link. Confirmations
    cannot increase. Crops and identification features remain unchanged.
    """
    import copy,hashlib
    from pathlib import Path
    from animal_review_routes import group_for,recover
    original=(tracks,data,output,audit)
    candidates=[t for t in tracks if route_person_eligible(t)]
    if not candidates or not any(group_for(t,output)for t in output):return original
    if len(candidates)>4:return original
    fingerprint=hashlib.sha256(Path(video).read_bytes()).hexdigest();selected={};proposals=[]
    try:
        for t in candidates:
            checkpoint();parent=route_parent(t,tracks,output,presence,fingerprint)
            if parent is None or presence(t['crop_jpeg']).get('person_veto'):continue
            proposal=route_source_candidate(video,t,parent['kind'],data,models,checkpoint,
                                            anchor_supported=parent.get('appearance_supported',False))
            if proposal is not None:
                selected[t['key']]=dict(parent,allow_unlinked_type=proposal.pop('_allow_unlinked_type',False));proposals.append(proposal)
        if not selected or len(data['proposals'])+len(proposals)>4096:return original
        trial=copy.deepcopy([{k:v for k,v in t.items()if k not in('_animal_route_certificate','_review_link_keys')}for t in tracks])
        for t in trial:
            if t['key']in selected:t['subject_type']='Unknown'
        trial_data=dict(data,proposals=list(data['proposals'])+proposals)
        recovered,new_audit=recover(video,trial,trial_data,presence,models.cv2,checkpoint,budget=240)
        if new_audit.get('abstained')or not route_trial_valid(output,recovered,selected,fingerprint):return original
        changes=[dict(key=k,before='Person',after=p['kind'],anchors=list(p['keys']))for k,p in selected.items()]
        return trial,trial_data,recovered,dict(new_audit,person_type_corrections=changes)
    except TimeoutError:
        raise
    except (ValueError,OSError)as exc:
        return tracks,data,output,dict(audit,person_type_correction_abstained=str(exc))
