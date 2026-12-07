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
