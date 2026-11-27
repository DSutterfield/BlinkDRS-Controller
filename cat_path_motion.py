"""Cat fragment ownership from observed boxes and exclusive pixel trajectories.

No individual labels or embedding scores enter this decision. Stationary cats
are permitted, but features must survive in both directions to a unique cat.
"""
import math
import logging

def local_traces(frames,start,box,exclude,end,target):
    import cv2
    import numpy as np
    first=frames[start]
    boxes=np.asarray([box,target],dtype=float)/2
    lo=np.maximum(0,np.floor(boxes[:,:2].min(axis=0)-32)).astype(int)
    hi=np.minimum(np.array(first.shape[::-1]),np.ceil(boxes[:,2:].max(axis=0)+32)).astype(int)
    def image(i):return frames[i][lo[1]:hi[1],lo[0]:hi[0]]
    mask=np.zeros_like(image(start))
    source=np.asarray(box,dtype=float).reshape(2,2)/2-lo
    cv2.rectangle(mask,tuple(source[0].astype(int)),tuple(source[1].astype(int)),255,-1)
    if exclude:
        other=np.asarray(exclude,dtype=float).reshape(2,2)/2-lo
        cv2.rectangle(mask,tuple(other[0].astype(int)),tuple(other[1].astype(int)),0,-1)
    pts=cv2.goodFeaturesToTrack(image(start),140,.012,3,mask=mask)
    if pts is None:return None,None,0
    origin=pts[:,0].copy();initial=len(pts)
    direction=1 if end>=start else -1
    opts=dict(winSize=(19,19),maxLevel=2)
    for i in range(start,end,direction):
        prev,nxt=image(i),image(i+direction)
        moved,st,_=cv2.calcOpticalFlowPyrLK(prev,nxt,pts,None,**opts)
        if moved is None:return None,None,initial
        back,bt,_=cv2.calcOpticalFlowPyrLK(nxt,prev,moved,None,**opts)
        if back is None:return None,None,initial
        keep=(st.ravel()==1)&(bt.ravel()==1)&(np.linalg.norm((back-pts)[:,0],axis=1)<=1.)
        pts=moved[keep];origin=origin[keep]
        if len(pts)<3:return None,None,initial
    return origin+lo,pts[:,0]+lo,initial

def unresolved_cat_fragment(track):
    """Only a native Cat proposal with an unresolved final Type is eligible.

    This is not a confirmed Unknown Cat and does not itself establish presence.
    A unique independently detected Cat endpoint and a known Cat group member
    must still support the motion link before its Type can be recovered.
    """
    import ast
    if track.get('subject_type')!='Unknown' or track.get('confirmed') or track.get('analysis_excluded'):return False
    try:
        frame,kind,box=track['key'].split(':',2)
        return frame.isdigit() and kind=='Cat' and ast.literal_eval(box)==track.get('first_box')
    except (ValueError,SyntaxError,KeyError):return False


def support(frames,start,box,exclude,end,target,other):
    import numpy as np
    from crossing_flow import inside
    origin,dest,initial=local_traces(frames,start,box,exclude,end,target)
    if origin is None:return dict(points=0,seed=initial)
    keep=inside(dest,target)
    if other:keep&=~inside(dest,other)
    origin,dest=origin[keep],dest[keep]
    if len(dest)<3:return dict(points=len(dest),seed=initial)
    moves=dest-origin
    distances=np.linalg.norm(moves[:,None]-moves[None,:],axis=2)
    groups=distances<=max(4.,.25*float(np.median(np.linalg.norm(moves,axis=1))))
    group=groups[np.argmax(groups.sum(axis=1))]
    return dict(points=int(group.sum()),seed=initial,
                spread=(np.ptp(origin[group],axis=0)*2).tolist(),
                delta=(np.median(moves[group],axis=0)*2).tolist())


def route(frames,start,box,end,pair,exclude=None):
    key=('cat-shadow',start,tuple(box),tuple(exclude or ()),end,tuple(map(tuple,pair)))
    if key in frames.motion:return frames.motion[key]
    evidence=[]
    for k,target in enumerate(pair):
        f=support(frames,start,box,exclude,end,target,pair[1-k])
        r=support(frames,end,target,pair[1-k],start,box,exclude or [])
        evidence.append(dict(forward=f,reverse=r))
    counts=[min(e['forward']['points'],e['reverse']['points']) for e in evidence]
    answer=None
    for k,e in enumerate(evidence):
        if counts[k]<8 or counts[k]<2*counts[1-k]+4:continue
        f,r=e['forward'],e['reverse']
        if any(min(x.get('spread',[0,0]))<8 or max(x.get('spread',[0,0]))<20 for x in (f,r)):continue
        if math.hypot(f['delta'][0]+r['delta'][0],f['delta'][1]+r['delta'][1])>max(6.,.2*math.hypot(*f['delta'])):continue
        answer=k
    result=(answer,evidence)
    logging.info('Cat trajectory %s -> %s box=%s counts=%s owner=%s details=%s',start,end,box,counts,answer,evidence)
    frames.motion[key]=result
    return result


def anchors(track,anchor,frames):
    values=[anchor]
    for seconds,box in ((track['first_seen_seconds'],track.get('first_box')),
                        (track['last_seen_seconds'],track.get('box'))):
        if box is not None:values.append((round(seconds*frames.fps),box))
    return list({(i,tuple(map(int,b))) for i,b in values})


def owner(frames,track,anchor,episode,pairs):
    from crossing_tracker import fraction
    i,j,order=episode
    endpoints=[(i,(0,1)),(j,order)]
    votes=set()
    sources=anchors(track,anchor,frames)
    # Exact observed frames take priority over appearance of the chosen JPEG.
    for at,box in sources:
        for t,ordering in endpoints:
            if at!=t:continue
            values=[fraction(box,pairs[t][0][k],'minimum') for k in ordering]
            best=max(range(2),key=values.__getitem__)
            if values[best]>=.85 and values[best]-values[1-best]>=.3:votes.add(best)
    if votes:return next(iter(votes)) if len(votes)==1 else None
    # Prefer true fragment endpoints, not just the best-looking review crop.
    for at,box in sorted(sources,key=lambda a:min(abs(a[0]-i),abs(a[0]-j))):
        for t,ordering in endpoints:
            if not 0<abs(at-t)<=8*frames.fps:continue
            selected,evidence=route(frames,at,box,t,pairs[t][0])
            if selected is not None:votes.add(ordering.index(selected))
    logging.info('Cat motion owner %s: %s',track['key'],sorted(votes))
    return next(iter(votes)) if len(votes)==1 else None


def touch_proofs(frames,members,owner_id,episode,pairs):
    """Certify only shared instants; a positive-duration overlap is never linked.

    Each partial box must have its OWN surviving features after masking its
    companion. Both must trace to the same established route, excluding the
    competing animal. Certificates remain local-worker-only for this trial.
    """
    proofs=[]
    i,j,order=episode
    for a,b in zip(members,members[1:]):
        end=a['last_seen_seconds'];start=b['first_seen_seconds']
        if end<start:continue
        if abs(end-start)>1e-6:return None
        left=a.get('box');right=b.get('first_box')
        if left is None or right is None:return None
        at=round(start*frames.fps)
        certified=False
        for t,ordering in ((i,(0,1)),(j,order)):
            if not 0<abs(at-t)<=8*frames.fps:continue
            one,e=route(frames,at,left,t,pairs[t][0],right)
            two,f=route(frames,at,right,t,pairs[t][0],left)
            if one!=ordering[owner_id] or two!=ordering[owner_id]:continue
            proofs.append(dict(left=a['key'],right=b['key'],seconds=start,
                               left_points=min(e[one]['forward']['points'],e[one]['reverse']['points']),
                               right_points=min(f[two]['forward']['points'],f[two]['reverse']['points'])))
            certified=True;break
        if not certified:return None
    return proofs
