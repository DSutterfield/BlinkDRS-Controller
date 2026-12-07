"""Resolve animal Type from clear original views, independently of identity."""


def presence_result(ranks, quality):
    if len(ranks) != 3:
        return dict(person_veto=False, animal_supported=False, unavailable=True)
    scores = {r['subject_type']: r['score'] for r in ranks}
    top = ranks[0]; support = top['independent_similarities']
    return dict(person_veto=scores['Person'] > max(scores['Cat'], scores['Dog'])+.1,
                animal_supported=quality >= .2 and top['subject_type'] in ('Cat', 'Dog') and
                top['score'] >= .55 and top['score']-scores['Person'] >= .3 and
                len(support) >= 2 and support[1] >= .45,
                type_ranks=ranks, quality_score=quality)


def clear_reference_species(answers):
    """Two distinct confirmed images can distinguish conflicting crop Types."""
    kinds=set()
    for answer in answers:
        if answer.get('quality_score',0)<.2 or answer.get('person_veto'):continue
        ranks={r['subject_type']:r for r in answer.get('type_ranks',[])}
        if not all(k in ranks for k in ('Cat','Dog')):continue
        for kind,other in (('Cat','Dog'),('Dog','Cat')):
            support=ranks[kind]['independent_similarities'];alternative=ranks[other]['independent_similarities']
            if (len(support)>=2 and alternative and support[0]>=.75 and support[1]>=.65
                    and support[1]-alternative[0]>=.05):kinds.add(kind)
            if (len(support)>=3 and alternative and support[0]>=.70 and support[2]>=.65
                    and support[2]-alternative[0]>=.10):kinds.add(kind)
    return next(iter(kinds))if len(kinds)==1 else None


def clear_path_species(candidates, presence, largest):
    """Two clear source times may correct repeated broad-detector mistakes."""
    import hashlib
    answers=[]
    for t in candidates:
        a,b,c,d=t['review_crop_box']
        if (c-a)*(d-b)<largest*.25:continue
        answer=presence(t['crop_jpeg']);ranks=answer.get('type_ranks',[])
        if len(ranks)!=3 or answer.get('quality_score',0)<.2 or answer.get('person_veto'):continue
        top=ranks[0];support=top['independent_similarities']
        if top['subject_type']not in('Cat','Dog') or len(support)<2:continue
        answers.append((t,top,ranks[1]['score'],support[1]))
    kinds=set();sources=[]
    for t,top,other,second in answers:
        if top['score']<.75 or top['score']-other<.3 or second<.55:continue
        kind=top['subject_type']
        if any(r['subject_type']!=kind and r['score']>=.65 and r['score']-alt>=.2 and support>=.45
               for _,r,alt,support in answers):continue
        matches=[u for u,r,alt,support in answers if r['subject_type']==kind and
                 r['score']>=.75 and r['score']-alt>=.3 and support>=.55 and
                 abs(u['crop_seconds']-t['crop_seconds'])>=.5 and
                 hashlib.sha256(u['crop_jpeg']).digest()!=hashlib.sha256(t['crop_jpeg']).digest()]
        if matches:
            kinds.add(kind);sources.extend([t['key'],matches[0]['key']])
    return (next(iter(kinds)),dict(clear_path_type=True,sources=sorted(set(sources))))if len(kinds)==1 else None


def clear_detector_endpoint_species(candidates, presence, largest):
    """A clear endpoint needs a separate useful native view of that Type.

    Membership is already established by motion. Small partial views cannot
    decide alone, and a strong opposite reference result still vetoes them.
    """
    import hashlib,re
    from detector_species import reference_conflict
    context_largest=largest
    native=[t for t in candidates if t.get('_native') and re.match(r'^\d+:(Cat|Dog):',t['key'])]
    if len(native)<2:return None
    largest=max(area_for_endpoint(t)for t in native)
    useful=[t for t in native if area_for_endpoint(t)>=largest*.2 and
            min(t['review_crop_box'][2]-t['review_crop_box'][0],
                t['review_crop_box'][3]-t['review_crop_box'][1])>=24]
    times=[t['crop_seconds']for t in native]
    if not useful or max(times)-min(times)<.5:return None
    answers=[(t,presence(t['crop_jpeg']))for t in useful]
    for t,answer in answers:
        kind=t['_claim'];ranks=answer.get('type_ranks',[])
        if (kind not in('Cat','Dog')or t.get('confidence',0)<.6 or
                t['crop_seconds']not in(min(times),max(times))or
                answer.get('quality_score',0)<.2 or answer.get('person_veto')or len(ranks)!=3):continue
        top=ranks[0];support=top['independent_similarities']
        if (top['subject_type']!=kind or top['score']<.8 or
                top['score']-ranks[1]['score']<.3 or len(support)<2 or support[1]<.45):continue
        veto_answers=[presence(v['crop_jpeg'])for v in candidates if area_for_endpoint(v)>=context_largest*.25]
        if any(reference_conflict(kind,a.get('type_ranks',[]),a.get('quality_score',0))for a in veto_answers+[a for _,a in answers]):continue
        for u,a in answers:
            if (u['_claim']!=kind or u.get('confidence',0)<.6 or area_for_endpoint(u)<largest*.5 or
                    abs(u['crop_seconds']-t['crop_seconds'])<.5 or u['crop_jpeg']==t['crop_jpeg']or
                    a.get('quality_score',0)<.2 or a.get('person_veto')):continue
            ranks_by_kind={r['subject_type']:r for r in a.get('type_ranks',[])}
            if not all(k in ranks_by_kind for k in(kind,'Person')):continue
            chosen=ranks_by_kind[kind];matches=chosen['independent_similarities']
            if (chosen['score']>=.3 and chosen['score']-ranks_by_kind['Person']['score']>=.2 and
                    len(matches)>=2 and matches[1]>=.5):
                return kind,dict(clear_native_endpoint_type=True,sources=[u['key'],t['key']])
    return None


def area_for_endpoint(t):
    a,b,c,d=t['review_crop_box'];return(c-a)*(d-b)


def resolve(members, presence, data=None):
    from distant_subject_search import small_type
    retained=small_type(members,presence,data)
    if retained is not None:return retained
    import re
    def area(t):
        a,b,c,d=t['review_crop_box']; return (c-a)*(d-b)
    candidates=[];seen=set()
    for member in members:
        claim=member['subject_type'] if member['subject_type'] in ('Cat','Dog') else None
        match=re.match(r'^\d+:(Cat|Dog):',member['key'])
        # The resolver's own earlier guess must not become independent
        # corroboration of that same guess. Preserve the detector's proposal.
        if match:claim=match[1]
        for view in [member]+[dict(member,**dict(v,crop_seconds=v['seconds'],review_crop_box=v['box']))
                               for v in member.get('views',[]) if v.get('box')]:
            if view['crop_jpeg'] in seen:continue
            seen.add(view['crop_jpeg']);candidates.append(dict(view,_claim=claim,_native=view is member))
    ordered=sorted(candidates, key=lambda t: (-area(t), t['crop_seconds'], t['key']))
    largest=area(ordered[0]); audit=[]
    if len(members)==1:
        answers=[presence(t['crop_jpeg'])for t in ordered if area(t)>=largest*.25]
        kinds=set()
        for answer in answers:
            if answer.get('quality_score',0)<.2 or answer.get('person_veto'):continue
            ranks={r['subject_type']:r for r in answer.get('type_ranks',[])}
            for kind,other in (('Cat','Dog'),('Dog','Cat')):
                if kind not in ranks or other not in ranks:continue
                support=ranks[kind]['independent_similarities'];alternative=ranks[other]['independent_similarities']
                if (len(support)>=3 and alternative and support[0]>=.70 and support[2]>=.65
                        and support[2]-alternative[0]>=.10):kinds.add(kind)
        if len(kinds)==1:return next(iter(kinds)),dict(independent_three_reference_species=True,evidence=audit)
    if len(members)>=2:
        supported=clear_reference_species(presence(t['crop_jpeg'])for t in ordered if area(t)>=largest*.25)
        if supported is not None:
            return supported,dict(independent_reference_species=True,evidence=audit)
        endpoint=clear_detector_endpoint_species(ordered,presence,largest)
        if endpoint is not None:
            kind,proof=endpoint
            return kind,dict(**proof,evidence=audit)
        clear=clear_path_species(ordered,presence,largest)
        if clear is not None:
            kind,proof=clear
            return kind,dict(**proof,evidence=audit)
    if len({t['subject_type']for t in members if t['subject_type']in('Cat','Dog')})>1:
        supported=clear_reference_species(presence(t['crop_jpeg'])for t in ordered if area(t)>=largest*.25)
        if supported is not None:
            return supported,dict(independent_reference_species=True,evidence=audit)
    known=[t for t in members if area(t)>=largest*.25 and t['subject_type'] in ('Cat','Dog')]
    if (known and len(known)==len(members) and len({t['subject_type']for t in known})==1 and
            not any((m:=re.match(r'^\d+:(Cat|Dog):',t['key'])) and m[1]!=t['subject_type']for t in known)):
        source=max(known,key=area)
        return source['subject_type'],dict(source=source['key'],retained_native_type=True,evidence=audit)
    # Unknown individual-review crops cannot erase an established native
    # Type seen independently in two useful views. Earlier corrected guesses
    # do not vote for themselves: the original per-frame claim must agree.
    accepted={t['subject_type']for t in members if t['subject_type']in('Cat','Dog')}
    if len(accepted)==1:
        kind=next(iter(accepted));supported=[]
        import math,hashlib
        for t in known:
            match=re.match(r'^\d+:(Cat|Dog):',t['key'])
            at=t.get('crop_seconds')
            if not match or match[1]!=kind or not isinstance(at,(int,float))or not math.isfinite(at):continue
            supported.append((t,at,hashlib.sha256(t['crop_jpeg']).digest()))
        from detector_species import reference_conflict
        contrary=any(reference_conflict(kind,answer.get('type_ranks',[]),answer.get('quality_score',0))
                     for answer in (presence(t['crop_jpeg'])for t in ordered if area(t)>=largest*.25))
        if not contrary and any(abs(a[1]-b[1])>=.5 and a[2]!=b[2] for i,a in enumerate(supported)for b in supported[i+1:]):
            return kind,dict(retained_multi_view_native_type=True,sources=[a[0]['key']for a in supported],evidence=audit)
    from route_type_evidence import corroborate
    for t in ordered:
        # A tiny distant head must not overturn a useful full-body view.
        if area(t) < largest*.25:
            continue
        if t['subject_type']=='Unknown':
            supported=corroborate([t],presence,data)
            if supported is not None:
                kind,proof=supported
                return kind,dict(**proof,evidence=audit,clear_unresolved_view=True)
        answer=presence(t['crop_jpeg']); ranks=answer.get('type_ranks', [])
        if len(ranks)!=3 or answer.get('quality_score', 0)<.2 or answer.get('person_veto'):
            continue
        top=ranks[0]; support=top['independent_similarities']
        audit.append(dict(key=t['key'], kind=top['subject_type'], score=top['score'],
                          margin=top['score']-ranks[1]['score']))
        agrees=t['_claim'] in (None,top['subject_type'])
        strong=(top['score']>=(.65 if agrees else .8) and
                top['score']-ranks[1]['score']>=(.2 if agrees else .3))
        if (top['subject_type'] in ('Cat','Dog') and strong and
                len(support)>=2 and support[1]>=.45):
            return top['subject_type'], dict(source=t['key'], evidence=audit)
    # Native Types have already passed the ordinary subject-type resolver.
    # Weak later views cannot erase that decision; exclude tiny part crops.
    known=[t for t in members if area(t)>=largest*.25 and t['subject_type'] in ('Cat','Dog')]
    if known and len({t['subject_type'] for t in known})==1:
        source=max(known,key=area)
        return source['subject_type'],dict(source=source['key'],retained_native_type=True,evidence=audit)
    supported=corroborate(ordered,presence,data)
    if supported is not None:
        kind,proof=supported
        return kind,dict(**proof,evidence=audit)
    return 'Unknown', dict(reason='no clear supported species view', evidence=audit)


