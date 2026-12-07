"""Opt-in detector-guided discovery on original pixels in otherwise empty clips.

Motion schedules the NN only. A moving component cannot create an animal.
This is independent of Possible-ID zoom, shadow adjustment, and presence-only
recovery. No clip, camera, subject name, supplied box or endpoint is encoded.
"""
import math
import os
import time

FLAG='BLINK_DISTANT_SUBJECT_SEARCH'
SOURCE='distant-yolo-motion-v1'
BODY='distant-body-yolo-v1'
TYPE_PIXELS=32*32


def area(b):return max(0,b[2]-b[0])*max(0,b[3]-b[1])


def intersection(a,b):return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))


def components(image,background,cv2):
    import numpy as np
    s=cv2.resize(image,(image.shape[1]//2,image.shape[0]//2),interpolation=cv2.INTER_LINEAR_EXACT)
    diff=np.max(cv2.absdiff(s,background),axis=2);mask=np.uint8(diff>=28)*255
    mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((2,2),np.uint8))
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((4,4),np.uint8))
    _,labels,stats,centers=cv2.connectedComponentsWithStats(mask);hsv=cv2.cvtColor(s,cv2.COLOR_BGR2HSV);items=[]
    for i,((x,y,w,h,pixels),(cx,cy))in enumerate(zip(stats[1:],centers[1:]),1):
        if pixels<24 or pixels>12000 or min(w,h)<4 or max(w,h)>192 or not .2<=w/h<=5:continue
        box=[int(x*2),int(y*2),int((x+w)*2),int((y+h)*2)];value=float(np.mean(diff[labels==i]))
        v=hsv[max(0,y-32):min(s.shape[0],y+h+32),max(0,x-32):min(s.shape[1],x+w+32)]
        sky=float(np.mean((v[:,:,0]>=85)&(v[:,:,0]<=130)&(v[:,:,1]>=20)&(v[:,:,2]>=120)))
        items.append(dict(box=box,center=[float(cx*2),float(cy*2)],pixels=int(pixels*4),score=value*pixels/(w*h)*max(.05,1-2*sky)))
    return sorted(items,key=lambda g:(-g['score'],g['box']))


def body_box(proposal,items):
    b=proposal['box'];candidates=[]
    for g in items:
        c=g['box'];hit=intersection(b,c)
        if area(c)>4*area(b) or hit/min(area(b),area(c))<.25:continue
        if area(b)<TYPE_PIXELS:
            # In a distant body the changing foreground may be just a face
            # or leg. The NN's body box remains the review/source footprint.
            c=list(map(round,b))
        if min(c[2]-c[0],c[3]-c[1])<16:
            # Motion may reveal only a thin body part. Keep the independently
            # detected original box instead of discarding that real source.
            c=list(map(round,b))
            if min(c[2]-c[0],c[3]-c[1])<16:continue
        candidates.append((hit,tuple(c)))
    return list(max(candidates)[1])if candidates else None


def unique(rows):
    from identity_worker import overlap
    keep=[]
    for d in sorted(rows,key=lambda d:(-d['confidence'],d['box'])):
        if not any(d['subject_type']==r['subject_type']and(overlap(d['box'],r['box'])>.4 or intersection(d['box'],r['box'])/min(area(d['box']),area(r['box']))>.8)for r in keep):keep.append(d)
    return keep


def groups(rows,fps):
    from identity_worker import overlap
    parent=list(range(len(rows)))
    def root(i):
        while parent[i]!=i:i=parent[i]
        return i
    def separated(a,b):return a['frame']==b['frame']and intersection(a['body'],b['body'])/min(area(a['body']),area(b['body']))<.05
    for i,a in enumerate(rows):
        for j,b in enumerate(rows[:i]):
            if not 0<abs(a['frame']-b['frame'])<=fps*.8 or overlap(a['body'],b['body'])<.15:continue
            left,right=root(i),root(j)
            if left==right:continue
            aa=[r for k,r in enumerate(rows)if root(k)==left];bb=[r for k,r in enumerate(rows)if root(k)==right]
            if any(separated(x,y)for x in aa for y in bb):continue
            parent[right]=left
    out={}
    for i,r in enumerate(rows):out.setdefault(root(i),[]).append(r)
    return list(out.values())


def tiny_detector_kind(rows,fps):
    # A high focus score is not enough to trust a learned Type correction on
    # fewer than 32x32 body pixels. Preserve a repeated dedicated NN claim;
    # do not fabricate a score or let these tiny photos teach a named ID.
    if not rows or any(area(r['body'])>=TYPE_PIXELS for r in rows):return None
    kinds={r['subject_type']for r in rows if r['confidence']>=.35}
    if len(kinds)!=1:return None
    selected={r['frame']:r for r in sorted(rows,key=lambda r:r['confidence'])if r['confidence']>=.35}
    if len(selected)<3 or max(selected)-min(selected)<fps*.4 or max(r['confidence']for r in selected.values())<.55:return None
    return next(iter(kinds))


def source_schedule(count,fps):
    from identity_worker import sampled_frame_indices
    indices,_=sampled_frame_indices(count)
    required=sorted({max(0,min(count-1,at+round(fps*delta)))for at in indices for delta in(-.5,-.25,0,.25,.5)})
    return indices,required


def local_people(base,tile):
    # Apply motion zones after mapping to the full source frame, never as a
    # second incorrectly scaled zone mask on a local detector view.
    missing=object();policy=getattr(base,'motion_zones',missing)
    try:
        base.motion_zones=None
        return[d for d in base.detect(tile)if d['subject_type']=='Person'and d['confidence']>=.85]
    finally:
        if policy is missing:base.__dict__.pop('motion_zones',None)
        else:base.motion_zones=policy


def carry_regions(previous,w,h):
    """Recheck recent substantial foreground where a new mask may lose it.

    This supplies detector views only, never observations or Type evidence.
    """
    regions=[];size=min(320,w,h)
    for g in previous:
        a,b,c,d=g['box']
        if area(g['box'])<2000 or d-b<48 or not .2<=(c-a)/(d-b)<=1.5:continue
        x=max(0,min(w-size,round(g['center'][0]-size/2)));y=max(0,min(h-size,round(g['center'][1]-size/2)));r=[x,y,x+size,y+size]
        if r not in regions:regions.append(r)
        if len(regions)==2:break
    return regions


def substantial_guide(g):
    a,b,c,d=g['box']
    return g['pixels']>=128 and min(c-a,d-b)>=12 and max(c-a,d-b)>=24


def source_flow(first,second,box,target,cv2,source_mask=None,target_mask=None):
    """Full-resolution forward/backward point support between real NN bodies."""
    import numpy as np
    a=cv2.cvtColor(first,cv2.COLOR_BGR2GRAY);b=cv2.cvtColor(second,cv2.COLOR_BGR2GRAY)
    mask=np.zeros(a.shape,np.uint8);x,y,z,t=map(round,box);mask[y:t,x:z]=255
    if source_mask is not None:mask&=source_mask
    points=cv2.goodFeaturesToTrack(a,maxCorners=40,qualityLevel=.01,minDistance=2,mask=mask,blockSize=3)
    if points is None or len(points)<4:return None
    moved,ok,error=cv2.calcOpticalFlowPyrLK(a,b,points,None,winSize=(21,21),maxLevel=3)
    if moved is None:return None
    returned,back,back_error=cv2.calcOpticalFlowPyrLK(b,a,moved,None,winSize=(21,21),maxLevel=3)
    if returned is None:return None
    p=moved.reshape(-1,2);fb=np.linalg.norm(returned.reshape(-1,2)-points.reshape(-1,2),axis=1)
    valid=(ok.reshape(-1)>0)&(back.reshape(-1)>0)&(fb<=.75)&(error.reshape(-1)<=25)
    valid&=(p[:,0]>=target[0])&(p[:,0]<target[2])&(p[:,1]>=target[1])&(p[:,1]<target[3])
    if target_mask is not None:
        xy=np.rint(p).astype(int);inside=(xy[:,0]>=0)&(xy[:,0]<b.shape[1])&(xy[:,1]>=0)&(xy[:,1]<b.shape[0]);foreground=np.zeros(len(p),bool);foreground[inside]=target_mask[xy[inside,1],xy[inside,0]]>0;valid&=foreground
    n=int(valid.sum())
    if n<4 or n/len(points)<.5:return None
    return dict(points=n,total=len(points),median_forward_back_error=float(np.median(fb[valid])))


def source_chain(frames,box,target,cv2,source_mask,target_mask,checkpoint=lambda:None):
    """Conserve the same foreground points through each original source frame."""
    import numpy as np
    h,w=frames[0].shape[:2];x=max(0,math.floor(min(box[0],target[0]))-48);y=max(0,math.floor(min(box[1],target[1]))-48);z=min(w,math.ceil(max(box[2],target[2]))+48);t=min(h,math.ceil(max(box[3],target[3]))+48)
    gray=[cv2.cvtColor(im[y:t,x:z],cv2.COLOR_BGR2GRAY)for im in frames];mask=np.zeros((t-y,z-x),np.uint8);a,b,c,e=map(round,box);mask[b-y:e-y,a-x:c-x]=source_mask[b:e,a:c]
    points=cv2.goodFeaturesToTrack(gray[0],maxCorners=40,qualityLevel=.01,minDistance=2,mask=mask,blockSize=3)
    if points is None or len(points)<4:return None
    total=len(points);errors=[]
    for first,second in zip(gray,gray[1:]):
        checkpoint();moved,status,error=cv2.calcOpticalFlowPyrLK(first,second,points,None,winSize=(21,21),maxLevel=3)
        if moved is None:return None
        back,reverse,_=cv2.calcOpticalFlowPyrLK(second,first,moved,None,winSize=(21,21),maxLevel=3)
        if back is None:return None
        fb=np.linalg.norm(back.reshape(-1,2)-points.reshape(-1,2),axis=1);keep=(status.reshape(-1)>0)&(reverse.reshape(-1)>0)&(fb<=.75)&(error.reshape(-1)<=25)
        points=moved[keep];errors.extend(fb[keep].tolist())
        if len(points)<4:return None
    p=points.reshape(-1,2)+[x,y];inside=(p[:,0]>=target[0])&(p[:,0]<target[2])&(p[:,1]>=target[1])&(p[:,1]<target[3]);xy=np.rint(p).astype(int);validxy=(xy[:,0]>=0)&(xy[:,0]<w)&(xy[:,1]>=0)&(xy[:,1]<h);fg=np.zeros(len(p),bool);fg[validxy]=target_mask[xy[validxy,1],xy[validxy,0]]>0;inside&=fg;n=int(inside.sum())
    if n<4 or n/total<.2:return None
    return dict(points=n,total=total,source_frames=len(frames),maximum_forward_back_error=max(errors,default=0))


def reconnect_cohorts(video,tracks,owners,data,cv2,checkpoint=lambda:None,*,background=None):
    """Attach only source NN cohorts with original-frame local motion support."""
    if os.environ.get(FLAG)!='1':return owners,[]
    native=[t for t in tracks if t.get('detector_model')==BODY and not t.get('confirmed')and t.get('identity_id')is None]
    if not native or background is None:return owners,[]
    fps=data['fps'];rows=[]
    for t in native:rows.append(dict(frame=round(t['crop_seconds']*fps),body=t['review_crop_box'],bound=t.get('box',t['review_crop_box']),native=t))
    from identity_video_decode import ExactFrameReader
    from portable_video import plan_frames
    from identity_worker import overlap
    from cat_vector_tracker import center,diagonal
    import numpy as np
    cohorts=[]
    for group in groups(rows,fps):
        keys={r['native']['key']for r in group};seen={owners[k]for k in keys if owners.get(k)is not None}
        if len(seen)==1 and all(owners.get(k)in seen for k in keys):continue
        if max(r['frame']for r in group)-min(r['frame']for r in group)>fps*2:continue
        if len({r['frame']for r in group})<2:continue
        cohorts.append(group)
        if len(cohorts)==4:break
    if not cohorts:return owners,[]
    reader=ExactFrameReader(video,cv2,checkpoint);images={};audit=[];updated=dict(owners)
    try:
        initial,_=source_schedule(data['count'],fps);needed=sorted({i for g in cohorts for i in range(min(r['frame']for r in g),max(r['frame']for r in g)+1)});plan_frames(reader,sorted(set(initial)|set(needed)));sampled=[]
        for at in sorted(set(initial)|set(needed)):
            im=reader.read(at)
            if at in initial:sampled.append(cv2.resize(im,(im.shape[1]//2,im.shape[0]//2),interpolation=cv2.INTER_LINEAR_EXACT))
            if at in needed or at==0:images[at]=im
        rgb_background=np.median(np.stack(sampled),axis=0).astype(np.uint8);first_rgb=cv2.resize(images[0],(rgb_background.shape[1],rgb_background.shape[0]),interpolation=cv2.INTER_LINEAR_EXACT)
        masks={}
        for at in needed:
            im=images[at];half=cv2.resize(im,(rgb_background.shape[1],rgb_background.shape[0]),interpolation=cv2.INTER_LINEAR_EXACT);mask=np.uint8((np.max(cv2.absdiff(half,rgb_background),axis=2)>28)|(np.max(cv2.absdiff(half,first_rgb),axis=2)>28))*255;mask=cv2.dilate(mask,np.ones((3,3),np.uint8));masks[at]=cv2.resize(mask,(im.shape[1],im.shape[0]),interpolation=cv2.INTER_NEAREST)
        for cohort in cohorts:
            keys={r['native']['key']for r in cohort};components={updated[k]for k in keys if updated.get(k)is not None}
            if len(components)>1 or len({r['native']['subject_type']for r in cohort})!=1:continue
            if components and all(updated.get(k)in components for k in keys):continue
            ordered=sorted(cohort,key=lambda r:r['frame']);edges=[];valid=True
            if len({r['frame']for r in ordered})<2:continue
            for first,second in zip(ordered,ordered[1:]):
                if not 0<second['frame']-first['frame']<=fps*.8 or overlap(first['body'],second['body'])<.3:valid=False;break
                # A nearby competing observed animal makes local continuation
                # ambiguous. Do not resolve crossings by a nearest-box guess.
                if any(r['native']['key']not in keys and min(abs(r['frame']-first['frame']),abs(r['frame']-second['frame']))<=fps*.25 and min(np.linalg.norm(center(r['body'])-center(first['body'])),np.linalg.norm(center(r['body'])-center(second['body'])))<1.5*max(diagonal(r['body']),diagonal(first['body']),diagonal(second['body']))for r in rows):valid=False;break
                checkpoint();sequence=[images[at]for at in range(first['frame'],second['frame']+1)];forward=source_chain(sequence,first['body'],second['bound'],cv2,masks[first['frame']],masks[second['frame']],checkpoint);back=source_chain(sequence[::-1],second['body'],first['bound'],cv2,masks[second['frame']],masks[first['frame']],checkpoint)
                # Each chain already checks the same points in both directions
                # at every source frame. A pose change can hide the corners
                # selected at one endpoint while revealing valid corners at
                # the other; require one conserved, reversible foreground set.
                if forward is None and back is None:valid=False;break
                edges.append(dict(first=first['frame'],second=second['frame'],forward=forward,backward=back))
            if not valid:continue
            component=next(iter(components))if components else max((v for v in updated.values()if v is not None),default=-1)+1
            for key in keys:updated[key]=component
            audit.append(dict(keys=sorted(keys),component=component,method='detector_cohort_full_resolution_source_flow',edges=edges))
        return updated,audit
    finally:reader.close()


def small_type(members,presence,data):
    if os.environ.get(FLAG)!='1'or not data:return None
    native=[t for t in members if t.get('detector_model')==BODY]
    if len(native)<3 or any(area(t['review_crop_box'])>=TYPE_PIXELS for t in native):return None
    if any(t.get('detector_model')not in(BODY,'motion-animal-location-v1')for t in members):return None
    rows=[];fps=data['fps']
    from cat_proposals import MODEL_SHA256
    from detector_species import reference_conflict
    for t in native:
        answer=presence(t['crop_jpeg']);ranks=answer.get('type_ranks',[])
        if ranks and ranks[0]['subject_type']=='Person'and reference_conflict('Dog',ranks,answer.get('quality_score',0)):return None
        at=round(t['crop_seconds']*fps);b=t['review_crop_box']
        matches=[r for r in data['proposals']if r.get('proposal_source')==SOURCE and r.get('detector_model')=='yolo11s-cat-onnx-v1:'+MODEL_SHA256 and r['frame']==at and intersection(b,r['box'])/min(area(b),area(r['box']))>=.4]
        if not matches:return None
        rows.extend(dict(r,body=b)for r in matches)
    kind=tiny_detector_kind(rows,fps)
    if kind is None:return None
    return kind,dict(method='repeated_low_pixel_detector_type',source_frames=sorted({r['frame']for r in rows}),native_pixels=[area(r['body'])for r in rows],scores=[r['confidence']for r in rows],identity_features=False)


def validate_sources(video,tracks,data,presence,cv2,zones=None):
    """Rebuild new source admission and foreground geometry on the controller.

    NN locations retain the ordinary helper inference trust boundary. Their
    relationship to source crops, Type votes and publication is never trusted.
    """
    native=[t for t in tracks if t.get('detector_model')==BODY]
    special=native+[t for t in tracks if t.get('detector_model')=='distant-person-two-model-v1']
    if special and os.environ.get(FLAG)!='1':raise ValueError('Distant source search is disabled')
    proposed=[r for r in data['proposals']if r.get('proposal_source')==SOURCE]
    if not native:
        if proposed:raise ValueError('Orphan distant detector sources')
        return
    import numpy as np
    from identity_video_decode import ExactFrameReader
    from portable_video import plan_frames
    from cat_proposals import MODEL_SHA256
    fps=data['fps'];count=data['count'];indices,_=source_schedule(count,fps);reader=ExactFrameReader(video,cv2);small=[]
    try:
        plan_frames(reader,indices)
        for at in indices:
            im=reader.read(at);small.append(cv2.resize(im,(im.shape[1]//2,im.shape[0]//2),interpolation=cv2.INTER_LINEAR_EXACT))
    finally:reader.close()
    background=np.median(np.stack(small),axis=0).astype(np.uint8);del small
    frames={}
    for t in native:frames.setdefault(round(t['crop_seconds']*fps),[]).append(t)
    reader=ExactFrameReader(video,cv2);rows=[];used=set()
    try:
        plan_frames(reader,sorted(frames))
        for at,tt in sorted(frames.items()):
            im=reader.read(at);items=[g for g in components(im,background,cv2)if zones is None or zones.allows(g['box'],im.shape)]
            for t in tt:
                b=t['review_crop_box'];matches=[]
                for i,r in enumerate(proposed):
                    if r['frame']!=at or r.get('detector_model')!='yolo11s-cat-onnx-v1:'+MODEL_SHA256:continue
                    if zones is not None and not zones.allows(r['box'],im.shape):continue
                    if body_box(r,items)!=b:continue
                    matches.append((i,r))
                aligned=[r for _,r in matches if abs(r['confidence']-t['confidence'])<1e-7 and list(map(round,r['box']))==t.get('box')==t.get('first_box')]
                if not aligned or t['first_seen_seconds']!=t['crop_seconds']or t['last_seen_seconds']!=t['crop_seconds']:raise ValueError('Distant source detector/foreground mismatch')
                for i,r in matches:used.add(i);rows.append(dict(r,body=b,native=t))
    finally:reader.close()
    if used!=set(range(len(proposed))):raise ValueError('Orphan distant detector sources')
    for group in groups(rows,fps):
        times={r['frame']for r in group}
        if len(times)<2 or max(times)-min(times)<fps*.2:raise ValueError('Distant source lacks repeated observations')
        kind=tiny_detector_kind(group,fps)
        if kind is not None:
            from detector_species import reference_conflict
            for r in group:
                answer=presence(r['native']['crop_jpeg']);rr=answer.get('type_ranks',[])
                if rr and rr[0]['subject_type']=='Person'and reference_conflict(kind,rr,answer.get('quality_score',0)):raise ValueError('Distant source Person veto')
        if kind is None:
            for r in sorted(group,key=lambda r:(-area(r['body']),-r['confidence'])):
                if area(r['body'])<TYPE_PIXELS:continue
                answer=presence(r['native']['crop_jpeg']);rr=answer.get('type_ranks',[])
                if answer.get('person_veto')or answer.get('quality_score',0)<.2 or len(rr)!=3:continue
                top=rr[0];support=top['independent_similarities']
                if top['subject_type']in('Cat','Dog')and top['score']>=.75 and top['score']-rr[1]['score']>=.3 and len(support)>=2 and support[1]>=.55:
                    kind=top['subject_type'];break
        if kind is None or any(r['native']['subject_type']!=kind for r in group):raise ValueError('Distant source Type admission mismatch')


def collect(video,tracks,models,data,presence,checkpoint=lambda:None):
    if os.environ.get(FLAG)!='1'or tracks:return tracks,dict(skipped='disabled or existing subjects',inference_calls=0)
    import numpy as np
    from identity_video_decode import ExactFrameReader
    from portable_video import plan_frames,preview
    from identity_worker import sampled_frame_indices,overlap
    from cat_vector_tracker import center,diagonal
    from subject_type_check import rank_types
    from pc_helper_wire import sha
    base=getattr(models,'models',models);cv2=models.cv2;detector=getattr(base,'cat_proposal_detector',None);zones=getattr(models,'motion_zones',None)
    if detector is None:return tracks,dict(skipped='NN unavailable',inference_calls=0)
    started=time.monotonic();calls=0;images={};cache={};observed=[];person_seeds=[];reader=ExactFrameReader(video,cv2,checkpoint)
    saved={n:getattr(detector,n)for n in('people','pet_support','person_support')if hasattr(detector,n)}
    view_cache={};weak_views={};cache_hits=0
    def check():
        checkpoint()
        if calls>1400 or time.monotonic()-started>900:raise TimeoutError('Distant detector search budget')
    def image(at):
        if at not in images:images[at]=reader.read(at)
        return images[at]
    def infer(at,regions,angles=(0,-30,30)):
        nonlocal calls,cache_hits
        im=image(at);found=[]
        for x,y,z,t in regions:
            size=z-x;tile=im[y:t,x:z]
            for angle in angles:
                key=(at,(x,y,z,t),angle)
                if key in view_cache:
                    cache_hits+=1;found.extend(view_cache[key]);continue
                check();matrix=cv2.getRotationMatrix2D((size/2,size/2),angle,1.);inverse=cv2.invertAffineTransform(matrix)
                view=tile if not angle else cv2.warpAffine(tile,matrix,(size,size),borderMode=cv2.BORDER_CONSTANT);calls+=1
                raw=detector.detect(view)+list(detector.people)
                weak_views[key]=bool(raw)or getattr(detector,'pet_support',1.)>=.005 or getattr(detector,'person_support',1.)>=.25
                local=[]
                for d in raw:
                    a,b,c,e=d['box'];points=np.asarray([[a,b,1],[c,b,1],[c,e,1],[a,e,1]])@inverse.T
                    if points.min()<2 or points.max()>size-2:continue
                    box=[float(points[:,0].min()+x),float(points[:,1].min()+y),float(points[:,0].max()+x),float(points[:,1].max()+y)]
                    if min(box[2]-box[0],box[3]-box[1])<16 or zones is not None and not zones.allows(box,im.shape):continue
                    local.append(dict(d,box=box,frame=at,region=[x,y,z,t],proposal_source=SOURCE))
                view_cache[key]=local;found.extend(local)
        return unique(found)
    def centered(g,size,w,h):
        x=max(0,min(w-size,round(g[0]-size/2)));y=max(0,min(h-size,round(g[1]-size/2)))
        return[x,y,x+size,y+size]
    try:
        fps=data['fps'];count=data['count'];indices,required=source_schedule(count,fps);plan_frames(reader,required)
        for at in required:image(at)
        sampled=[image(at)for at in indices];h,w=sampled[0].shape[:2]
        background=np.median(np.stack([cv2.resize(im,(w//2,h//2),interpolation=cv2.INTER_LINEAR_EXACT)for im in sampled]),axis=0).astype(np.uint8)
        def guides(at):
            if at not in cache:cache[at]=[g for g in components(image(at),background,cv2)if zones is None or zones.allows(g['box'],image(at).shape)]
            return cache[at]
        previous=[]
        for at in indices:
            found=[]
            for g in guides(at)[:6]:
                regions=[centered(g['center'],min(size,w,h),w,h)for size in(96,160,320)]
                if substantial_guide(g):found.extend(infer(at,regions))
                else:
                    middle=regions[1];first=infer(at,[middle],angles=(0,))
                    found.extend(infer(at,regions)if weak_views[(at,tuple(middle),0)]else first)
            found.extend(infer(at,carry_regions(previous,w,h)))
            for d in unique(found):
                (person_seeds if d['subject_type']=='Person'else observed).append(d)
            previous=guides(at)
            __import__('logging').info('Distant detector search: frame %s/%s, calls %s, body proposals %s, Person guides %s',at,count,calls,len(observed),len(person_seeds))
        seeds=[]
        for d in sorted(observed,key=lambda d:(-d['confidence'],d['frame'])):
            if any(abs(d['frame']-s['frame'])<fps*.8 and overlap(d['box'],s['box'])>.4 for s in seeds):continue
            seeds.append(d)
            if len(seeds)==4:break
        for seed in seeds:
            times=sorted({max(0,min(count-1,seed['frame']+round(fps*delta)))for delta in(-.5,-.25,0,.25,.5)})
            for at in times:
                regions=[seed['region']]
                # Preserve every refinement scale and contrary Type vote.
                # Only exact duplicate views may avoid repeated inference.
                for size in(96,160,320):
                    r=centered(center(seed['box']),min(size,w,h),w,h)
                    if r not in regions:regions.append(r)
                observed.extend(d for d in infer(at,regions)if d['subject_type']in('Cat','Dog')and overlap(d['box'],seed['box'])>=.15)
        by_frame={}
        for d in observed:by_frame.setdefault(d['frame'],[]).append(d)
        observations=[]
        for at,rows in sorted(by_frame.items()):
            for d in unique(rows):
                b=body_box(d,guides(at))
                if b is not None and any(abs(p['frame']-at)<=fps*.5 and intersection(b,p['box'])/area(b)>=.7 for p in person_seeds):continue
                if b is not None:observations.append(dict(d,body=b))
        output=[];decisions=[];accepted_rows=[]
        for group in groups(observations,fps):
            times={r['frame']for r in group}
            if len(times)<2 or max(times)-min(times)<fps*.2:continue
            kind=tiny_detector_kind(group,fps);method='repeated_low_pixel_detector_type'if kind else None;anchor=None
            if kind is not None:
                from detector_species import reference_conflict
                veto=False
                for d in group:
                    a,b,c,e=d['body'];ok,jpg=cv2.imencode('.jpg',preview(cv2,image(d['frame'])[b:e,a:c]),[cv2.IMWRITE_JPEG_QUALITY,85])
                    if not ok:veto=True;break
                    answer=presence(jpg.tobytes());rr=answer.get('type_ranks',[])
                    if rr and rr[0]['subject_type']=='Person'and reference_conflict(kind,rr,answer.get('quality_score',0)):veto=True;break
                if veto:continue
            if kind is None:
                for d in sorted(group,key=lambda r:(-area(r['body']),-r['confidence'],r['frame'])):
                    if area(d['body'])<TYPE_PIXELS:continue
                    a,b,c,e=d['body'];ok,jpg=cv2.imencode('.jpg',preview(cv2,image(d['frame'])[b:e,a:c]),[cv2.IMWRITE_JPEG_QUALITY,85])
                    if not ok:continue
                    answer=presence(jpg.tobytes());ranks=answer.get('type_ranks',[])
                    if answer.get('person_veto')or answer.get('quality_score',0)<.2 or len(ranks)!=3:continue
                    top=ranks[0];support=top['independent_similarities']
                    if top['subject_type']in('Cat','Dog')and top['score']>=.75 and top['score']-ranks[1]['score']>=.3 and len(support)>=2 and support[1]>=.55:
                        kind=top['subject_type'];anchor=d['frame'];method='original_foreground_type_endpoint';break
            if kind is None:continue
            decisions.append(dict(kind=kind,frames=sorted(times),type_accepted_frame=anchor,method=method,type_scoring_stopped=True))
            distinct={r['frame']:r for r in sorted(group,key=lambda r:r['confidence'])}
            accepted_rows.extend(r for r in group if r['body']==distinct[r['frame']]['body'])
            for at,d in sorted(distinct.items()):
                box=d['body'];a,b,c,e=box;ok,jpg=cv2.imencode('.jpg',preview(cv2,image(at)[b:e,a:c]),[cv2.IMWRITE_JPEG_QUALITY,85]);assert ok
                f=getattr(presence,'evidence',{}).get(sha(jpg.tobytes()),{})if at==anchor else{}
                bound=list(map(round,d['box']))
                output.append(dict(key=f'{at}:{kind}:{box}',subject_type=kind,confidence=d['confidence'],first_seen_seconds=at/fps,last_seen_seconds=at/fps,crop_seconds=at/fps,first_box=bound,box=bound,review_crop_box=box,crop_jpeg=jpg.tobytes(),embedding=f.get('embedding'),embedding_model=f.get('embedding_model'),quality_score=f.get('quality_score',0),detector_model=BODY,views=[]))
        # Person requires two independent NN models on the same original view.
        people=[];person_calls=0
        from PIL import Image
        from animal_detail_models import DetailAnimalDetector,MODEL_FILE
        detail=getattr(models,'detail',None)
        for seed in sorted(person_seeds,key=lambda d:-d['confidence'])[:2]:
            for at in sorted({max(0,min(count-1,seed['frame']+round(fps*d)))for d in(-.5,0,.5)}):
                check();im=image(at);x,y,z,t=seed['region'];tile=im[y:t,x:z];ssd=local_people(base,tile);person_calls+=1
                if not ssd:continue
                if detail is None:detail=DetailAnimalDetector(base,__import__('pathlib').Path(__file__).parent/'ai-models'/MODEL_FILE)
                picture=Image.fromarray(cv2.cvtColor(tile,cv2.COLOR_BGR2RGB))
                with base.torch.inference_mode():result=detail.detector([detail.transform(picture)])[0]
                second=[dict(box=b.tolist(),confidence=float(s))for l,s,b in zip(result['labels'],result['scores'],result['boxes'])if int(l)==1 and float(s)>=.95];person_calls+=1
                for first in ssd:
                    if not any(overlap(first['box'],r['box'])>=.5 for r in second):continue
                    box=[max(0,round(first['box'][0]+x)),max(0,round(first['box'][1]+y)),min(w,round(first['box'][2]+x)),min(h,round(first['box'][3]+y))]
                    if zones is not None and not zones.allows(box,im.shape):continue
                    people.append(dict(frame=at,box=box,confidence=first['confidence'],subject_type='Person'))
        people_by_frame={}
        for d in people:people_by_frame.setdefault(d['frame'],[]).append(d)
        # Only a unique, continuously corroborated local Person path is joined.
        ordered=[r for at,rr in sorted(people_by_frame.items())for r in unique(rr)];person_groups=[]
        for d in ordered:
            matches=[g for g in person_groups if 0<d['frame']-g[-1]['frame']<=fps*1.25 and overlap(d['box'],g[-1]['box'])>=.3]
            if len(matches)==1:matches[0].append(d)
            else:person_groups.append([d])
        for group in person_groups:
            if len(group)<2:continue
            chosen=max(group,key=lambda d:d['confidence']);at=chosen['frame'];box=chosen['box'];a,b,c,e=box;crop=image(at)[b:e,a:c];v,m,q=base.embedding(crop,'Person');ok,jpg=cv2.imencode('.jpg',preview(cv2,crop),[cv2.IMWRITE_JPEG_QUALITY,85]);assert ok
            output.append(dict(key=f'{at}:Person:{box}',subject_type='Person',confidence=chosen['confidence'],first_seen_seconds=group[0]['frame']/fps,last_seen_seconds=group[-1]['frame']/fps,crop_seconds=at/fps,first_box=group[0]['box'],box=group[-1]['box'],review_crop_box=box,crop_jpeg=jpg.tobytes(),embedding=v,embedding_model=m,quality_score=q,detector_model='distant-person-two-model-v1',person_type_veto=True,detail_person_only=False,views=[]))
        data['proposals'].extend({k:d[k]for k in('subject_type','confidence','box','frame','detector_model','proposal_source')}for d in accepted_rows)
        if len(output)>64:raise TimeoutError('Distant detector source count exceeds replay budget')
        return output,dict(inference_calls=calls,cache_hits=cache_hits,person_calls=person_calls,seconds=time.monotonic()-started,automatic_guide_frames=len(indices),animal_paths=decisions,person_paths=len([t for t in output if t['subject_type']=='Person']),native_crops=len(output),no_supplied_endpoints=True,detector_observations=observed)
    finally:
        reader.close()
        for n,v in saved.items():setattr(detector,n,v)
