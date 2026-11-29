"""Attach a singleton source to one established animal, never merge animals."""
from collections import defaultdict


def attach(tracks, owners, fps, presence):
    import numpy as np
    from pc_helper_wire import sha
    from animal_review_routes import cosine, overlap
    from animal_vector_links import separated_sources
    from cat_vector_tracker import center, diagonal
    features = getattr(presence, 'evidence', {})
    def descriptor(t):
        f = features.get(sha(t['crop_jpeg']), {})
        return (f.get('embedding', t.get('embedding')),
                f.get('embedding_model', t.get('embedding_model')))
    def similarity(a, b):
        va, ma = descriptor(a); vb, mb = descriptor(b)
        return cosine(va, vb) if ma and ma == mb else -1.
    updated = dict(owners); audit = []; groups = defaultdict(list)
    for t in tracks:
        if updated.get(t['key']) is not None:
            groups[updated[t['key']]].append(t)
    for target in tracks:
        current = updated.get(target['key'])
        if current is not None and len(groups[current]) > 1:
            continue
        choices = []
        for component, members in groups.items():
            if component == current or len({t['crop_seconds'] for t in members}) < 2:
                continue
            if not any(not t['key'].startswith('motion-animal:') for t in members):
                continue
            if separated_sources(members + [target], fps):
                continue
            same = [t for t in members if abs(t['crop_seconds']-target['crop_seconds'])*fps < .5
                    and overlap(t['review_crop_box'], target['review_crop_box']) >= .3
                    and float(np.linalg.norm(center(t['review_crop_box'])-center(target['review_crop_box'])))
                    <= .35*max(diagonal(t['review_crop_box']), diagonal(target['review_crop_box']))]
            scores = sorted((similarity(target, t) for t in members), reverse=True)
            if same:
                if max(similarity(target, t) for t in same) >= .65 and scores[1] >= .5:
                    choices.append((scores[0], component, 'overlapping_source', 0.))
                continue
            if not target['key'].startswith('motion-animal:'):
                continue
            near = sorted(members, key=lambda t: abs(t['crop_seconds']-target['crop_seconds']))
            first = near[0]; gap = abs(first['crop_seconds']-target['crop_seconds'])
            size = max(1., diagonal(first['review_crop_box']), diagonal(target['review_crop_box']))
            reach = float(np.linalg.norm(center(first['review_crop_box'])-center(target['review_crop_box'])))/size
            if gap <= 2.25 and reach <= 1.25 and scores[0] >= .55 and scores[1] >= .45:
                choices.append((scores[0], component, 'reachable_source_endpoint', gap))
            elif gap <= 4. and reach <= 2.5 and scores[0] >= .7 and scores[1] >= .5:
                second = next((t for t in near[1:] if .4 <= abs(t['crop_seconds']-first['crop_seconds']) <= 2.25), None)
                if second is None:
                    continue
                velocity = (center(second['review_crop_box'])-center(first['review_crop_box']))/(second['crop_seconds']-first['crop_seconds'])
                predicted = center(first['review_crop_box']) + velocity*(target['crop_seconds']-first['crop_seconds'])
                if float(np.linalg.norm(predicted-center(target['review_crop_box'])))/size <= 1.:
                    choices.append((scores[0], component, 'projected_source_endpoint', gap))
        choices.sort(reverse=True)
        if not choices:
            continue
        score, component, method, gap = choices[0]
        if method == 'overlapping_source':
            if len(choices) != 1:
                continue
            margin = None
        else:
            competitors = [similarity(target, t) for other, members in groups.items()
                           if other not in (current, component) for t in members
                           if method == 'projected_source_endpoint' or
                           (abs(t['crop_seconds']-target['crop_seconds']) <= 3.25 and
                            float(np.linalg.norm(center(t['review_crop_box'])-center(target['review_crop_box']))) <=
                            1.25*max(diagonal(t['review_crop_box']), diagonal(target['review_crop_box'])))]
            competitors += [v[0] for v in choices[1:]]
            margin = score-max(competitors) if competitors else None
            if margin is None or margin < (.2 if method == 'projected_source_endpoint' else .15):
                continue
        updated[target['key']] = component
        groups[component].append(target)
        if current is not None:
            groups[current].remove(target)
        audit.append(dict(key=target['key'], component=component, method=method,
                          similarity=score, competitor_margin=margin, gap_seconds=gap))
    return updated, audit


def reconnect_edges(tracks, owners, fps, presence, source_size, data=None):
    """Rejoin established paths across a short absence at one image edge.

    One clear returning photograph must match two independent earlier views
    and beat every other observed animal. Names never enter the decision.
    """
    from animal_review_routes import cosine, eligible, MAX_MEMBERS
    from animal_vector_links import separated_sources
    from cat_vector_tracker import sources, area
    from route_species import resolve
    from pc_helper_wire import sha
    width,height=source_size
    features=getattr(presence,'evidence',{})
    groups=defaultdict(list)
    for t in tracks:
        if owners.get(t['key']) is not None:groups[owners[t['key']]].append(t)
    photos={};kinds={};limits={}
    for component,members in groups.items():
        native=[t for t in members if not t['key'].startswith(('motion-animal:','motion-path-view:'))]
        if not all(eligible(t) for t in members) or len({t['crop_seconds']for t in native})<2:continue
        kinds[component]=resolve(members,presence,data)[0]
        photos[component]=native
        observed=[(at,box)for t in members for at,box in sources(t,fps)]
        limits[component]=(min(observed,key=lambda v:v[0]),max(observed,key=lambda v:v[0]))
    def edges(box):
        if area(box)>.1*width*height:return set()
        return {name for name,yes in (('left',box[0]<=.01*width),('right',box[2]>=.99*width),
                                      ('top',box[1]<=.01*height),('bottom',box[3]>=.99*height)) if yes}
    def descriptor(t):
        answer=presence(t['crop_jpeg']);item=features.get(sha(t['crop_jpeg']),{})
        if answer.get('person_veto') or item.get('quality_score',0)<.2:return None,None
        return item.get('embedding'),item.get('embedding_model')
    proposals=[]
    for a,earlier in photos.items():
        for b,later in photos.items():
            if a==b or kinds[a] not in ('Cat','Dog') or kinds[a]!=kinds[b]:continue
            end,exit_box=limits[a][1];start,entry_box=limits[b][0];gap=(start-end)/fps
            boundary=edges(exit_box)&edges(entry_box)
            if not 2.25<gap<=10 or not boundary or len(groups[a])+len(groups[b])>MAX_MEMBERS:continue
            if separated_sources(groups[a]+groups[b],fps):continue
            for t in later:
                vector,model=descriptor(t)
                if vector is None or not (model or '').startswith('dinov2-small-cls-v1:'):continue
                scores=[]
                for u in earlier:
                    other,version=descriptor(u)
                    if version==model and sha(u['crop_jpeg'])!=sha(t['crop_jpeg']):scores.append((cosine(vector,other),u))
                scores.sort(key=lambda v:v[0],reverse=True)
                if not scores or scores[0][0]<.75:continue
                second=next((v for v in scores[1:] if v[0]>=.5 and
                             abs(v[1]['crop_seconds']-scores[0][1]['crop_seconds'])>=.5 and
                             sha(v[1]['crop_jpeg'])!=sha(scores[0][1]['crop_jpeg'])),None)
                if second is None:continue
                competitors=[]
                for component,members in groups.items():
                    if component in(a,b):continue
                    for u in members:
                        other,version=descriptor(u)
                        if version==model:competitors.append(cosine(vector,other))
                if not competitors or scores[0][0]-max(competitors)<.2:continue
                proposals.append(dict(left=a,right=b,score=scores[0][0],secondary=second[0],
                                      competitor_margin=scores[0][0]-max(competitors),gap_seconds=gap,
                                      boundary=sorted(boundary),source=t['key'],
                                      prototypes=[scores[0][1]['key'],second[1]['key']]))
    best={}
    for p in proposals:
        pair=(p['left'],p['right'])
        if pair not in best or p['score']>best[pair]['score']:best[pair]=p
    updated=dict(owners);used=set();audit=[]
    for p in sorted(best.values(),key=lambda v:(-v['score'],v['gap_seconds'],v['left'],v['right'])):
        a,b=p['left'],p['right']
        if a in used or b in used:continue
        if any(q is not p and ({a,b}&{q['left'],q['right']}) and p['score']-q['score']<.15 for q in best.values()):continue
        for t in groups[b]:updated[t['key']]=a
        used.update((a,b));audit.append(dict(p,method='same_edge_reentry',keys=sorted(t['key']for t in groups[a]+groups[b])))
    return updated,audit
