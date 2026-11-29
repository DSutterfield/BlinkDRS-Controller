"""Weak foreground locations between existing native animal endpoints.

These locations cannot birth an animal or supply identity evidence. The regular
joint tracker must still connect the real source crops and reject competition.
"""
from pathlib import Path
import time
import numpy as np


def plans(tracks,data,presence):
    from animal_review_routes import eligible
    from animal_vector_links import groups
    from cat_vector_tracker import center,diagonal
    native=[t for t in tracks if eligible(t)and not presence(t['crop_jpeg'])['person_veto']]
    if not 2<=len(native)<=16:return []
    complete,_=groups(data,native);pairs=[]
    established={key for group in complete for key in group['keys']}
    for first in native:
        for second in native:
            elapsed=second['crop_seconds']-first['crop_seconds']
            if not 3.25<elapsed<=8 or second['first_seen_seconds']<=first['last_seen_seconds']:continue
            # Recovery of two isolated source fragments must not disturb an
            # already established path or unite two established individuals.
            if first['key']in established or second['key']in established:continue
            sizes=[np.asarray(t['review_crop_box'][2:])-t['review_crop_box'][:2]for t in(first,second)]
            if any(min(size)<48 for size in sizes)or not .5<=np.prod(sizes[0])/max(1,np.prod(sizes[1]))<=2:continue
            distance=np.linalg.norm(center(first['review_crop_box'])-center(second['review_crop_box']))
            scale=max(diagonal(first['review_crop_box']),diagonal(second['review_crop_box']))
            if not .75*scale<distance<=3*elapsed*scale:continue
            pairs.append((elapsed,first['key'],second['key'],first,second))
    return [(a,b)for _,_,_,a,b in sorted(pairs,key=lambda p:p[:3])[:2]]


def foreground_histogram(frame,box,cv2):
    a,b,c,d=map(round,box);h,w=frame.shape[:2];x=max(0,a-32);y=max(0,b-32)
    view=frame[y:min(h,d+32),x:min(w,c+32)]
    if min(c-a,d-b)<16 or a<=x or b<=y or c>=x+view.shape[1] or d>=y+view.shape[0]:return None
    mask=np.zeros(view.shape[:2],np.uint8);bg=np.zeros((1,65),np.float64);fg=bg.copy()
    cv2.grabCut(view,mask,(a-x,b-y,c-a,d-b),bg,fg,3,cv2.GC_INIT_WITH_RECT)
    mask=np.uint8((mask==1)|(mask==3))*255
    if np.count_nonzero(mask)<48:return None
    hsv=cv2.cvtColor(view,cv2.COLOR_BGR2HSV)
    hist=cv2.calcHist([hsv],[0,1,2],mask,[8,8,16],[0,180,0,256,0,256])
    cv2.normalize(hist,hist,0,255,cv2.NORM_MINMAX)
    return hist


def collect(video,tracks,models,presence,data,checkpoint=lambda:None):
    from identity_video_decode import ExactFrameReader
    from identity_motion_zones import permits
    pairs=plans(tracks,data,presence)
    if not pairs:return dict(frames=0,observations=0)
    cv2=models.cv2;fps=data['fps'];started=time.monotonic();observations=[];frames=0
    reader=ExactFrameReader(video,cv2,checkpoint)
    try:
        from portable_video import plan_frames
        selected=set()
        for first,second in pairs:
            start,stop=round(first['crop_seconds']*fps),round(second['crop_seconds']*fps)
            selected.update(range(start,stop+1,max(1,round(fps*.5))));selected.update((start,stop))
        plan_frames(reader,sorted(selected))
        for first,second in pairs:
            checkpoint()
            start,stop=round(first['crop_seconds']*fps),round(second['crop_seconds']*fps)
            initial=reader.read(start);final=reader.read(stop);h,w=initial.shape[:2]
            left=np.asarray(first['review_crop_box']);right=np.asarray(second['review_crop_box'])
            if any(box[0]<=.04*w or box[1]<=.04*h or box[2]>=.96*w or box[3]>=.96*h for box in(left,right)):continue
            hist=[foreground_histogram(frame,box,cv2)for frame,box in((initial,left),(final,right))]
            if any(item is None for item in hist):continue
            scale=max(np.linalg.norm(left[2:]-left[:2]),np.linalg.norm(right[2:]-right[:2]))
            lo=np.maximum(0,np.minimum(left[:2],right[:2])-int(scale)).astype(int)
            hi=np.minimum((w,h),np.maximum(left[2:],right[2:])+int(scale)).astype(int)
            x,y=lo;xx,yy=hi;background=initial[y:yy,x:xx]
            indices=range(start,stop+1,max(1,round(fps*.5)))
            for at in indices:
                checkpoint()
                if time.monotonic()-started>45:return dict(frames=frames,observations=0,abstained='occlusion location budget')
                image=reader.read(at);frames+=1;roi=image[y:yy,x:xx];hsv=cv2.cvtColor(roi,cv2.COLOR_BGR2HSV)
                # Explicit multidimensional lookup avoids OpenCV builds that
                # silently back-project a 3-D histogram as a 2-D histogram.
                quantized=hsv.astype(np.int32)
                indices=(quantized[:,:,0]*8//180,quantized[:,:,1]*8//256,quantized[:,:,2]*16//256)
                masks=[item[indices]for item in hist]
                mask=np.uint8(((masks[0]>10)|(masks[1]>10))&(cv2.absdiff(roi,background).max(axis=2)>25))*255
                mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((3,3),np.uint8));mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))
                _,_,stats,_=cv2.connectedComponentsWithStats(mask)
                fraction=(at-start)/max(1,stop-start);centre=(1-fraction)*(left[:2]+left[2:])/2+fraction*(right[:2]+right[2:])/2
                candidates=[]
                for a,b,ww,hh,pixels in stats[1:]:
                    box=[int(a+x),int(b+y),int(a+x+ww),int(b+y+hh)]
                    if pixels<48 or min(ww,hh)<12 or ww*hh>3*max(np.prod(left[2:]-left[:2]),np.prod(right[2:]-right[:2])):continue
                    if np.linalg.norm((np.asarray(box[:2])+box[2:])/2-centre)>1.75*scale or not permits(models,box,image.shape):continue
                    candidates.append((int(ww*hh),dict(frame=at,box=box,confidence=min(.34,float(pixels)/max(1,int(ww*hh))),subject_type=first['subject_type']if first['subject_type']in('Cat','Dog')else'Cat',detector_model='motion-foreground-location-v1',proposal_source='occlusion-foreground')))
                observations.extend(r for _,r in sorted(candidates,key=lambda p:(-p[0],p[1]['box']))[:2])
                if len(observations)>=32:break
            if len(observations)>=32:break
    finally:reader.close()
    observations=observations[:32]
    if len(data['proposals'])+len(observations)>4096:return dict(frames=frames,observations=0,abstained='proposal limit')
    data['proposals'].extend(observations)
    return dict(frames=frames,observations=len(observations),seconds=time.monotonic()-started,weak_locations_only=True)
