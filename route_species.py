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


def resolve(members, presence, data=None):
    import re
    def area(t):
        a,b,c,d=t['review_crop_box']; return (c-a)*(d-b)
    candidates=[];seen=set()
    for member in members:
        claim=member['subject_type'] if member['subject_type'] in ('Cat','Dog') else None
        match=re.match(r'^\d+:(Cat|Dog):',member['key'])
        if claim is None and match:claim=match[1]
        for view in [member]+[dict(member,**dict(v,crop_seconds=v['seconds'],review_crop_box=v['box']))
                               for v in member.get('views',[]) if v.get('box')]:
            if view['crop_jpeg'] in seen:continue
            seen.add(view['crop_jpeg']);candidates.append(dict(view,_claim=claim))
    ordered=sorted(candidates, key=lambda t: (-area(t), t['crop_seconds'], t['key']))
    largest=area(ordered[0]); audit=[]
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
