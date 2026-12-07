"""Reject a narrowly contradicted detector proposal, never a reviewed animal."""
import re
import numpy as np

def rejection(track,models,presence,checkpoint=lambda:None):
    if (track.get('confirmed')or track.get('analysis_excluded')or track.get('identity_id')is not None
            or track.get('subject_type')not in('Cat','Unknown')
            or not re.match(r'^\d+:Cat:',track.get('key',''))):return None
    base=getattr(models,'models',models);detector=getattr(base,'cat_proposal_detector',None)
    from cat_proposals import MODEL_SHA256
    if getattr(detector,'version',None)!='yolo11s-cat-onnx-v1:'+MODEL_SHA256:return None
    views=[];seen=set()
    for view in [dict(track,seconds=track.get('crop_seconds'))]+track.get('views',[]):
        jpeg=view.get('crop_jpeg')
        if not jpeg or jpeg in seen:continue
        seen.add(jpeg);views.append(view)
    if not 2<=len(views)<=3 or max(v['seconds']for v in views)-min(v['seconds']for v in views)<.5:return None
    for view in views:
        checkpoint();answer=presence(view['crop_jpeg']);ranks=answer.get('type_ranks',[])
        if answer.get('quality_score',0)<.2 or len(ranks)!=3 or answer.get('person_veto'):return None
        by={r['subject_type']:r for r in ranks}
        if not all(k in by for k in('Cat','Dog','Person')):return None
        top=ranks[0];support=top['independent_similarities']
        # Any strongly supported animal protects the proposal, including a Dog
        # which the location detector happened to call Cat.
        if (top['subject_type']in('Cat','Dog')and top['score']>=.75 and
                top['score']-ranks[1]['score']>=.3 and len(support)>=2 and support[1]>=.55):return None
        if not (top['subject_type']=='Dog'and top['score']>=.5 and
                by['Cat']['score']<.45 and top['score']-by['Cat']['score']>=.15):return None
    saved_people=getattr(detector,'people',None)
    try:
        for view in views:
            checkpoint();crop=models.cv2.imdecode(np.frombuffer(view['crop_jpeg'],np.uint8),1)
            if crop is None or min(crop.shape[:2])<48 or max(crop.shape[:2])>1024:return None
            # Existing original review JPEGs only: no expanded/enhanced crop,
            # identity matching, zoom module, learned label, or trajectory join.
            if detector.detect(crop):return None
        return dict(key=track['key'],reason='Cat proposal contradicted in multiple original views; no crop-local Cat/Dog detection',
                    checked_views=len(views),detector_model=detector.version)
    finally:
        if saved_people is not None:detector.people=saved_people
