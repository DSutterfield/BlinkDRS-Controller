"""Joint observed-box continuity for existing animal crops."""
from collections import defaultdict


def _groups(data, native, legacy=False,weak_supported=(),velocity_hints=None,source_size=None,reservation_resolver=None):
    from cat_vector_tracker import follow, sources as full_sources, coverage, match_box
    def sources(track,fps):
        if track.get('detector_model')=='motion-animal-location-v1':
            return [(round(track['crop_seconds']*fps),track['review_crop_box'])]
        return full_sources(track,fps)

    rows = defaultdict(list)
    observations = [dict(d,fresh=True) for d in data['proposals']]
    for track in native:
        observations.extend(dict(frame=at, box=list(box), confidence=track.get('confidence', 0.), subject_type='Cat',fresh=False)
                            for at, box in sources(track, data['fps']))
    for detection in sorted(observations, key=lambda item: (item['frame'], not item['fresh'], -item['confidence'])):
        if detection['confidence'] < .35 and (legacy or detection['fresh'] and (detection['frame'],tuple(detection['box']))not in weak_supported):
            continue
        at, box = detection['frame'], detection['box']
        if any((min(coverage(box, other['box']), coverage(other['box'], box)) >= .7
                or not detection['fresh'] and max(coverage(box,other['box']),coverage(other['box'],box))>=.7)
               for other in rows[at]):
            continue
        rows[at].append(dict(detection, subject_type='Cat'))
    paths, audit = follow(dict(rows=rows, fps=data['fps']), native, native=native,allow_parts=True,max_gap=1. if legacy else 2.25,saved_anchors=not legacy,weak_locations=not legacy,
                          initial_velocity=None if legacy else lambda at,box:(velocity_hints or {}).get((at,tuple(box))),source_size=None if legacy else source_size)
    resolved=reservation_resolver(paths,audit)if reservation_resolver and not legacy else []
    released={(at,pid)for r in resolved for at in r['frames']for pid in r['reserved']}
    audit['resolved_reservations']=resolved
    members = defaultdict(list)
    source_paths = {}
    for track in native:
        votes = {answer[1] for at, box in sources(track, data['fps'])
                 if (answer := match_box(paths, at, box, data['fps'])) is not None}
        source_paths[track['key']] = sorted(votes)
        if len(votes) == 1:
            members[next(iter(votes))].append(track)
    accepted = []
    for path in paths:
        tracks = members[path['id']]
        cuts=sorted({r['frame'] for r in audit.get('reservations',[]) if not legacy
                     and path['id'] in r['reserved'] and (r['frame'],path['id'])not in released})
        # An unresolved crossing blocks links across it, not independently
        # observed fragments on the same side. Never split a native source.
        segments=defaultdict(list)
        for track in tracks:
            times=[at for at,box in sources(track,data['fps'])]
            bins={sum(at>=cut for cut in cuts) for at in times}
            if len(bins)==1:segments[next(iter(bins))].append(track)
        for segment,tracks in segments.items():
            if len(tracks) < 2:
                continue
            lo=min(t['crop_seconds'] for t in tracks)*data['fps']
            hi=max(t['crop_seconds'] for t in tracks)*data['fps']
            observed = {at: value for at, value in path['history'].items()
                        if value['observed'] and not value['ambiguous']}
            # A native crop alone cannot validate a path. Require repeated fresh
            # detector boxes along the same observed trajectory.
            fresh = {d['frame'] for d in data['proposals'] if (d['confidence'] >= .35 or not legacy and (d['frame'],tuple(d['box']))in weak_supported)
                     and sum(d['frame']>=cut for cut in cuts)==segment
                     and d['frame'] in observed
                     and min(coverage(d['box'], observed[d['frame']]['box']),
                             coverage(observed[d['frame']]['box'], d['box'])) >= .5}
            # Two independent detector observations can establish a sparse path
            # when they span a full second and both native crops vote for it.
            required_span = 1. if len(fresh) == 2 else .4
            if not legacy and sum(d['frame']in fresh and d['confidence']>=.35 for d in data['proposals'])<2 and (len(fresh)<4 or max(fresh)-min(fresh)<data['fps']*.5):continue
            if len(fresh) < 2 or max(fresh)-min(fresh) < data['fps']*required_span:
                continue
            accepted.append(dict(keys=[track['key'] for track in tracks], fresh_frames=sorted(fresh),path_id=path['id']))
    audit['observed_paths']={path['id']:{at:value['box']for at,value in path['history'].items()if value['observed'] and not value['ambiguous']}for path in paths}
    audit['source_paths'] = source_paths
    return accepted, audit


def groups(data,native,weak_supported=(),velocity_hints=None,source_size=None,reservation_resolver=None):
    data=dict(data,proposals=[r for r in data.get('proposals',[])if r.get('proposal_source')!='observed-body'])
    accepted,audit=_groups(data,native,weak_supported=weak_supported,velocity_hints=velocity_hints,source_size=source_size,reservation_resolver=reservation_resolver)
    audit['source_crossings']=source_crossings(audit,native,data['fps'])
    # A noisy point-flow hint must not strand a native crop when repeated
    # fresh body observations independently establish its trajectory. Keep
    # all primary separation constraints and whole established groups.
    if velocity_hints and any(not audit.get('source_paths',{}).get(t['key']) for t in native):
        direct,body_audit=_groups(data,native,source_size=source_size,
                                  reservation_resolver=reservation_resolver)
        for key,events in source_crossings(body_audit,native,data['fps']).items():
            audit['source_crossings'].setdefault(key,[]).extend(e for e in events if e not in audit['source_crossings'].get(key,[]))
        fallback=[]
        for link in direct:
            keys=set(link['keys'])
            if not any(not audit.get('source_paths',{}).get(k)for k in keys):continue
            overlapping=[g for g in accepted if keys.intersection(g['keys'])]
            if any(keys<=set(g['keys'])for g in overlapping):continue
            if any(set(g['keys'])-keys for g in overlapping):continue
            members=[t for t in native if t['key']in keys]
            if separated_sources(members,data['fps']):continue
            primary={pid for k in keys for pid in audit.get('source_paths',{}).get(k,[])}
            if any(not observed_compatible([a],b,audit)for a in primary for b in primary if a!=b):continue
            path_id=max(audit.get('observed_paths',{}),default=-1)+1
            observed=body_audit.get('observed_paths',{}).get(link['path_id'])
            if not observed:continue
            audit.setdefault('observed_paths',{})[path_id]=observed
            for key in keys:audit['source_paths'][key]=[path_id]
            accepted=[g for g in accepted if g not in overlapping]
            accepted.append(dict(link,path_id=path_id,method='fresh_body_observations'))
            fallback.append(sorted(keys))
        audit['fresh_body_fallback_groups']=fallback
    originals=[t for t in native if t.get('detector_model')!='motion-animal-location-v1']
    prior,previous=_groups(data,originals,legacy=True)
    for key,events in source_crossings(previous,originals,data['fps']).items():
        audit['source_crossings'].setdefault(key,[]).extend(e for e in events if e not in audit['source_crossings'].get(key,[]))
    def contradictory(group):
        old=[g for g in prior if set(g['keys']).intersection(group['keys'])]
        return any(not observed_compatible([a['path_id']],b['path_id'],previous)for i,a in enumerate(old)for b in old[:i]) or separated_sources([t for t in native if t['key']in group['keys']],data['fps'])
    accepted=[group for group in accepted if not contradictory(group)]
    preserved=[]
    for index,old in enumerate(prior):
        keys=set(old['keys'])
        overlap=[group for group in accepted if keys.intersection(group['keys'])]
        # An extension cannot unite two previously established animal paths.
        if any(not set(group['keys'])<=keys for group in overlap):
            # Retain a certified legacy link when same-side fresh observations
            # extend it. Each edge has independent motion evidence; the union
            # still cannot unite separately observed animals.
            combined=dict(overlap[0],keys=sorted(keys.union(*(set(g['keys'])for g in overlap))))
            if not contradictory(combined):
                accepted=[g for g in accepted if g not in overlap]
                accepted.append(combined)
            continue
        if any(keys<=set(group['keys'])for group in overlap):continue
        accepted=[group for group in accepted if group not in overlap]
        path_id=-(index+1)
        accepted.append(dict(old,path_id=path_id))
        audit.setdefault('observed_paths',{})[path_id]=previous.get('observed_paths',{}).get(old['path_id'],{})
        for key in keys:audit['source_paths'][key]=[path_id]
        preserved.append(sorted(keys))
    audit['preserved_original_groups']=preserved
    return accepted,audit


def source_crossings(audit,tracks,fps):
    """Bind crossing uncertainty before later path aliases change track IDs."""
    result={}
    for t in tracks:
        at=round(t['crop_seconds']*fps);paths=audit.get('source_paths',{}).get(t['key'],[])
        events=[dict(e)for e in audit.get('reservations',[])if abs(e['frame']-at)<=max(1,round(fps*.1))and set(paths).intersection(e['reserved'])]
        if events:result[t['key']]=events
    return result


def separated_sources(tracks, fps):
    from cat_vector_tracker import sources, coverage, center, diagonal
    import numpy as np

    anchors = [dict(sources(track, fps)) for track in tracks]
    for i, first in enumerate(anchors):
        for second in anchors[:i]:
            for at in first.keys() & second.keys():
                left, right = first[at], second[at]
                if (min(coverage(left,right),coverage(right,left)) < .1
                        and np.linalg.norm(center(left)-center(right)) > .6*max(diagonal(left),diagonal(right))):
                    return True
    return False


def observed_compatible(first, second, audit):
    """Different box-track numbers alone do not prove different animals."""
    import numpy as np
    from cat_vector_tracker import center,diagonal,coverage
    paths=audit.get('observed_paths',{})
    for other in first:
        a,b=paths.get(other,{}),paths.get(second,{})
        if not a or not b:return False
        for at in a.keys() & b.keys():
            left,right=a[at],b[at]
            if min(coverage(left,right),coverage(right,left))<.1 and np.linalg.norm(center(left)-center(right))>.6*max(diagonal(left),diagonal(right)):return False
    return True


def refine(data, native, owners, *, association=None):
    links, audit = association if association is not None else groups(data, native)
    updated = dict(owners)
    accepted = []
    by_key = {track['key']: track for track in native}
    next_component = max((value for value in owners.values() if value is not None), default=-1)+1
    for link in links:
        keys = set(link['keys'])
        components = {updated[key] for key in keys if updated.get(key) is not None}
        # A prior point component may have drifted across an occlusion. Do not
        # inherit a source which fresh box observations place on another path.
        keys.update(key for key, component in updated.items()
                    if component is not None and component in components
                    and audit.get('source_paths',{}).get(key)
                    and audit['source_paths'][key]==[link['path_id']])
        if separated_sources([by_key[key] for key in keys if key in by_key], data['fps']):
            continue
        for key in keys:
            updated[key] = next_component
        next_component += 1
        accepted.append(dict(link, keys=sorted(keys)))
    return updated, dict(groups=accepted, reservations=audit.get('reservations', []),
                         source_paths=audit.get('source_paths',{}))
