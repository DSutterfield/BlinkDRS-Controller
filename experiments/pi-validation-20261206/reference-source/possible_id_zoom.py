"""One bounded, source-resolution look for a Possible identity."""
import math
import os
from contextlib import contextmanager

PILOT = 'BLINK_POSSIBLE_ID_ZOOM'
MAX_ATTEMPTS = 4


@contextmanager
def open_zoom(path, models, checkpoint=None):
    reader=None
    attempts=0
    def zoom(item):
        nonlocal reader,attempts
        box=item.get('review_crop_box')
        seconds=item.get('crop_seconds')
        if attempts>=MAX_ATTEMPTS or box is None or seconds is None:
            return None
        attempts+=1
        if checkpoint:
            checkpoint()
        from identity_video_decode import ExactFrameReader
        from review_link_pilot import CheckpointAborted, _check
        if reader is None:
            reader=ExactFrameReader(path,models.cv2,lambda: _check(checkpoint))
        fps=reader.capture.get(models.cv2.CAP_PROP_FPS)
        if not math.isfinite(fps) or fps<=0:
            return None
        try:
            frame=reader.read(round(seconds*fps))
        except CheckpointAborted as exc:
            raise exc.original
        except ValueError:
            return None
        return recrop(frame,box,item,models,checkpoint)
    try:
        yield zoom if os.environ.get(PILOT)=='1' else None
    finally:
        if reader is not None:
            reader.close()


def recrop(frame,box,item,models,checkpoint=None):
    if not hasattr(models,'detail_detections'):
        return None
    from crossing_tracker import detail_proposals, fraction
    from identity_motion_zones import permits
    height,width=frame.shape[:2]
    x,y,r,b=map(int,box)
    if min(r-x,b-y)<48:
        return None
    padding=max(12,round(max(r-x,b-y)*.12))
    region=(max(0,x-padding),max(0,y-padding),min(width,r+padding),min(height,b+padding))
    proposals=[]
    for result in detail_proposals(models,frame,region):
        if result['subject_type'] not in ('Cat','Dog') or result['confidence']<.55:
            continue
        a,c,d,e=map(int,result['box'])
        candidate=[max(0,a),max(0,c),min(width,d),min(height,e)]
        if min(candidate[2]-candidate[0],candidate[3]-candidate[1])<48 or not permits(models,candidate,frame.shape):
            continue
        if fraction(box,candidate,'box')>=.55:
            proposals.append((result['subject_type'],candidate))
    if len(proposals)!=1 or proposals[0][0]!=item['subject_type']:
        return None
    a,c,d,e=proposals[0][1]
    if (d-a)*(e-c)>.90*(r-x)*(b-y):
        return None  # Skip an almost identical or looser crop.
    if checkpoint:
        checkpoint()
    vector,model,quality=models.embedding(frame[c:e,a:d],item['subject_type'])
    if vector is None or quality<.2 or model!=item.get('embedding_model'):
        return None
    return dict(item,embedding=vector,embedding_model=model,quality_score=quality)


def reconsider(recommend,conn,item,catalog_id,ranks,zoom,source=None):
    proposal=recommend(conn,item,catalog_id,ranks)
    if not proposal or proposal.get('suggestion_tier')!='possible' or zoom is None:
        return proposal
    replacement=zoom(dict(item, **{k:source[k] for k in ('review_crop_box','crop_seconds') if k in source}) if source else item)
    if replacement is None:
        return proposal
    refined=recommend(conn,replacement,catalog_id,None)
    if (refined and refined.get('suggestion_tier')=='probable'
            and refined['suggested_identity_id']==proposal['suggested_identity_id']):
        return refined
    return proposal
