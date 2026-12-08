"""Recover review pictures along an existing animal's verified point path.

This cannot discover an animal or create a review card. Low-detail pictures
are retained for display without supplying identity features.
"""
import numpy as np
VERSION="1.0.1"
UPDATED="2026-12-08"


def recover(video,native,owners,routes,frames,background,motion_frames,presence,cv2,fps,checkpoint,blocked_sources=()):
    from route_motion_points import trace,support
    from cat_vector_tracker import diagonal,center
    from identity_video_decode import ExactFrameReader
    output=[];audit=[];completed=set();histories={};attempts=0
    for t in native:
        at=round(t['crop_seconds']*fps)
        found=[h for meta,h in routes if meta.get('refinement') and meta['seed']==at
               and list(meta['box'])==list(t['review_crop_box'])]
        if found:histories[t['key']]=found[0]
    reader=None
    def source_image(seed):
        nonlocal reader
        if reader is None:reader=ExactFrameReader(video,cv2,checkpoint)
        return reader.read(seed)
    try:
        for t in native:
            if t['key']in blocked_sources:continue
            component=owners.get(t['key']);history=histories.get(t['key'])
            if (component is None or component in completed or not history or
                    t['subject_type']not in ('Cat','Dog') or
                    sum(v==component for v in owners.values())>=16):continue
            first=min(history);at=round(t['crop_seconds']*fps)
            if first<fps*.5:continue
            lo=max(0,first-round(fps*2));step=max(1,round(fps*.4))
            for seed in range(lo,first,step):
                checkpoint()
                if attempts>=24 or len(getattr(presence,'evidence',{}))>=256:return output,audit
                attempts+=1
                mask=(cv2.absdiff(frames[seed],background)>30).astype(np.uint8)*255
                mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
                _,_,stats,_=cv2.connectedComponentsWithStats(mask)
                candidates=[]
                for x,y,w,h,pixels in stats[1:]:
                    box=[int(x*2),int(y*2),int((x+w)*2),int((y+h)*2)]
                    if pixels<80 or min(w,h)<8:continue
                    reach=2*diagonal(t['review_crop_box'])*(1+(first-seed)/fps)
                    if np.linalg.norm(center(box)-center(history[first]['box']))>reach:continue
                    candidates.append((int(pixels),box))
                candidates=sorted(candidates,reverse=True)[:4]
                boxes=[b for _,b in candidates]
                if not boxes:continue
                # Parts may be combined only in a bounded footprint. Their
                # surviving forward points must reach this same animal below.
                if any(np.linalg.norm(center(a)-center(b))>1.5*diagonal(t['review_crop_box'])
                       for a in boxes for b in boxes):continue
                box=[min(b[0]for b in boxes),min(b[1]for b in boxes),max(b[2]for b in boxes),max(b[3]for b in boxes)]
                area=lambda b:(b[2]-b[0])*(b[3]-b[1])
                if area(box)>4*area(t['review_crop_box']):continue
                points=trace(motion_frames,seed,box,cv2,mask,checkpoint)
                if support(points,at,t['review_crop_box'])[0]<6:continue
                if np.linalg.norm(center(points[at]['box'])-center(box))<.2*diagonal(t['review_crop_box']):continue
                hits=[i for i in set(points)&set(history)if support(points,i,history[i]['box'])[0]>=6]
                if len(hits)<3 or max(hits)-min(hits)<fps*.4:continue
                # A cloud reaching another observed body is ambiguous. Never
                # allow a review picture to bridge two existing owners.
                competing=False
                for other in native:
                    if owners.get(other['key'])in(None,component)and other['key']not in blocked_sources:continue
                    other_at=round(other['crop_seconds']*fps)
                    n,_=support(points,other_at,other['review_crop_box'])
                    if n>=3:competing=True;break
                if competing:continue
                load=getattr(checkpoint,'source_load',lambda read:read())
                image=load(lambda:source_image(seed));h,w=image.shape[:2]
                a,b,c,d=box;dx=(c-a)*.35;dy=(d-b)*.5
                crop_box=[max(0,round(a-dx)),max(0,round(b-dy)),min(w,round(c+dx)),min(h,round(d+dy))]
                if area(crop_box)>4*area(t['review_crop_box']):continue
                a,b,c,d=crop_box
                if min(c-a,d-b)<48:continue
                ok,jpeg=cv2.imencode('.jpg',image[b:d,a:c],[cv2.IMWRITE_JPEG_QUALITY,85])
                if not ok:continue
                raw=jpeg.tobytes();answer=presence(raw)
                if answer.get('person_veto'):continue
                key='motion-path-view:'+str(seed)+':'+str(crop_box)
                output.append(dict(key=key,subject_type=t['subject_type'],confidence=t['confidence'],
                    first_seen_seconds=seed/fps,last_seen_seconds=seed/fps,crop_seconds=seed/fps,
                    first_box=crop_box,box=crop_box,review_crop_box=crop_box,crop_jpeg=raw,
                    embedding=None,embedding_model=None,quality_score=0.,detector_model='motion-animal-location-v1',views=[]))
                owners[key]=component;completed.add(component)
                audit.append(dict(key=key,source=t['key'],source_frame=at,shared_frames=sorted(hits),
                                  identity_features=False,method='source point continuation'))
                break
    finally:
        if reader is not None:reader.close()
    return output,audit
