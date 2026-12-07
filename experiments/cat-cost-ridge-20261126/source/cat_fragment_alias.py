"""Local-only alias certificates: keep overlapping crop evidence intact.

An alias means duplicate observations of one motion route, not concurrent
objects combined by identity similarity. Certificates never cross the PC wire.
"""
import hashlib
import math
import os
from dataclasses import dataclass

_ISSUER = object()


def signature(track):
    from cat_vector_tracker import sources
    return (track['key'], track['subject_type'], track['first_seen_seconds'],
            track['last_seen_seconds'], tuple(sources(track, 1000000)),
            hashlib.sha256(track.get('crop_jpeg', b'')).hexdigest())


@dataclass(frozen=True)
class _Certificate:
    issuer: object
    members: tuple
    video_sha256: str


def valid(members):
    if os.environ.get('BLINK_CAT_FRAGMENT_ALIASES') != '1':
        return False
    certificate = members[0].get('_cat_alias_certificate') if members else None
    if not isinstance(certificate, _Certificate) or certificate.issuer is not _ISSUER:
        return False
    if not 2 <= len(members) <= 8 or any(
            t.get('_cat_alias_certificate') is not certificate or
            t.get('subject_type') != 'Cat' or t.get('confirmed') or
            t.get('identity_id') is not None or t.get('analysis_excluded') for t in members):
        return False
    return tuple(sorted(signature(t) for t in members)) == certificate.members


def bound(item, fingerprint):
    certificate = item.get('_cat_alias_certificate')
    return (isinstance(certificate, _Certificate) and certificate.issuer is _ISSUER
            and certificate.video_sha256 == fingerprint)


def contained_anchor(body, crop):
    """The same full-body containment gate already used for alias ownership."""
    import numpy as np
    from cat_vector_tracker import coverage, center, diagonal
    distance = float(np.linalg.norm(center(body)-center(crop)))/max(1, diagonal(crop))
    return coverage(crop, body) >= .8 and coverage(body, crop) >= .45 and distance <= .25


def supported(edge):
    if not 0 < edge['gap_seconds'] <= 2.25 or len(edge['evidence']) != 2:
        return False
    for e in edge['evidence']:
        if e.get('inside', 0) < 12 or e.get('fraction', 0) < .9:
            return False
        if min(e.get('spread', [0, 0])) < 20:
            return False
    a, b = edge['evidence']
    return math.hypot(a['delta'][0] + b['delta'][0], a['delta'][1] + b['delta'][1]) <= 6


def components(ids, edges):
    accepted = [e for e in edges if supported(e)]
    # A fork or competing predecessor requires more evidence, never tie-breaking.
    accepted = [e for e in accepted if
                sum(x['left'] == e['left'] for x in accepted) == 1 and
                sum(x['right'] == e['right'] for x in accepted) == 1]
    groups = {i: {i} for i in ids}
    for e in accepted:
        joined = groups[e['left']] | groups[e['right']]
        for i in joined:
            groups[i] = joined
    return {i: min(g) for i, g in groups.items()}, accepted


def pixel_support(frames, start, box, end, target):
    import numpy as np
    from cat_alias_flow import local_traces
    src, dst, total = local_traces(frames, start, box, None, end, target)
    if src is None:
        return dict(initial=total, inside=0)
    inside = np.all((dst >= np.asarray(target[:2])/2) &
                    (dst <= np.asarray(target[2:])/2), axis=1)
    points = dst[inside]
    return dict(initial=total, inside=int(inside.sum()), fraction=float(inside.mean()),
                spread=(np.ptp(points, axis=0)*2).tolist() if len(points) else [0, 0],
                delta=(np.median(dst-src, axis=0)*2).tolist())


def local_proposals(detector, image, tracks, fps, index=None):
    """Original-pixel context at native Cat anchors; no identity zoom/scoring."""
    from cat_vector_tracker import candidates, sources
    h, w = image.shape[:2]
    size = min(384, h, w)
    native = candidates(tracks)
    windows = {}
    for t in native:
        for _, b in sources(t, fps):
            x = max(0, min(w-size, round((b[0]+b[2]-size)/2)))
            y = max(0, min(h-size, round((b[1]+b[3]-size)/2)))
            windows.setdefault((x,y), []).append(t)
    if len(windows) > 32:
        return []
    canonical = []
    for (x,y), members in sorted(windows.items()):
        match = next((r for r in canonical if abs(x-r[0])<size*.25 and abs(y-r[1])<size*.25), None)
        if match is None:
            match = [x,y,[]];canonical.append(match)
        match[2].extend(members)
    output = []
    people = list(getattr(detector, 'people', []))
    try:
        for x, y, members in canonical:
            # Keep canonical pixels stable. Only the search cadence changes.
            # Searching future/expired fragments is unnecessary.
            if index is not None and not any(t['first_seen_seconds']-.5 <= index/fps <= t['last_seen_seconds']+.5 for t in members):
                continue
            detector._motion_local_calls = getattr(detector, '_motion_local_calls', 0)+1
            for d in detector.detect(image[y:y+size, x:x+size]):
                if d['subject_type'] == 'Cat':
                    a, b, c, e = d['box']
                    output.append(dict(d, box=[a+x, b+y, c+x, e+y]))
    finally:
        detector.people = people
    return output


def next_sample(index, fps, count, paths, tracks):
    """Spend inference on moving/nearby cats; preserve all native anchors."""
    import numpy as np
    from cat_vector_tracker import candidates, sources, center, diagonal
    seconds = index/fps
    active = [p for p in paths if seconds-p['seen'] <= 1.000001]
    nearby = any(np.linalg.norm(center(a['box'])-center(b['box'])) <
                 diagonal(a['box'])+diagonal(b['box'])
                 for j, a in enumerate(active) for b in active[j+1:])
    moving = any(np.linalg.norm(p['velocity'])*.5 > .08*diagonal(p['box']) for p in active)
    lost = any(not p['history'].get(index, {}).get('observed', False) for p in active)
    interval = .125 if nearby or moving else (.25 if lost or len(active) > 1 else .5)
    proposed = index+max(1, round(fps*interval))
    anchors = [at for t in candidates(tracks) for at, _ in sources(t, fps) if index < at < count]
    return min([proposed, *anchors]) if anchors else proposed


def annotate(video, tracks, data, cv2, checkpoint=lambda: None):
    """Consume fresh original-pixel location proposals; never identity evidence.

    Native Cat boxes seed search/anchor checks; no boxes are handwritten here.
    This entry point is deliberately local/offline, behind a separate flag.
    """
    if os.environ.get('BLINK_CAT_FRAGMENT_ALIASES') != '1':
        return tracks, dict(disabled=True)
    import numpy as np
    from pathlib import Path
    from cat_vector_tracker import follow, candidates, sources, coverage, center, diagonal
    from identity_video_decode import ExactFrameReader
    paths, audit = follow(data, tracks)
    if audit.get('reservations') or not 1 <= len(paths) <= 8:
        return tracks, dict(abstained='ambiguous or unsupported route set')
    digest = hashlib.sha256(Path(video).read_bytes()).hexdigest()
    fps = data['fps']
    reader = ExactFrameReader(video, cv2, checkpoint)
    frames = {}
    try:
        count = int(reader.capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if count != data['count'] or abs(reader.capture.get(cv2.CAP_PROP_FPS)-fps) > 1e-6 or not 0 < count <= 45*fps:
            return tracks, dict(abstained='source geometry changed')
        for i in range(count):
            checkpoint()
            image = reader.read(i)
            frames[i] = cv2.cvtColor(cv2.resize(image, (image.shape[1]//2, image.shape[0]//2)), cv2.COLOR_BGR2GRAY)
    finally:
        reader.close()
    edges = []
    for a in paths:
        start = max(i for i, e in a['history'].items() if e['observed'])
        for b in paths:
            end = min(i for i, e in b['history'].items() if e['observed'])
            if not 0 < (end-start)/fps <= 2.25:
                continue
            # Do not bridge over another observed route during a detector gap.
            if any(start < i < end and e['observed'] for p in paths
                   if p['id'] not in (a['id'], b['id']) for i, e in p['history'].items()):
                continue
            box, target = a['history'][start]['box'], b['history'][end]['box']
            evidence = [pixel_support(frames, start, box, end, target),
                        pixel_support(frames, end, target, start, box)]
            edges.append(dict(left=a['id'], right=b['id'], start=start, end=end,
                              gap_seconds=(end-start)/fps, evidence=evidence))
    owners, edges = components([p['id'] for p in paths], edges)
    native = [t for t in candidates(tracks) if t.get('identity_id') is None]
    memberships = {}
    anchor_audit = []
    for t in native:
        votes = []
        for at, box in sources(t, fps):
            found = set()
            for p in paths:
                for i, e in p['history'].items():
                    if abs(i-at) > max(1, round(fps*.1)) or not e['observed'] or e['ambiguous']:
                        continue
                    body = e['box']
                    distance = float(np.linalg.norm(center(body)-center(box)))/max(1, diagonal(box))
                    if coverage(box, body) >= .8 and coverage(body, box) >= .45 and distance <= .25:
                        found.add(owners[p['id']])
            if not found:
                for e in edges:
                    if not e['start'] < at < e['end']:
                        continue
                    checks = [pixel_support(frames, endpoint, paths[pid]['history'][endpoint]['box'], at, box)
                              for pid, endpoint in ((e['left'], e['start']), (e['right'], e['end']))]
                    if all(c.get('inside', 0) >= 12 and c.get('fraction', 0) >= .9 and
                           min(c.get('spread', [0, 0])) >= 20 for c in checks):
                        found.add(owners[e['left']])
            votes.append(next(iter(found)) if len(found) == 1 else None)
        memberships[t['key']] = votes[0] if votes and None not in votes and len(set(votes)) == 1 else None
        anchor_audit.append(dict(key=t['key'], votes=votes))
    output = [dict(t) for t in tracks]
    for component in set(memberships.values()) - {None}:
        group = [t for t in output if memberships.get(t['key']) == component]
        if not 2 <= len(group) <= 8 or not any(t['subject_type'] == 'Cat' for t in group):
            continue
        keys = sorted(t['key'] for t in group)
        for t in group:
            if t['subject_type'] != 'Cat':
                t['_motion_recovered_type'] = t['subject_type']
                t['subject_type'] = 'Cat'
        certificate = _Certificate(_ISSUER, tuple(sorted(signature(t) for t in group)), digest)
        for t in group:
            t['_review_link_keys'] = keys
            t['_cat_alias_certificate'] = certificate
    if hashlib.sha256(Path(video).read_bytes()).hexdigest() != digest:
        return tracks, dict(abstained='source changed during alias recovery')
    return output, dict(edges=edges, anchors=anchor_audit, owners=memberships, video_sha256=digest)
