"""Bounded orientation search around unexplained compact dark shapes.

Shapes only schedule the ordinary detector. They never supply an animal,
species, identity, or motion observation. Published crops use original pixels.
"""
import math
import os
import time

FLAG='BLINK_ROUTE_ORIENTED_LOCATIONS'


def guides(image,tracks,fps,zones,cv2):
    import numpy as np
    from cat_vector_tracker import sources,coverage
    h,w=image.shape[:2];small=cv2.resize(image,(w//2,h//2),interpolation=cv2.INTER_LINEAR_EXACT)
    gray=cv2.cvtColor(small,cv2.COLOR_BGR2GRAY);hsv=cv2.cvtColor(small,cv2.COLOR_BGR2HSV)
    green=(hsv[:,:,0]>=25)&(hsv[:,:,0]<=95)&(hsv[:,:,1]>=40);items=[]
    for threshold in(40,64,88):
        mask=np.uint8((gray<threshold)&~green)*255
        for track in tracks:
            for at,box in sources(track,fps):
                if at>fps*.75:continue
                a,b,c,d=[round(v/2)for v in box]
                mask[max(0,b-4):min(small.shape[0],d+4),max(0,a-4):min(small.shape[1],c+4)]=0
        mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
        mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
        _,_,stats,centroids=cv2.connectedComponentsWithStats(mask)
        for(x,y,ww,hh,pixels),(cx,cy)in zip(stats[1:],centroids[1:]):
            if not 64<=pixels<=8192 or min(ww,hh)<8 or max(ww,hh)>96 or not .3<=ww/hh<=3:continue
            box=[int(x*2),int(y*2),int((x+ww)*2),int((y+hh)*2)]
            if zones is not None and not zones.allows(box,image.shape):continue
            roi=gray[max(0,y-8):min(small.shape[0],y+hh+8),max(0,x-8):min(small.shape[1],x+ww+8)];inside=gray[y:y+hh,x:x+ww]
            ring=(float(roi.sum())-float(inside.sum()))/max(1,roi.size-inside.size);contrast=ring-float(inside.mean())
            if contrast<20:continue
            items.append(dict(box=box,score=float(contrast*min(1.,pixels/(ww*hh))),center=[float(cx*2),float(cy*2)]))
    selected=[]
    for item in sorted(items,key=lambda r:(-r['score'],r['box'])):
        if any(max(coverage(item['box'],r['box']),coverage(r['box'],item['box']))>=.7 for r in selected):continue
        selected.append(item)
        if len(selected)==4:break
    return selected


def window(centre,size,width,height):
    size=min(size,width,height)
    x=max(0,min(width-size,math.floor((centre[0]-size/2)/64+.5)*64))
    y=max(0,min(height-size,math.floor((centre[1]-size/2)/64+.5)*64))
    return x,y,size


def typed_components(observations,images,presence,cv2,fps,checkpoint=lambda:None):
    """A guide's new detections need positive Type, not merely non-Person.

    Follow original source times until Type is resolved, then stop scoring
    that compact body. An ambiguous fence/shadow cannot become an Unknown
    card merely because its rotated detector proposals repeat.
    """
    from cat_vector_tracker import coverage,center,diagonal
    from route_species import resolve
    import numpy as np
    parent=list(range(len(observations)))
    def root(i):
        while parent[i]!=i:i=parent[i]
        return i
    for i,a in enumerate(observations):
        for j,b in enumerate(observations[:i]):
            if not 0<abs(a['frame']-b['frame'])<=fps*1.25:continue
            if min(coverage(a['box'],b['box']),coverage(b['box'],a['box']))<.5:continue
            if np.linalg.norm(center(a['box'])-center(b['box']))>.3*max(diagonal(a['box']),diagonal(b['box'])):continue
            parent[root(i)]=root(j)
    groups={}
    for i,row in enumerate(observations):groups.setdefault(root(i),[]).append(row)
    accepted=[];audit=[]
    for members in groups.values():
        times={r['frame']for r in members}
        if len(times)<2 or max(times)-min(times)<fps*.4:continue
        for row in sorted(members,key=lambda r:(r['frame'],-r['confidence'])):
            checkpoint();a,b,c,d=map(round,row['box']);ok,encoded=cv2.imencode('.jpg',images[row['frame']][b:d,a:c],[cv2.IMWRITE_JPEG_QUALITY,85])
            if not ok:continue
            item=dict(key='oriented-proposal:'+str(row['frame']),subject_type='Unknown',crop_seconds=row['frame']/fps,review_crop_box=row['box'],crop_jpeg=encoded.tobytes(),views=[])
            kind,_=resolve([item],presence)
            if kind in('Cat','Dog'):
                accepted.extend(members);audit.append(dict(kind=kind,accepted_frame=row['frame'],observations=len(members),scoring_stopped=True));break
    return accepted,audit


def collect(video,tracks,models,data,checkpoint=lambda:None,*,presence=None):
    if os.environ.get(FLAG,'0')!='1':return dict(disabled=True,inference_calls=0,observations=0)
    import numpy as np
    from identity_video_decode import ExactFrameReader
    from portable_video import plan_frames
    from identity_motion_zones import permits
    from cat_vector_tracker import sources,coverage
    from animal_review_routes import overlap
    base=getattr(models,'models',models);cv2=models.cv2;detector=getattr(base,'cat_proposal_detector',None)
    if detector is None:return dict(inference_calls=0,observations=0,abstained='proposal detector unavailable')
    if presence is None:return dict(inference_calls=0,observations=0,abstained='independent Type evidence unavailable')
    reader=ExactFrameReader(video,cv2,checkpoint);started=time.monotonic();calls=0;observations=[];selected=[];images={}
    saved={name:getattr(detector,name)for name in('people','pet_support')if hasattr(detector,name)}
    try:
        fps=data['fps'];count=data['count'];period=max(1,int(fps));indices=sorted({min(count-1,period*i)for i in(1,2,4)}-{0})
        plan_frames(reader,[0,*indices]);image=reader.read(0);h,w=image.shape[:2]
        selected=guides(image,tracks,fps,getattr(models,'motion_zones',None),cv2)
        for at in indices:
            image=reader.read(at);images[at]=image;frame_rows=[]
            for guide in selected:
                for size in(192,384):
                    x,y,size=window(guide['center'],size,w,h);tile=image[y:y+size,x:x+size]
                    for angle in(-90,30):
                        checkpoint()
                        if time.monotonic()-started>90:return dict(inference_calls=calls,observations=0,abstained='orientation location budget')
                        matrix=cv2.getRotationMatrix2D((size/2,size/2),angle,1.);inverse=cv2.invertAffineTransform(matrix)
                        view=cv2.warpAffine(tile,matrix,(size,size),borderMode=cv2.BORDER_REFLECT_101);calls+=1
                        for d in detector.detect(view):
                            if d['subject_type']not in('Cat','Dog')or d['confidence']<.35:continue
                            a,b,c,e=d['box'];points=np.asarray([[a,b,1],[c,b,1],[c,e,1],[a,e,1]])@inverse.T
                            # A reflected border cannot become a body location.
                            if points.min()<-1e-6 or points.max()>size+1e-6:continue
                            box=[float(points[:,0].min()+x),float(points[:,1].min()+y),float(points[:,0].max()+x),float(points[:,1].max()+y)]
                            if min(box[2]-box[0],box[3]-box[1])<16 or not permits(models,box,image.shape):continue
                            if max(box[2]-box[0],box[3]-box[1])<48 and d['confidence']<.55:continue
                            if any(abs(time-at)<=fps*.25 and max(coverage(box,other),coverage(other,box))>=.6 for t in tracks for time,other in sources(t,fps)):continue
                            frame_rows.append(dict(d,box=box,frame=at,proposal_source='oriented-yolo-context'))
            kept=[]
            for row in sorted(frame_rows,key=lambda r:(-r['confidence'],r['box'])):
                if any(overlap(row['box'],r['box'])>.35 or max(coverage(row['box'],r['box']),coverage(r['box'],row['box']))>.7 for r in kept):continue
                kept.append(row)
            observations.extend(kept[:8])
    finally:
        reader.close()
        for name,value in saved.items():setattr(detector,name,value)
    observations,typed=typed_components(observations,images,presence,cv2,data['fps'],checkpoint)
    if len(data['proposals'])+len(observations)>4096:return dict(inference_calls=calls,observations=0,abstained='proposal bound')
    data['proposals'].extend(observations)
    return dict(inference_calls=calls,observations=len(observations),guides=len(selected),typed_components=typed,seconds=time.monotonic()-started,shape_guides_are_not_animal_evidence=True)
