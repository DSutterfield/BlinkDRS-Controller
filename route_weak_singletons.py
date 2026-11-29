"""Require corroboration for tiny, weak, unchanged single-frame animals."""


def screen(tracks,data,background):
    if background is None:return tracks,[]
    from cat_vector_tracker import coverage
    fps=data['fps'];kept=[];audit=[]
    for t in tracks:
        box=t.get('review_crop_box')
        protected=(t.get('confirmed')or t.get('identity_id')is not None or t.get('analysis_excluded')or
                   t.get('subject_type')not in('Cat','Dog')or not box or t.get('confidence',1)>=.55 or
                   max(box[2]-box[0],box[3]-box[1])>=48 or
                   t['first_seen_seconds']!=t['last_seen_seconds']or
                   any(abs(v['seconds']-t['crop_seconds'])>=.2 for v in t.get('views',[])))
        if protected:kept.append(t);continue
        at=round(t['crop_seconds']*fps)
        if at not in background.frames:kept.append(t);continue
        stats=background.stats(background.frames[at],box)
        if stats['fraction']>=.01:kept.append(t);continue
        independent=any(p['subject_type']in('Cat','Dog')and p['confidence']>=.35 and
                        (abs(p['frame']-at)>=fps*.2 or p.get('detector_model')!=t.get('detector_model'))and
                        min(coverage(box,p['box']),coverage(p['box'],box))>=.4 for p in data['proposals'])
        if independent:kept.append(t);continue
        audit.append(dict(key=t['key'],reason='tiny weak unchanged singleton; no independent animal box',**stats))
    return kept,audit
