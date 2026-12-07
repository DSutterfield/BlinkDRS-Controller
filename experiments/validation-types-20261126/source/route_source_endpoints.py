"""Reconnect individual source fragments to independently established paths.

Point components can drift through a crossing. An endpoint correction moves
one original observation, never all siblings of that possibly drifted component.
"""

def reconcile(tracks, owners, fps, established):
    from animal_review_routes import cosine
    from animal_vector_links import separated_sources
    from cat_vector_tracker import center, diagonal
    import numpy as np

    updated = dict(owners)
    trusted = {updated[key] for group in established for key in group
               if key in updated and updated[key] is not None
               and len({updated.get(k) for k in group}) == 1 and len(group) >= 2}
    links = []
    for _ in tracks:
        choices = {}
        for left in tracks:
            for right in tracks:
                if left is right:
                    continue
                a, b = updated.get(left['key']), updated.get(right['key'])
                if a == b or (a in trusted) == (b in trusted):
                    continue
                gap = right['first_seen_seconds'] - left['last_seen_seconds']
                if not 0 < gap <= 2.25:
                    continue
                model = left.get('embedding_model') or ''
                if not model.startswith('dinov2-small-cls-v1:') or right.get('embedding_model') != model:
                    continue
                score = cosine(left.get('embedding'), right.get('embedding'))
                distance = float(np.linalg.norm(center(left['box']) - center(right['first_box']))) / max(1., diagonal(left['box']), diagonal(right['first_box']))
                if score < .55 or distance > .8 or distance > .65 and (score < .6 or gap > 1.25):
                    continue
                target, component = (right, a) if a in trusted else (left, b)
                members = [t for t in tracks if updated.get(t['key']) == component]
                if separated_sources(members + [target], fps):
                    continue
                choices.setdefault(target['key'], []).append((score, -gap, component, left['key'], right['key'], distance))
        changed = False
        for key in sorted(choices):
            # A fragment which became established earlier in this round is
            # locked; competing established paths never overwrite each other.
            if updated.get(key) in trusted:
                continue
            values = sorted(choices[key], reverse=True)
            best = values[0]
            competitors = [v[0] for v in values if v[2] != best[2]]
            if competitors and best[0] - max(competitors) < .15:
                continue
            component = best[2]
            members = [t for t in tracks if updated.get(t['key']) == component]
            target = next(t for t in tracks if t['key'] == key)
            if separated_sources(members + [target], fps):
                continue
            updated[key] = component
            links.append(dict(key=key, component=component, left=best[3], right=best[4], similarity=best[0], gap_seconds=-best[1], distance=best[5], method='established_source_endpoint'))
            changed = True
        if not changed:
            break
    return updated, links
