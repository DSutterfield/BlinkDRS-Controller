"""Private detector search scheduled by dense temporal motion on source pixels.

This is separate from Possible-ID zoom and presence-only recovery. Motion never
creates a crop: each returned detail is a real hash-pinned neural detection.
"""
import math,time


def background_for(video,count,fps,cv2,checkpoint=lambda:None):
    import numpy as np
    from identity_video_decode import ExactFrameReader
    from portable_video import plan_frames
    from distant_subject_search import source_schedule
    indices,_=source_schedule(count,fps);reader=ExactFrameReader(video,cv2,checkpoint);small=[]
    try:
        plan_frames(reader,indices)
        for at in indices:
            checkpoint();im=reader.read(at);small.append(cv2.resize(im,(im.shape[1]//2,im.shape[0]//2),interpolation=cv2.INTER_LINEAR_EXACT))
    finally:reader.close()
    return np.median(np.stack(small),axis=0).astype(np.uint8)


def validate_refinements(video,candidates,data,cv2,checkpoint=lambda:None):
    """Rebuild the foreground footprint on the controller before publication."""
    from cat_proposals import MODEL_SHA256
    from distant_subject_search import components,body_box
    from identity_video_decode import ExactFrameReader
    from portable_video import plan_frames
    sources=[c for c in candidates if c['detector_model']=='yolo11s-cat-onnx-v1:'+MODEL_SHA256]
    if not sources:return
    background=background_for(video,data['count'],data['fps'],cv2,checkpoint);reader=ExactFrameReader(video,cv2,checkpoint)
    by_frame={}
    for c in sources:by_frame.setdefault(round(c['crop_seconds']*data['fps']),[]).append(c)
    try:
        plan_frames(reader,sorted(by_frame))
        for at,rows in sorted(by_frame.items()):
            checkpoint();im=reader.read(at);guides=components(im,background,cv2)
            for c in rows:
                expected=body_box(dict(box=c['box']),guides)or c['box']
                if expected!=c['review_crop_box'] or c['first_box']!=c['box']:raise ValueError('Motion detail foreground/source bounds mismatch')
    finally:reader.close()


def near_event(box,event):
    """A changed paw/tail may lie just outside a neural torso footprint."""
    x,y=event['center'];a,b,c,d=box;distance=math.hypot(max(a-x,0,x-c),max(b-y,0,y-d))
    return distance<=max(4.,math.hypot(c-a,d-b)*.25)


def events(gray,fps,zones,shape,cv2):
    import numpy as np
    lag=max(1,round(fps*.3));kernel=np.ones((2,2),np.uint8);rows=[]
    for at in range(lag,len(gray)-lag):
        median=np.median(np.stack((gray[at-lag],gray[at],gray[at+lag])),axis=0).astype(np.uint8);diff=cv2.absdiff(gray[at],median);mask=np.uint8(diff>=16)*255;mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,kernel);mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,kernel)
        _,labels,stats,centers=cv2.connectedComponentsWithStats(mask)
        for label,((x,y,w,h,pixels),(cx,cy))in enumerate(zip(stats[1:],centers[1:]),1):
            if pixels<6 or pixels>4000 or min(w,h)<2 or max(w,h)>100 or not .15<=w/h<=6:continue
            box=[int(x*3),int(y*3),int((x+w)*3),int((y+h)*3)]
            if zones is not None and not zones.allows(box,shape):continue
            rows.append(dict(frame=at,box=box,center=[float(cx*3),float(cy*3)],score=float(pixels*np.mean(diff[labels==label])*(pixels/(w*h))**.5)))
    selected=[]
    for r in sorted(rows,key=lambda r:(-r['score'],r['frame'],r['box'])):
        if any(abs(r['frame']-q['frame'])<fps*.4 and math.dist(r['center'],q['center'])<100 for q in selected):continue
        if sum(math.dist(r['center'],q['center'])<80 for q in selected)>=3:continue
        selected.append(r)
        if len(selected)==24:break
    return selected


def collect(video,base,detail,checkpoint=lambda:None):
    import numpy as np
    from identity_video_decode import ExactFrameReader
    from portable_video import plan_frames,preview
    from distant_subject_search import unique,intersection,area
    cv2=base.cv2;zones=getattr(base,'motion_zones',None);reader=ExactFrameReader(video,cv2,checkpoint);gray=[];started=time.monotonic()
    try:
        fps=reader.capture.get(cv2.CAP_PROP_FPS);count=int(reader.capture.get(cv2.CAP_PROP_FRAME_COUNT));plan_frames(reader,list(range(count)))
        for at in range(count):
            checkpoint();im=reader.read(at);h,w=im.shape[:2];gray.append(cv2.resize(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),(w//3,h//3),interpolation=cv2.INTER_LINEAR_EXACT))
    finally:reader.close()
    selected=events(gray,fps,zones,im.shape,cv2);del gray
    reader=ExactFrameReader(video,cv2,checkpoint);saved=[];calls=0
    try:
        indices=sorted({r['frame']for r in selected});plan_frames(reader,indices)
        for at in indices:
            image=reader.read(at);found=[]
            for event in (r for r in selected if r['frame']==at):
                for size in (80,128,256):
                    size=min(size,w,h)
                    for dx,dy in ((0,0),(-8,0),(8,0),(0,-8),(0,8)):
                        checkpoint()
                        if time.monotonic()-started>900:raise TimeoutError('Motion detail detector search incomplete')
                        x=max(0,min(w-size,round(event['center'][0]+dx-size/2)));y=max(0,min(h-size,round(event['center'][1]+dy-size/2)))
                        calls+=1
                        for d in detail.detect(image,[x,y,x+size,y+size]):
                            # Motion can expose only a paw/tail outside the
                            # detector's torso box. It schedules this view;
                            # original-frame body continuity decides admission.
                            if not near_event(d['box'],event):continue
                            if zones is not None and not zones.allows(d['box'],image.shape):continue
                            found.append(d)
            for d in unique(found):
                a,b,c,e=map(round,d['box']);box=[max(0,a),max(0,b),min(w,c),min(h,e)];a,b,c,e=box
                if min(c-a,e-b)<16:continue
                ok,jpeg=cv2.imencode('.jpg',preview(cv2,image[b:e,a:c]),[cv2.IMWRITE_JPEG_QUALITY,85])
                if not ok:raise ValueError('Motion detail source JPEG failed')
                # Embed the actual canonical JPEG, not a neighboring view.
                crop=cv2.imdecode(np.frombuffer(jpeg.tobytes(),np.uint8),1);v,m,q=base.animal_type_embedding(crop)
                saved.append(dict(key=f'motion-detail:{at}:{a}:{b}:{c}:{e}',subject_type=d['subject_type'],confidence=d['confidence'],first_seen_seconds=at/fps,last_seen_seconds=at/fps,crop_seconds=at/fps,box=box,first_box=box,review_crop_box=box,crop_jpeg=jpeg.tobytes(),embedding=v,embedding_model=m,quality_score=q,detector_model=detail.version,views=[]))
                if len(saved)>64:raise ValueError('Too many motion detail source candidates')
    finally:reader.close()
    # Ordinary sparse body evidence is tried first. The second NN retains its
    # existing .10 proposal floor and original class scores; source motion and
    # a separately accepted Type endpoint are still necessary to make a card.
    from subject_type_check import resolve_animal_type
    from motion_detail_paths import recover
    for c in saved:c['resolved_type']=resolve_animal_type(getattr(base,'type_references',[]),c['subject_type'],c['embedding'],c['embedding_model'])
    groups,_=recover(video,[],saved,fps,checkpoint)
    yolo_calls=0
    if not groups:
        extra,yolo_calls=collect_yolo(video,base,selected,count,fps,checkpoint);saved.extend(extra)
        if len(saved)>64:raise ValueError('Too many combined motion detail source candidates')
    base._motion_detail_search_audit=dict(seconds=time.monotonic()-started,inference_calls=calls,yolo_calls=yolo_calls,events=len(selected),detector_sources=len(saved))
    return saved


def collect_yolo(video,base,selected,count,fps,checkpoint=lambda:None):
    import numpy as np
    from cat_proposals import CatProposalDetector,MODEL_FILE
    from pathlib import Path
    from identity_video_decode import ExactFrameReader
    from portable_video import plan_frames,preview
    from distant_subject_search import unique,components,body_box
    cv2=base.cv2;zones=getattr(base,'motion_zones',None);detector=getattr(base,'cat_proposal_detector',None)
    if detector is None:detector=CatProposalDetector(cv2,Path(__file__).parent/'ai-models'/MODEL_FILE);base.cat_proposal_detector=detector
    background=background_for(video,count,fps,cv2,checkpoint);reader=ExactFrameReader(video,cv2,checkpoint);saved=[];calls=0;started=time.monotonic()
    indices=sorted({r['frame']for r in selected})
    try:
        plan_frames(reader,indices)
        for at in indices:
            image=reader.read(at);h,w=image.shape[:2];found=[]
            for event in (r for r in selected if r['frame']==at):
                for size in (96,128,160,192,256,320):
                    size=min(size,w,h);x=max(0,min(w-size,round(event['center'][0]-size/2)));y=max(0,min(h-size,round(event['center'][1]-size/2)));tile=image[y:y+size,x:x+size]
                    for angle in (0,-30,30):
                        checkpoint()
                        if time.monotonic()-started>900:raise TimeoutError('Motion detail second detector search incomplete')
                        matrix=cv2.getRotationMatrix2D((size/2,size/2),angle,1.);inverse=cv2.invertAffineTransform(matrix);view=tile if not angle else cv2.warpAffine(tile,matrix,(size,size),borderMode=cv2.BORDER_CONSTANT);calls+=1
                        for d in detector.detect(view):
                            a,b,c,e=d['box'];points=np.asarray([[a,b,1],[c,b,1],[c,e,1],[a,e,1]])@inverse.T
                            box=[max(0,float(points[:,0].min()+x)),max(0,float(points[:,1].min()+y)),min(w,float(points[:,0].max()+x)),min(h,float(points[:,1].max()+y))]
                            # A clipped local view can still contain a real
                            # animal. Source pixels/foreground are checked;
                            # never pad a review crop with invented pixels.
                            if min(box[2]-box[0],box[3]-box[1])<16 or not near_event(box,event):continue
                            if zones is not None and not zones.allows(box,image.shape):continue
                            found.append(dict(d,box=box))
            guides=components(image,background,cv2);seen=set()
            for d in unique(found):
                a,b,c,e=map(round,d['box']);bound=[a,b,c,e];box=body_box(dict(d,box=bound),guides)or bound;a,b,c,e=box
                if zones is not None and not zones.allows(box,image.shape):continue
                key=f'motion-detail:yolo:{at}:{a}:{b}:{c}:{e}'
                if key in seen:continue
                seen.add(key);ok,jpeg=cv2.imencode('.jpg',preview(cv2,image[b:e,a:c]),[cv2.IMWRITE_JPEG_QUALITY,85])
                if not ok:raise ValueError('Motion second detector source JPEG failed')
                crop=cv2.imdecode(np.frombuffer(jpeg.tobytes(),np.uint8),1);v,m,q=base.animal_type_embedding(crop)
                saved.append(dict(key=key,subject_type=d['subject_type'],confidence=d['confidence'],first_seen_seconds=at/fps,last_seen_seconds=at/fps,crop_seconds=at/fps,box=bound,first_box=bound,review_crop_box=box,crop_jpeg=jpeg.tobytes(),embedding=v,embedding_model=m,quality_score=q,detector_model=detector.version,views=[]))
    finally:reader.close()
    return saved,calls
