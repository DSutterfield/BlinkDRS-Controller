"""Offline review-only animal routes: location and endpoint continuity first.

Species disagreement is retained for one human decision. A process-local
certificate binds every original crop; it is never accepted over the PC wire.
"""
import hashlib
import math
import os
import time
from dataclasses import dataclass

ISSUER = object()
FLAG = 'BLINK_ANIMAL_REVIEW_ROUTES'
MAX_MEMBERS = 16


def signature(t):
    from cat_fragment_alias import signature as source_signature
    return (source_signature(t), tuple(t.get('embedding') or ()), t.get('embedding_model'),
            tuple((v['seconds'],hashlib.sha256(v.get('crop_jpeg',b'')).hexdigest())
                  for v in t.get('views',[])))


@dataclass(frozen=True)
class Certificate:
    issuer: object
    members: tuple
    fingerprint: str


def valid(members):
    if os.environ.get(FLAG) != '1' or not 2 <= len(members) <= MAX_MEMBERS:
        return False
    c = members[0].get('_animal_route_certificate')
    return (isinstance(c, Certificate) and c.issuer is ISSUER and
            all(t.get('_animal_route_certificate') is c and t['subject_type'] in ('Unknown','Cat','Dog') and t['subject_type']==members[0]['subject_type']
                and not t.get('confirmed') and not t.get('analysis_excluded')
                and t.get('identity_id') is None for t in members) and
            tuple(sorted(signature(t) for t in members)) == c.members)


def bound(item, fingerprint):
    c = item.get('_animal_route_certificate')
    return isinstance(c, Certificate) and c.issuer is ISSUER and c.fingerprint == fingerprint


def group_for(item, observations):
    keys = item.get('_review_link_keys', [])
    by_key = {t['key']: t for t in observations}
    if not isinstance(keys, list) or item.get('key') not in keys or len(set(keys)) != len(keys) or any(k not in by_key for k in keys):
        return None
    members = [by_key[k] for k in keys]
    return keys if valid(members) and all(t.get('_review_link_keys') == keys for t in members) else None


def eligible(t):
    return (t['subject_type'] in ('Cat', 'Dog', 'Unknown') and
            not t.get('confirmed') and not t.get('analysis_excluded') and t.get('identity_id') is None)


def cosine(a, b):
    import numpy as np
    if not a or not b or len(a) != len(b):
        return -1.
    a, b = np.asarray(a), np.asarray(b)
    return float(a@b/max(1e-12, np.linalg.norm(a)*np.linalg.norm(b)))


def overlap(a, b):
    from cat_vector_tracker import coverage
    return min(coverage(a, b), coverage(b, a))



def bounded_supplemental_seeds(seeds, native, fps, limit):
    """Reserve every native anchor; diversify optional point traces only.

    Original detector proposals remain in the source inventory and separation
    vetoes. Selecting a point-trace seed neither removes an observation nor
    establishes that two crops belong to the same animal.
    """
    capacity = max(0, limit-len(native))
    if len(seeds) <= capacity:
        return seeds
    if capacity == 0:
        return []
    anchors = [(round(t['crop_seconds']*fps), t['review_crop_box']) for t in native]
    pending = list(seeds)
    selected = []
    def distance(r, anchor):
        at, box = anchor
        b = r['box']
        scale = max(1., math.hypot(box[2]-box[0], box[3]-box[1]),
                    math.hypot(b[2]-b[0], b[3]-b[1]))
        spatial = math.hypot((b[0]+b[2]-box[0]-box[2])/2,
                             (b[1]+b[3]-box[1]-box[3])/2)/scale
        return min(2., abs(r['frame']-at)/max(1., fps*.8)) + min(2., spatial) + 1-overlap(b, box)
    # Each candidate's nearest existing anchor can only get closer after a
    # new seed is selected. Reuse those exact distances instead of comparing
    # every old anchor again on every greedy-selection round.
    pending = [(row,min((distance(row,a) for a in anchors),default=math.inf)) for row in pending]
    while pending and len(selected) < capacity:
        def priority(item):
            row,novelty = item
            if novelty == math.inf:novelty = 0.
            return (row['confidence']>=.35, novelty, row['confidence'], -row['frame'], tuple(row['box']))
        pick = max(range(len(pending)), key=lambda i: priority(pending[i]))
        row,_ = pending.pop(pick)
        selected.append(row)
        anchor = (row['frame'],row['box'])
        pending = [(r,min(novelty,distance(r,anchor))) for r,novelty in pending]
    return selected


def separated(a, b):
    # A contour is a possible body PART, not independent proof of a second
    # animal. Detector-seeded routes supply the separation constraint.
    if not a[0].get('detector') or not b[0].get('detector'):
        return False
    import numpy as np
    from cat_vector_tracker import center, diagonal
    ra, ha = a; rb, hb = b
    observed = 'observed_boxes' in ra and 'observed_boxes' in rb
    times = set(ra['observed_boxes']) & set(rb['observed_boxes']) if observed else (ra['seed'], rb['seed'])
    for at in times:
        if at in ha and at in hb:
            x, y = (ra['observed_boxes'][at], rb['observed_boxes'][at]) if observed else (ha[at]['box'], hb[at]['box'])
            if overlap(x, y) < .1 and np.linalg.norm(center(x)-center(y)) > .6*max(diagonal(x), diagonal(y)):
                return True
    return False


def same_footprint(a, b):
    from cat_vector_tracker import coverage
    return overlap(a,b) >= .5 or max(coverage(a,b),coverage(b,a)) >= .8


def mergeable(a, b, fps, *, separation=None):
    """Several separated shared observations, with a seed-frame separation veto."""
    if (separation or separated)(a,b):
        return False
    ra, ha = a; rb, hb = b
    shared = sorted(set(ha).intersection(hb))
    good = [i for i in shared[::max(1, round(fps*.2))] if same_footprint(ha[i]['box'], hb[i]['box'])]
    return len(good) >= 3 and good[-1]-good[0] >= fps*.4


def can_join(routes, root, left, right, *, separation=None):
    return not any((separation or separated)(routes[i],routes[j]) for i in range(len(routes)) if root(i)==left
                   for j in range(len(routes)) if root(j)==right)


def short_gap(left, right, fps):
    """Two observed motion segments agree across a brief loss of points."""
    import numpy as np
    from cat_vector_tracker import center

    end, start = max(left), min(right)
    if not 0 < start - end <= fps * .36 or min(len(left), len(right)) < 4:
        return False
    if not same_footprint(left[end]['box'], right[start]['box']):
        return False
    lookback = max(3, round(fps * .24))
    before = center(left[end]['box']) - center(left[max(min(left), end-lookback)]['box'])
    after = center(right[min(max(right), start+lookback)]['box']) - center(right[start]['box'])
    displacement = center(right[start]['box']) - center(left[end]['box'])
    if min(np.linalg.norm(before), np.linalg.norm(after)) < 5:
        return False
    return before @ after > 0 and before @ displacement > 0 and after @ displacement > 0


def occlusion_gap(left, right, fps):
    """A brief loss joins coherent point paths at one physical footprint."""
    import numpy as np
    from cat_vector_tracker import center
    end,start=max(left),min(right)
    if not 0<start-end<=fps*1.1 or min(len(left),len(right))<fps:return False
    if not same_footprint(left[end]['box'],right[start]['box']):return False
    before=center(left[end]['box'])-center(left[max(min(left),end-round(fps*.24))]['box'])
    after=center(right[min(max(right),start+round(fps*.24))]['box'])-center(right[start]['box'])
    shift=center(right[start]['box'])-center(left[end]['box'])
    a,b=np.linalg.norm(before),np.linalg.norm(after)
    if a>=5 and b>=5:return before@after>0 and before@shift>0 and after@shift>0
    # An animal may stop at an occluder; two stationary background clouds
    # cannot establish a handoff. Component exclusivity/separation still apply.
    moving=before if a>=5 and b<2 else after if b>=5 and a<2 else None
    return moving is not None and moving@shift>0


def endpoint_evidence(a, b, peers):
    import numpy as np
    from cat_vector_tracker import center,diagonal
    gap=b['first_seen_seconds']-a['last_seen_seconds']
    if not 0<gap<=2.25 or a.get('embedding_model')!=b.get('embedding_model'):
        return None
    if not str(a.get('embedding_model','')).startswith('dinov2-small-cls-v1:'):
        return None
    score=cosine(a.get('embedding'),b.get('embedding'))
    alternatives=[cosine(p.get('embedding'),b.get('embedding')) for p in peers]
    margin=score-max(alternatives) if alternatives else None
    if score<.55 or margin is not None and margin<.15:
        return None
    distance=np.linalg.norm(center(a['box'])-center(b['first_box']))/max(1,diagonal(a['box']))
    # A faster departure may move one body diagonal in a short gap. Permit
    # this wider reach only when a competing endpoint is clearly rejected.
    return (score,margin) if distance<=.65 or distance<=1.0 and margin is not None and margin>=.2 else None


def endpoint_owners(native, owners, fps, *, source_paths=None):
    """Resolve lost/drifted point ownership with discriminating endpoints.

    Point trajectories can drift onto another animal after an occlusion. A
    clear short endpoint handoff may correct the source crop's membership,
    but cannot unite independently separated source observations.
    """
    from animal_vector_links import separated_sources
    updated=dict(owners); links=[]; candidates=[]
    for a in native:
        for b in native:
            if a is b:continue
            peers=[p for p in native if p is not a and p is not b
                   and abs(p['crop_seconds']-a['crop_seconds'])<=.25
                   and separated_sources([a,p],fps)]
            if not peers:continue
            answer=endpoint_evidence(a,b,peers)
            if answer is not None and answer[1] is not None and answer[1]>=.2:
                candidates.append((a,b,*answer))
    for a,b,score,margin in candidates:
        if sum(x[0]['key']==a['key'] for x in candidates)!=1 or sum(x[1]['key']==b['key'] for x in candidates)!=1:continue
        left,right=updated.get(a['key']),updated.get(b['key'])
        if left==right:continue
        target=left if left is not None else right
        if target is None:continue
        moved=b if left is not None else a
        moving={moved['key']}
        path=(source_paths or {}).get(moved['key'],[])
        # Re-identifying an endpoint must preserve siblings already tied to
        # that pixel component AND the same single observed box trajectory.
        # Ambiguous/competing box paths do not inherit the endpoint decision.
        previous=updated.get(moved['key'])
        if previous is not None and len(path)==1:
            moving.update(t['key'] for t in native
                          if updated.get(t['key'])==previous
                          and (source_paths or {}).get(t['key'])==path)
        proposed=[t for t in native if updated.get(t['key'])==target or t['key'] in moving]
        if separated_sources(proposed,fps):continue
        for key in moving:updated[key]=target
        links.append(dict(left=a['key'],right=b['key'],reassigned=moved['key'],
                          continuity_members=sorted(moving),similarity=score,competitor_margin=margin))
    return updated,links


def boundary_view(track, seconds, model):
    """Return a comparable image saved at this boundary."""
    candidates = [
        (abs(view['seconds'] - seconds), view.get('embedding'))
        for view in track.get('views', [])
        if view.get('embedding_model') == model and view.get('embedding')
    ]
    if track.get('embedding_model') == model and track.get('embedding'):
        candidates.append((abs(track['crop_seconds'] - seconds), track['embedding']))
    nearest = min(candidates, key=lambda item: item[0], default=None)
    return nearest[1] if nearest and nearest[0] <= .25 else None


def component_handoffs(native, owners, fps):
    """Use clear crops on either side of a short, geometrically bounded gap.

    A partial flank at the boundary need not itself carry a useful descriptor.
    Earlier/later clear crops belong to already validated components. A real
    concurrent competitor and an all-pairs source-separation veto are required.
    """
    import numpy as np
    from cat_vector_tracker import center,diagonal
    from animal_vector_links import separated_sources
    groups={c:[t for t in native if owners.get(t['key'])==c]
            for c in {owners.get(t['key']) for t in native} if c is not None}
    candidates=[]
    for left,a in groups.items():
        for right,b in groups.items():
            if left==right or separated_sources(a+b,fps):continue
            end=max(a,key=lambda t:t['last_seen_seconds']);start=min(b,key=lambda t:t['first_seen_seconds'])
            gap=start['first_seen_seconds']-end['last_seen_seconds']
            distance=np.linalg.norm(center(end['box'])-center(start['first_box']))/max(1,diagonal(end['box']),diagonal(start['first_box']))
            if not 0<gap<=2.25 or distance>1.:continue
            proofs=[]
            for first in a:
                peers=[t for t in native if owners.get(t['key']) not in (left,right)
                       and abs(t['crop_seconds']-first['crop_seconds'])<=.25
                       and separated_sources([first,t],fps)]
                if not peers:continue
                for second in b:
                    model=first.get('embedding_model') or ''
                    if not model.startswith('dinov2-small-cls-v1:') or second.get('embedding_model')!=model:continue
                    score=cosine(first.get('embedding'),second.get('embedding'))
                    margin=score-max(cosine(p.get('embedding'),second.get('embedding')) for p in peers)
                    if score>=.55 and margin>=.15:proofs.append((margin,score,first['key'],second['key']))
            if proofs:candidates.append((left,right,max(proofs),gap,float(distance)))
    updated=dict(owners);accepted=[]
    for left,right,proof,gap,distance in candidates:
        if sum(x[0]==left for x in candidates)!=1 or sum(x[1]==right for x in candidates)!=1:continue
        keys={t['key'] for t in groups[left]+groups[right]}
        components={updated[k] for k in keys}
        proposed=[t for t in native if updated.get(t['key']) in components]
        if separated_sources(proposed,fps):continue
        target=min(components)
        for key in updated:
            if updated[key] in components:updated[key]=target
        margin,score,first,second=proof
        accepted.append(dict(left=first,right=second,gap_seconds=gap,distance=distance,similarity=score,competitor_margin=margin))
    return updated,accepted


def bracketed_fragments(native, owners, evidence):
    """Attach a loose crop only to a route observed on both sides of it."""
    assigned = [(track, owners[track['key']]) for track in native]
    sizes = {}
    for _, component in assigned:
        if component is not None:
            sizes[component] = sizes.get(component, 0) + 1
    links = {}
    for track, current in assigned:
        if sizes.get(current, 0) > 1 or track['last_seen_seconds'] - track['first_seen_seconds'] > .5:
            continue
        model = track.get('embedding_model') or ''
        vector = track.get('embedding')
        if not model.startswith('dinov2-small-cls-v1:') or not vector:
            continue
        points = evidence(track)
        plausible = sorted(
            ((count, component) for component, count in points.items()
             if component != current and sizes.get(component, 0)),
            reverse=True,
        )
        if not plausible or plausible[0][0] < 12:
            continue
        count, target = plausible[0]
        if len(plausible) > 1 and count < 1.5 * plausible[1][0]:
            continue
        before = [(t['last_seen_seconds'], t) for t, c in assigned
                  if c == target and 0 < track['first_seen_seconds'] - t['last_seen_seconds'] <= 2.25]
        after = [(t['first_seen_seconds'], t) for t, c in assigned
                 if c == target and 0 < t['first_seen_seconds'] - track['last_seen_seconds'] <= 2.25]
        if not before or not after:
            continue
        scores = []
        for seconds, boundary in (max(before, key=lambda item: item[0]), min(after, key=lambda item: item[0])):
            score = cosine(boundary_view(boundary, seconds, model), vector)
            competitors = [
                boundary_view(other, seconds, model) for other, c in assigned
                if c is not None and c not in (target, current)
                and other['first_seen_seconds'] <= seconds <= other['last_seen_seconds']
            ]
            if score < .55 or any(view is None or score - cosine(view, vector) < .15 for view in competitors):
                break
            scores.append(score)
        if len(scores) == 2:
            links[track['key']] = dict(component=target, points=count, similarities=scores)
    return links


def recovery_view(observations,color,presence,cv2,checkpoint=lambda:None):
    """Try bounded distinct original views; accept once or stop on Person veto."""
    tried=set()
    for r in sorted(observations,key=lambda r:(r['box'][2]-r['box'][0])*(r['box'][3]-r['box'][1])*r['confidence'],reverse=True):
        if r['frame'] in tried:continue
        tried.add(r['frame']);checkpoint()
        a,b,c,d=map(round,r['box'])
        if hasattr(color,'jpeg'):
            jpeg=color.jpeg(r['frame'],r['box']);ok=jpeg is not None
        else:
            crop=color[r['frame']][b:d,a:c]
            ok,jpeg=cv2.imencode('.jpg',crop,[cv2.IMWRITE_JPEG_QUALITY,85])
        result=presence(jpeg.tobytes()) if ok else {}
        if result.get('person_veto'):return None
        if result.get('animal_supported'):return r,a,b,c,d,jpeg
        if len(tried)>=3:return None
    return None


def recover(video, tracks, data, presence, cv2, checkpoint=lambda: None, *, budget=90., frame_observer=None):
    flag=os.environ.get('BLINK_ROUTE_SERIAL_ASSOCIATION','0')
    if flag not in('0','1'):raise ValueError('Serial association must be 0 or 1')
    def run():
        from route_frame_store import FrameStores
        with FrameStores()as stores:
            return _recover(video,tracks,data,presence,cv2,checkpoint,budget=budget,frame_observer=frame_observer,frame_stores=stores)
    if flag=='0':return run()
    previous=cv2.getNumThreads()
    if previous==1:return run()
    try:
        cv2.setNumThreads(1)
        from route_motion_points import stats
        stats['association_scopes']+=1
        return run()
    finally:cv2.setNumThreads(previous)


def _recover(video, tracks, data, presence, cv2, checkpoint=lambda: None, *, budget=90., frame_observer=None,frame_stores=None):
    """Data are fresh class-neutral location proposals on ORIGINAL pixels.

    Presence returns only independent Type evidence, never a name/gallery ID.
    Native frames are fresh worker observations, not hand-placed endpoint boxes.
    """
    if os.environ.get(FLAG) != '1':
        return tracks, dict(disabled=True)
    if type(budget) not in (int,float) or not math.isfinite(budget) or not 1<=budget<=240:raise ValueError('Invalid route association budget')
    observed_bodies=[r for r in data['proposals']if r.get('proposal_source')=='observed-body']
    data=dict(data,proposals=[r for r in data['proposals']if r.get('proposal_source')!='observed-body'])
    import numpy as np
    if len(tracks)>64 or len({t['key'] for t in tracks})!=len(tracks):
        return tracks, dict(abstained='unsupported source set')
    from pathlib import Path
    from identity_video_decode import ExactFrameReader
    from route_motion_points import trace, support
    from cat_vector_tracker import coverage, center, diagonal
    digest = hashlib.sha256(Path(video).read_bytes()).hexdigest()
    def check():
        checkpoint()
        if time.monotonic()-started>budget:
            raise TimeoutError('Offline route-association budget reached')
    fps = data['fps']; reader = ExactFrameReader(video, cv2, checkpoint)
    from route_source_crops import SourceCrops
    frames, color = frame_stores.bank()if frame_stores is not None else{}, SourceCrops(cv2)
    try:
        count = int(reader.capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if not math.isfinite(fps) or not 0<fps<=120 or not 1<=count<=45*fps or count != data['count'] or abs(reader.capture.get(cv2.CAP_PROP_FPS)-fps) > 1e-6:
            return tracks, dict(abstained='source geometry changed')
        if any(not 0<=round(t['crop_seconds']*fps)<count or len(t.get('review_crop_box',[]))!=4
               for t in tracks if eligible(t)):
            return tracks, dict(abstained='source anchor changed')
        from collections import defaultdict
        needed=defaultdict(list)
        weak_proposals=sorted((r for r in data['proposals']if .15<=r['confidence']<.35),key=lambda r:(-r['confidence'],r['frame'],tuple(r['box'])))[:64]
        weak_anchors={(r['frame'],tuple(r['box']))for r in weak_proposals}
        for r in data['proposals']+observed_bodies:
            if r['confidence']>=.35 or (r['frame'],tuple(r['box']))in weak_anchors:needed[int(r['frame'])].append(r)
        for i in range(count):
            checkpoint(); im = reader.read_view(i) if hasattr(reader,'read_view') else reader.read(i)
            if frame_observer is not None:frame_observer(i,im)
            from portable_video import enabled as portable_source
            frames[i] = cv2.cvtColor(cv2.resize(im, (im.shape[1]//2, im.shape[0]//2),interpolation=cv2.INTER_LINEAR_EXACT if portable_source() else cv2.INTER_LINEAR), cv2.COLOR_BGR2GRAY)
            if i in needed:
                color.remember(i,im,needed[i])
    finally:
        reader.close()
    # Source inventory, geometry, decode and crop validation have their own
    # bounds and cancellation checkpoints. Do not spend the association budget
    # on that I/O before any trajectories can be compared.
    started = time.monotonic()
    background = np.median(np.stack([frames[i] for i in range(0, count, max(1, round(fps*.5)))]), axis=0).astype(np.uint8)
    crop_motion={}
    for t in tracks:
        if not eligible(t):continue
        at=round(t['crop_seconds']*fps);a,b,c,d=[round(x/2)for x in t['review_crop_box']]
        residual=cv2.absdiff(frames[at],background)[b:d,a:c]
        crop_motion[t['key']]=dict(fraction=float(np.mean(residual>20)),mean=float(np.mean(residual)),p95=float(np.percentile(residual,95)))
    type_info = {t['key']: presence(t['crop_jpeg']) for t in tracks if eligible(t)}
    # Missing Type features are uncertainty, not an incomplete source scan.
    # Continue location tracking; unavailable evidence still cannot authorize
    # new animal discovery, a Person veto, or a positive species decision.
    native = [t for t in tracks if eligible(t) and not type_info[t['key']]['person_veto']]
    proposals = sorted((r for r in data['proposals'] if r['confidence'] >= .35), key=lambda r:(r['frame'], -r['confidence']))
    seeds = []
    for r in proposals:
        if any(abs(r['frame']-s['frame']) < fps*.8 and overlap(r['box'], s['box']) > .5 for s in seeds):
            continue
        seeds.append(r)
    # Keep supplemental seeds around a saved crop or a short gap in a
    # detector path. Weak proposals are never candidates for a new card.
    anchor_frames = {round(t['crop_seconds']*fps) for t in native}
    extra = []
    for r in sorted(data['proposals'], key=lambda r: (r['frame'], -r['confidence'])):
        if len(extra) >= min(10, max(0, 38-len(seeds))):
            break
        at = r['frame']
        if r['confidence'] < .22:
            continue
        near_anchor = any(abs(at-anchor) <= fps*.12 for anchor in anchor_frames)
        near_seed = any(abs(at-s['frame']) <= fps*.6 and overlap(r['box'],s['box']) >= .38 for s in seeds)
        if not (near_anchor or near_seed):
            continue
        if any(abs(at-s['frame']) <= fps*.16 and overlap(r['box'],s['box']) > .5 for s in seeds+extra):
            continue
        extra.append(r)
    # Improve local contrast only for point tracking. Detection, foreground
    # masks and published crop bytes all use the original frames.
    contrast = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    motion_frames = frame_stores.bank()if frame_stores is not None else{}
    for i,frame in frames.items():motion_frames[i]=contrast.apply(frame)
    route_limit=64 if portable_source() else 48
    routes = []
    skipped_auxiliary = 0
    represented = {}
    selected_seeds = []
    for r in seeds+extra:
        # Only under resource pressure, reuse a full native body at the SAME
        # original frame instead of tracing a nearly identical second box.
        # Keep every detector observation in data and all native observations.
        matches = [t for t in native if round(t['crop_seconds']*fps)==r['frame']
                   and overlap(t['review_crop_box'],r['box'])>=.8]
        if len(seeds+extra)+len(native)>route_limit and len(matches)==1:
            represented[matches[0]['key']] = represented.get(matches[0]['key'],False) or r['confidence']>=.35
        else:
            selected_seeds.append(r)
    seed_candidates = len(selected_seeds)
    selected_seeds = bounded_supplemental_seeds(selected_seeds, native, fps, route_limit)
    allocation = dict(limit=route_limit, native_anchors=len(native),
                      supplemental_candidates=seed_candidates, supplemental_selected=len(selected_seeds),
                      supplemental_skipped=seed_candidates-len(selected_seeds))
    for r in selected_seeds:
        check()
        history = trace(motion_frames, r['frame'], r['box'], cv2, checkpoint=check)
        if history:
            routes.append((dict(seed=r['frame'], box=r['box'], detector=r['confidence'] >= .35), history))
    # Foreground components only refine an existing animal-proposal crop. They
    # cannot create a new published animal or prove presence on their own.
    for native_index,t in enumerate(native):
        check()
        at = round(t['crop_seconds']*fps)
        mask = (cv2.absdiff(frames[at], background) > 35).astype(np.uint8)*255
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3,3), np.uint8))
        _, _, stats, _ = cv2.connectedComponentsWithStats(mask)
        original = t['review_crop_box']
        previous_count = len(routes)
        for x,y,w,h,pixels in stats[1:]:
            # Reserve one full-body anchor for every remaining native crop.
            # Optional foreground body-part clouds cannot exhaust that budget.
            if len(routes) + len(native) - native_index >= route_limit:
                skipped_auxiliary += 1
                continue
            box = [int(2*x),int(2*y),int(2*(x+w)),int(2*(y+h))]
            if pixels < 60 or coverage(original, box) < .25 or coverage(box, original) < .02:
                continue
            history = trace(motion_frames, at, box, cv2, mask, check)
            if history:
                routes.append((dict(seed=at, box=box, detector=False), history))
        # A point path elsewhere in the frame cannot replace this native
        # animal anchor. Seed each original animal crop independently.
        history = trace(motion_frames, at, original, cv2, checkpoint=check)
        if history:
            routes.append((dict(seed=at, box=original, detector=represented.get(t['key'],False), refinement=True), history))
    # All original observations remain available below. Only optional point
    # traces are budgeted; exclusive joins and all-pairs separation vetoes are
    # unchanged, including observations whose supplemental seed was not traced.
    if not routes:
        # A completed source scan with no motion routes is a valid result,
        # including stationary animals and empty clips. Retain native crops;
        # the controller repeats this scan and may run the bounded detail pass.
        return tracks, dict(no_motion_routes=True,route_count=0,allocation=allocation)
    if len(routes) > route_limit:
        return tracks, dict(abstained='unsupported route count',route_count=len(routes),route_limit=route_limit,allocation=allocation)
    # Extrapolated point boxes can drift onto background during occlusion.
    # A separation veto must use TWO independently observed animals at the
    # same time, never a ghost box propagated from a later detector seed.
    from cat_vector_tracker import sources as native_sources
    observed=[(r['frame'],r['box'])for r in data['proposals']if r['confidence']>=.35]
    observed.extend((at,list(box))for t in native for at,box in native_sources(t,fps))
    for meta,history in routes:
        meta['observed_boxes']={}
        for at,box in observed:
            if at in history and overlap(history[at]['box'],box)>=.5:
                previous=meta['observed_boxes'].get(at)
                if previous is None or overlap(history[at]['box'],box)>overlap(history[at]['box'],previous):meta['observed_boxes'][at]=box
    # Histories and detector flags are immutable during association. Memoize
    # only the pure pairwise veto, never component membership or a decision.
    # The cache exists for this replay only; all pairs still use the same test.
    separation_cache = {}
    def route_separated(a,b):
        key=tuple(sorted((id(a),id(b))))
        if key not in separation_cache:separation_cache[key]=separated(a,b)
        return separation_cache[key]
    parent = list(range(len(routes)))
    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    def union(a, b):
        left,right=root(a),root(b)
        if not can_join(routes,root,left,right,separation=route_separated):
            return False
        parent[right] = left
        return True
    for i in range(len(routes)):
        for j in range(i):
            if mergeable(routes[i], routes[j], fps,separation=route_separated):
                union(j, i)
    # Only one continuation may enter or leave a component. Keep the
    # separation veto even when two short handoffs form a longer path.
    handoffs = set()
    for i, (_, first) in enumerate(routes):
        for j, (_, second) in enumerate(routes):
            left, right = root(i), root(j)
            if left != right and (short_gap(first, second, fps) or occlusion_gap(first, second, fps)):
                handoffs.add((left, right))
    motion_links = []
    for left,right in sorted(handoffs):
        if sum(a==left for a,b in handoffs)!=1 or sum(b==right for a,b in handoffs)!=1:
            continue
        if union(left,right):
            motion_links.append((left,right))
    from route_moving_gaps import inspect as moving_gaps
    moving_gap_links,moving_gap_search=moving_gaps(routes,root,
        lambda a,b:can_join(routes,root,root(a),root(b),separation=route_separated),union,
        fps,color,presence,(frames[0].shape[1]*2,frames[0].shape[0]*2))
    def evidence(t):
        at = round(t['crop_seconds']*fps); values = {}
        for i, (meta, history) in enumerate(routes):
            if meta.get('refinement') and not any(root(j)==root(i) and m['detector']
                                                  for j,(m,_) in enumerate(routes)):
                continue
            n, fraction = support(history, at, t['review_crop_box'])
            if n >= 6:
                values[root(i)] = max(values.get(root(i), 0), n)
        return values
    # Head, flank and tail feature sets can be disjoint parts of one observed
    # body. Unite them only inside a detector-seeded pixel trajectory, while
    # retaining the all-pairs veto for independently separated animals.
    part_links = []
    for t in native:
        at = round(t['crop_seconds']*fps)
        values = evidence(t)
        if len(values)<2:continue
        clouds = {}
        for component in values:
            choices=[]
            for i,(_,h) in enumerate(routes):
                if root(i)!=component or at not in h:continue
                pts=np.asarray(h[at]['points'])
                keep=np.all((pts>=t['review_crop_box'][:2])&(pts<=t['review_crop_box'][2:]),axis=1)
                if keep.sum()>=6:choices.append(pts[keep])
            if choices:clouds[component]=max(choices,key=len)
        for meta,h in routes:
            if not meta['detector'] or at not in h:continue
            body=np.asarray(h[at]['box']);padding=.08*max(body[2]-body[0],body[3]-body[1])
            lo,hi=body[:2]-padding,body[2:]+padding
            if len(clouds)<2 or any(np.mean(np.all((pts>=lo)&(pts<=hi),axis=1))<.8 for pts in clouds.values()):continue
            first=next(iter(clouds))
            for component in list(clouds)[1:]:
                if union(first,component):part_links.append(dict(key=t['key'],frame=at,left=first,right=component))
            break
    def owner(t):
        values=evidence(t)
        ranked = sorted(values.items(), key=lambda v:v[1], reverse=True)
        if not ranked or len(ranked)>1 and ranked[0][1] < 2.5*ranked[1][1]:
            return None
        return ranked[0][0]
    owners = {t['key']: owner(t) for t in native}
    endpoint_links = []
    # Re-identify clear endpoints after a gap using local crop appearance,
    # against competing endpoints. No suggested individual identity is read.
    links = []
    for a in native:
        for b in native:
            if owners[a['key']] is None or owners[b['key']] is None:
                continue
            peers = [p for p in native
                     if p['key'] not in (a['key'],b['key']) and abs(p['crop_seconds']-a['crop_seconds']) <= .25]
            answer=endpoint_evidence(a,b,peers)
            if answer is not None:links.append((a,b,*answer))
    for a,b,score,margin in links:
        if sum(x[0]['key']==a['key'] for x in links)>1 or sum(x[1]['key']==b['key'] for x in links)>1:
            continue
        if union(owners[a['key']], owners[b['key']]):
            endpoint_links.append(dict(left=a['key'],right=b['key'],similarity=score,competitor_margin=margin))
    owners = {k:None if v is None else root(v) for k,v in owners.items()}
    bracket_links = bracketed_fragments(native, owners, evidence)
    owners.update({key: link['component'] for key, link in bracket_links.items()})
    output = [dict(t) for t in tracks]
    added = []
    observed = native + [t for t in tracks if not eligible(t) and t['subject_type'] in ('Cat','Dog','Unknown')
                         and isinstance(t.get('crop_seconds'),(int,float)) and math.isfinite(t['crop_seconds'])
                         and isinstance(t.get('review_crop_box'),(list,tuple)) and len(t['review_crop_box'])==4]
    # A new animal needs repeated detector observations AND independent animal
    # Type evidence. Species remains Unknown until the human reviews it.
    components = {root(i) for i in range(len(routes))}
    shared_recovery_sources = []
    for component in components-set(v for v in owners.values() if v is not None):
        if not any(root(i)==component and m['detector'] for i,(m,_) in enumerate(routes)):
            continue
        # Weak feature support must not turn a second view of an already
        # observed animal into a newly discovered animal/card.
        already_observed = any(
            root(i)==component and round(t['crop_seconds']*fps) in h and
            max(coverage(h[round(t['crop_seconds']*fps)]['box'],t['review_crop_box']),
                coverage(t['review_crop_box'],h[round(t['crop_seconds']*fps)]['box']))>=.7
            for t in observed for i,(_,h) in enumerate(routes))
        if already_observed:
            continue
        observations = []
        for r in proposals:
            if any(root(i)==component and r['frame'] in h and overlap(r['box'],h[r['frame']]['box'])>=.5 for i,(_,h) in enumerate(routes)):
                observations.append(r)
        times = {r['frame'] for r in observations}
        if observations and all(r.get('proposal_source','').startswith('long-gap-')for r in observations):
            continue
        if len(times)<2 or max(times)-min(times)<fps*.4:
            continue
        # A largest view may be shadowed. Retry a bounded set of distinct
        # frames; all ordinary support thresholds and Person vetoes remain.
        selected=recovery_view(observations,color,presence,cv2,check)
        if selected is None:continue
        r,a,b,c,d,jpeg=selected
        key = 'motion-animal:'+str(r['frame'])+':'+str([a,b,c,d])
        if key in owners:
            # One exact source crop cannot be two published observations.
            # Merge point fragments only if all existing separation vetoes pass.
            previous=owners[key]
            merged=previous is not None and union(previous,component)
            shared_recovery_sources.append(dict(key=key,merged=bool(merged)))
            if merged:owners={k:None if v is None else root(v)for k,v in owners.items()}
            continue
        item = dict(key=key,subject_type='Unknown',confidence=r['confidence'],first_seen_seconds=r['frame']/fps,
                    last_seen_seconds=r['frame']/fps,crop_seconds=r['frame']/fps,
                    first_box=[a,b,c,d],box=[a,b,c,d],
                    review_crop_box=[a,b,c,d],crop_jpeg=jpeg.tobytes(),embedding=None,embedding_model=None,
                    quality_score=0.,detector_model='motion-animal-location-v1',views=[])
        output.append(item);owners[key]=component;added.append(key)
        # A cold-start moving-gap bridge has real detector pictures at its
        # ends and in the middle. Retain those observations under one path,
        # so reviewing the animal does not discard its clearer later views.
        if not native:
            bound={digest for link in moving_gap_links if root(link['components'][0])==component
                   for digest in link['source_sha256']}
            seen_times={r['frame']}
            for candidate in sorted(observations,key=lambda v:(v['frame'],-v['confidence'])):
                if candidate['confidence']<.35 or candidate['frame']in seen_times:continue
                image=color.jpeg(candidate['frame'],candidate['box'])
                if image is None or hashlib.sha256(image.tobytes()).hexdigest()not in bound:continue
                x,y,z,w=map(round,candidate['box']);source_key='motion-animal:'+str(candidate['frame'])+':'+str([x,y,z,w])
                if source_key in owners:continue
                seconds=candidate['frame']/fps
                output.append(dict(key=source_key,subject_type='Unknown',confidence=candidate['confidence'],
                    first_seen_seconds=seconds,last_seen_seconds=seconds,crop_seconds=seconds,
                    first_box=[x,y,z,w],box=[x,y,z,w],review_crop_box=[x,y,z,w],crop_jpeg=image.tobytes(),
                    embedding=None,embedding_model=None,quality_score=0.,detector_model='motion-animal-location-v1',views=[]))
                owners[source_key]=component;added.append(source_key);seen_times.add(candidate['frame'])
    from animal_vector_links import refine, groups
    allowed_sources={t['key']for t in native}|set(added)
    route_sources=[t for t in output if t['key']in allowed_sources]
    weak_supported=set()
    for proposal in weak_proposals:
        jpeg=color.jpeg(proposal['frame'],proposal['box'])
        if jpeg is not None and not presence(jpeg.tobytes()).get('person_veto'):weak_supported.add((proposal['frame'],tuple(proposal['box'])))
    velocity_hints={}
    for meta,history in routes:
        at=meta['seed'];stop=min(max(history),at+round(fps*.25))
        if not (meta['detector']or meta.get('refinement'))or stop-at<4 or at not in history or stop not in history:continue
        velocity_hints[(at,tuple(meta['box']))]=((center(history[stop]['box'])-center(history[at]['box']))/((stop-at)/fps)).tolist()
    source_size=(frames[0].shape[1]*2,frames[0].shape[0]*2)
    def endpoint_jpeg(at,box):
        image=color.jpeg(at,box)
        if image is not None:return image
        for t in route_sources:
            views=[dict(seconds=t['crop_seconds'],box=t['review_crop_box'],crop_jpeg=t['crop_jpeg'])]+t.get('views',[])
            for v in views:
                if round(v['seconds']*fps)==at and list(map(round,v.get('box',[])))==list(map(round,box)):
                    return v['crop_jpeg']
        return None
    from route_reservation_reid import resolve as resolve_reservations
    association=groups(data,route_sources,weak_supported=weak_supported,velocity_hints=velocity_hints,source_size=source_size,
                       reservation_resolver=lambda paths,audit:resolve_reservations(paths,audit,fps,endpoint_jpeg,presence,source_size))
    owners, endpoint_reassignments = endpoint_owners(native, owners, fps,source_paths=association[1].get('source_paths',{}))
    owners, vector_links = refine(data, route_sources, owners,association=association)
    owners, component_links = component_handoffs(native, owners, fps)
    from route_source_endpoints import reconcile
    established = [g['keys'] for g in vector_links['groups']]
    established += [[g['left'], g['right']] for g in endpoint_reassignments + component_links]
    owners, source_endpoint_links = reconcile(route_sources, owners, fps, established)
    from route_endpoint_reid import attach as attach_endpoints
    owners,reidentified=attach_endpoints(route_sources,owners,fps,presence)
    from route_fragment_attach import attach as attach_fragments
    owners,fragment_links=attach_fragments(route_sources,owners,fps,presence)
    from route_contained_handoff import attach as attach_contained
    owners,contained_links=attach_contained(route_sources,owners,routes,data)
    fragment_links.extend(contained_links)
    from route_fragment_attach import reconnect_edges
    owners,edge_reentries=reconnect_edges(route_sources,owners,fps,presence,source_size,data)
    from route_body_partition import partition
    source_by_key={t['key']:t for t in route_sources}
    def body_support(t,at,box):
        parent=source_by_key.get(t['key'].split('#view:')[0],t)
        seed=round(parent['crop_seconds']*fps);original=list(map(round,parent['review_crop_box']))
        return any(meta['seed']==seed and list(map(round,meta['box']))==original
                   and support(history,at,box)[0]>=6 for meta,history in routes)
    owners,body_partitions=partition(route_sources,owners,presence,data=dict(proposals=observed_bodies),jpeg_at=color.jpeg,body_support=body_support)
    from route_source_reconcile import reconcile as reconcile_sources
    # Native body observations are excluded from supplemental point seeding,
    # but remain real source evidence for the final body-to-source handoff.
    # Do not make that handoff depend on a later resolved Type or on an
    # accidental second copy of the proposal inventory in a test harness.
    source_data=dict(data,proposals=data['proposals']+observed_bodies)
    owners,source_corrections=reconcile_sources(route_sources,owners,fps,presence,source_data,weak_supported=weak_supported,velocity_hints=velocity_hints)
    from distant_subject_search import reconnect_cohorts
    owners,distant_cohorts=reconnect_cohorts(video,route_sources,owners,data,cv2,check,background=background)
    from route_ambiguous_sources import quarantine
    ambiguous_sources=quarantine(route_sources,owners,association,fps,presence)
    omitted={r['key']for r in ambiguous_sources}
    output=[t for t in output if t['key']not in omitted]
    from route_motion_views import recover as recover_views
    recovered_views,motion_view_audit=recover_views(video,native,owners,routes,frames,background,motion_frames,presence,cv2,fps,check,blocked_sources=omitted)
    for key in omitted:owners.pop(key,None)
    output.extend(recovered_views)
    added.extend(t['key']for t in recovered_views)
    from route_species import resolve as resolve_species
    species_audit=[]
    for component in set(v for v in owners.values() if v is not None):
        members = [t for t in output if owners.get(t['key'])==component]
        if not 1 <= len(members) <= MAX_MEMBERS:
            continue
        species,typing=resolve_species(members,presence,data)
        species_audit.append(dict(component=component,subject_type=species,**typing))
        for t in members:
            t['_motion_original_type']=t['subject_type'];t['subject_type']=species
        if len(members)<2:continue
        keys = sorted(t['key'] for t in members)
        certificate = Certificate(ISSUER, tuple(sorted(signature(t) for t in members)), digest)
        for t in members:
            t['_animal_route_certificate']=certificate;t['_review_link_keys']=keys
    if hashlib.sha256(Path(video).read_bytes()).hexdigest()!=digest:
        return tracks, dict(abstained='video changed')
    return output, dict(video_sha256=digest,routes=len(routes),allocation=allocation,skipped_auxiliary=skipped_auxiliary,reused_native_anchors=sorted(represented),owners=owners,crop_motion=crop_motion,retained_source_crop_bytes=color.bytes,
                        owner_evidence={t['key']:evidence(t) for t in native},source_corrections=source_corrections,distant_cohorts=distant_cohorts,ambiguous_sources=ambiguous_sources,
                        shared_recovery_sources=shared_recovery_sources,
                        motion_views=motion_view_audit,part_links=part_links,endpoint_links=endpoint_links,motion_links=motion_links,moving_gap_links=moving_gap_links,moving_gap_search=moving_gap_search,
                        bracket_links=bracket_links,endpoint_reassignments=endpoint_reassignments,
                        vector_links=vector_links,resolved_reservations=association[1].get('resolved_reservations',[]),component_links=component_links,source_endpoint_links=source_endpoint_links,reidentified=reidentified,fragment_links=fragment_links,edge_reentries=edge_reentries,body_partitions=body_partitions,species=species_audit,added=added)

