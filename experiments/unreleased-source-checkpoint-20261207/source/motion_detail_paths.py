"""Offline candidate: source-point continuity between neural animal bodies.

The detector and source-JPEG validators remain prerequisites. Motion supplies
association, never an animal, species, identity, or client-side certificate.
"""
import math


def trace(frames,start,source,end,target):
    """Conserve full-resolution source corners; do not track cage bars as Cat."""
    import cv2
    import numpy as np
    h,w=frames[start].shape;x=max(0,math.floor(min(source[0],target[0]))-48);y=max(0,math.floor(min(source[1],target[1]))-48);z=min(w,math.ceil(max(source[2],target[2]))+48);t=min(h,math.ceil(max(source[3],target[3]))+48)
    mask=np.zeros((t-y,z-x),np.uint8);a,b,c,d=map(round,source);mask[b-y:d-y,a-x:c-x]=255
    points=cv2.goodFeaturesToTrack(frames[start][y:t,x:z],160,.005,2,mask=mask,blockSize=3)
    if points is None:return dict(count=0)
    origins=points[:,0].copy();total=len(points);step=1 if end>start else -1
    for at in range(start,end,step):
        first,second=frames[at][y:t,x:z],frames[at+step][y:t,x:z]
        moved,status,error=cv2.calcOpticalFlowPyrLK(first,second,points,None,winSize=(21,21),maxLevel=3)
        if moved is None:return dict(count=0)
        back,reverse,_=cv2.calcOpticalFlowPyrLK(second,first,moved,None,winSize=(21,21),maxLevel=3)
        if back is None:return dict(count=0)
        keep=(status.ravel()>0)&(reverse.ravel()>0)&(np.linalg.norm((back-points)[:,0],axis=1)<=.75)&(error.ravel()<25)
        points=moved[keep];origins=origins[keep]
        if len(points)<3:return dict(count=0)
    dest=points[:,0]+[x,y];origin=origins+[x,y];delta=dest-origin;center_delta=(np.asarray(target[:2])+target[2:]-np.asarray(source[:2])-source[2:])/2;distance=float(np.linalg.norm(center_delta));length=np.linalg.norm(delta,axis=1)
    eligible=np.all((dest>=target[:2])&(dest<target[2:]),axis=1)&(length>=max(6.,distance*.25))
    if distance>1:eligible&=delta@center_delta>=length*distance*.5
    selected=np.flatnonzero(eligible)
    if len(selected)<3:return dict(count=0,eligible=len(selected),survivors=len(points))
    moves=delta[selected];clusters=np.linalg.norm(moves[:,None]-moves[None,:],axis=2)<=max(6.,distance*.35);chosen=selected[clusters[np.argmax(clusters.sum(axis=1))]];spread=np.ptp(origin[chosen],axis=0)
    if len(chosen)<3 or float(np.linalg.norm(spread))<max(3.,math.hypot(source[2]-source[0],source[3]-source[1])*.1):return dict(count=0,eligible=len(selected),survivors=len(points))
    return dict(count=len(chosen),seed=total,survivors=len(points),displacement=np.median(delta[chosen],axis=0).round(2).tolist(),spread=spread.round(2).tolist(),source_frames=abs(end-start)+1)


def jump_edges(rows,frames,fps):
    """Three real neural bodies plus dense source motion through a short jump.

    Pose changes can destroy all persistent texture corners. This alternative
    requires intermediate body detection, consistent vectors and source motion
    at every part of the connecting tube. No endpoint-only extrapolation.
    """
    import cv2
    import numpy as np
    result=[]
    for j,b in enumerate(rows):
        for i,a in enumerate(rows[:j]):
            dt=(b['crop_seconds']-a['crop_seconds'])
            if not .05<=dt<=.4:continue
            for k in range(j+1,len(rows)):
                c=rows[k];other=c['crop_seconds']-b['crop_seconds']
                if not .05<=other<=.4 or dt+other>.8:continue
                triple=(a,b,c);kind=a['subject_type']
                if any(r['subject_type']!=kind or r['confidence']<.5 or r.get('resolved_type')not in(None,kind)for r in triple):continue
                if not any(r.get('resolved_type')==kind for r in triple):continue
                boxes=[np.asarray(r['box'],float)for r in triple];centers=[(v[:2]+v[2:])/2 for v in boxes];scale=max(float(np.linalg.norm(v[2:]-v[:2]))for v in boxes)
                areas=[float(np.prod(v[2:]-v[:2]))for v in boxes]
                if any(not .25<=right/max(1,left)<=4 for left,right in zip(areas,areas[1:])):continue
                start,end=round(a['crop_seconds']*fps),round(c['crop_seconds']*fps)
                if any(at not in frames for at in range(start,end+1)):continue
                first,last=centers[1]-centers[0],centers[2]-centers[1];d1,d2=np.linalg.norm(first),np.linalg.norm(last)
                if min(d1,d2)<scale*.4 or np.linalg.norm(centers[2]-centers[0])<scale*1.3:continue
                if max(d1,d2)>scale*3 or first@last<.8*d1*d2 or not .4<=(d1/dt)/(d2/other)<=2.5:continue
                predicted=centers[0]+(centers[2]-centers[0])*dt/(dt+other)
                if np.linalg.norm(predicted-centers[1])>scale*.35:continue
                # Do not choose a route through a second plausible animal at
                # any observed endpoint/midpoint, even if velocity fits.
                ambiguous=False
                for r in rows:
                    if any(r is v for v in triple)or r['confidence']<.5:continue
                    at=r['crop_seconds']
                    if not a['crop_seconds']<=at<=c['crop_seconds']:continue
                    center=(np.asarray(r['box'][:2])+r['box'][2:])/2;near=min(np.linalg.norm(center-p)for p in centers)
                    if near<scale*1.5 and any(abs(at-v['crop_seconds'])<.01 and np.linalg.norm(center-p)>scale*.5 for v,p in zip(triple,centers)):
                        ambiguous=True;break
                if ambiguous:continue
                changed=total=0
                for left,right,lb,rb in ((a,b,boxes[0],boxes[1]),(b,c,boxes[1],boxes[2])):
                    start,end=round(left['crop_seconds']*fps),round(right['crop_seconds']*fps)
                    for at in range(start,end):
                        fraction=(at-start)/max(1,end-start);box=lb+(rb-lb)*fraction;x,y,z,t=map(round,box);h,w=frames[at].shape;x=max(0,x);y=max(0,y);z=min(w,z);t=min(h,t)
                        if z<=x or t<=y:continue
                        diff=cv2.absdiff(frames[at][y:t,x:z],frames[at+1][y:t,x:z]);total+=1
                        changed+=int(np.count_nonzero(diff>=16)>=max(12,diff.size*.01))
                if not total or changed/total<.6:continue
                proof=dict(count=3,method='three_neural_bodies_dense_source_jump',frames=[round(r['crop_seconds']*fps)for r in triple],motion_steps=changed,source_steps=total,interpolation_error=float(np.linalg.norm(predicted-centers[1])))
                result.extend(((i,j,proof,dict(count=0)),(j,k,proof,dict(count=0))))
    return result


def recover(video,tracks,candidates,fps,checkpoint=lambda:None):
    from identity_video_decode import ExactFrameReader
    from portable_video import plan_frames
    from cat_presence_policy import geometry
    from identity_worker import overlap
    import cv2
    import numpy as np
    usable=[]
    for c in sorted(candidates,key=lambda r:(r['crop_seconds'],-r['confidence'])):
        c=dict(c,source_bound=c['box'],box=c.get('review_crop_box',c['box']))
        floor=.1 if c.get('detector_model','').startswith('yolo11s-cat-onnx-v1:')else .3
        if c['subject_type']not in('Cat','Dog') or c['confidence']<floor or not c.get('embedding') or c.get('quality_score',0)<.2:continue
        if any(abs(c['crop_seconds']-t['crop_seconds'])<.01 and overlap(c['box'],t['box'])>.4 for t in usable):continue
        if any(geometry(c['box'],t['review_crop_box'])[1]>=.4 for t in tracks):continue
        usable.append(c)
    pairs=[]
    for j,b in enumerate(usable):
        for i,a in enumerate(usable[:j]):
            dt=b['crop_seconds']-a['crop_seconds']
            if not 0<dt<=2 or a['subject_type']!=b['subject_type']:continue
            d,cover,ratio=geometry(a['box'],b['box'])
            if d<=4 and .1<=ratio<=10:pairs.append((i,j))
    if not pairs:return [],dict(proposals=len(usable),source_flow_edges=[])
    wanted=sorted({at for i,j in pairs for at in range(round(usable[i]['crop_seconds']*fps),round(usable[j]['crop_seconds']*fps)+1)})
    frames={};reader=ExactFrameReader(video,cv2,checkpoint)
    try:
        plan_frames(reader,wanted)
        for at in wanted:
            checkpoint();im=reader.read(at);frames[at]=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    finally:reader.close()
    edges=[]
    for i,j in pairs:
        checkpoint();a,b=usable[i],usable[j];start,end=round(a['crop_seconds']*fps),round(b['crop_seconds']*fps)
        f=trace(frames,start,a['box'],end,b['box']);r=trace(frames,end,b['box'],start,a['box'])
        # trace conserves the same corners through every original frame and
        # reverses every step. Static cage bars/chairs cannot satisfy its
        # moving-point condition merely because two endpoints overlap.
        if max(f.get('count',0),r.get('count',0))>=3:edges.append((i,j,f,r))
    edges.extend(jump_edges(usable,frames,fps))
    # A source that reaches two separated simultaneous bodies is ambiguous.
    rejected=set()
    for n,(i,j,_,_)in enumerate(edges):
        for m,(k,l,_,_)in enumerate(edges[:n]):
            if i==k and usable[j]['crop_seconds']==usable[l]['crop_seconds'] and overlap(usable[j]['box'],usable[l]['box'])<.1:rejected.update((n,m))
            if j==l and usable[i]['crop_seconds']==usable[k]['crop_seconds'] and overlap(usable[i]['box'],usable[k]['box'])<.1:rejected.update((n,m))
    parent=list(range(len(usable)))
    def root(i):
        while parent[i]!=i:i=parent[i]
        return i
    accepted=[]
    for n,(i,j,f,r)in enumerate(edges):
        if n in rejected:continue
        left,right=root(i),root(j)
        if left==right:continue
        a=[v for k,v in enumerate(usable)if root(k)==left];b=[v for k,v in enumerate(usable)if root(k)==right]
        if any(x['crop_seconds']==y['crop_seconds'] and overlap(x['box'],y['box'])<.1 for x in a for y in b):continue
        kinds={v['resolved_type']for v in a+b if v.get('resolved_type')in('Cat','Dog')}
        if len(kinds)>1:continue
        parent[right]=left;accepted.append(dict(first=usable[i]['key'],second=usable[j]['key'],forward=f,reverse=r))
    groups={}
    for i,c in enumerate(usable):groups.setdefault(root(i),[]).append(c)
    recovered=[]
    for group in groups.values():
        if not 2<=len(group)<=16:continue
        kinds={c['resolved_type']for c in group if c.get('resolved_type')in('Cat','Dog')}
        if len(kinds)!=1:continue
        kind=next(iter(kinds))
        if any(c['subject_type']!=kind for c in group):continue
        # One accepted source endpoint types its continuous path. We do not
        # demand repeated identity consensus from weaker intervening crops.
        recovered.append([dict(c,key=c['key'],subject_type=kind,first_box=c['box'],review_crop_box=c['box'],detector_model='offline-motion-detail-path-v0.1.0',views=[])for c in group])
    return recovered,dict(proposals=len(usable),source_flow_edges=accepted,ambiguous_edges=len(rejected))
