"""Bounded framewise optical-flow evidence for competing paths."""
import cv2
import numpy as np

def trace(frames,start,source,end,target):
    source=np.array(source,dtype=float)/2
    target=np.array(target,dtype=float)/2
    center=(source[:2]+source[2:])/2
    margin=(source[2:]-source[:2])*.07
    mask=np.zeros_like(frames[start])
    a=(source[:2]+margin).astype(int)
    b=(source[2:]-margin).astype(int)
    cv2.rectangle(mask,tuple(a),tuple(b),255,-1)
    pts=cv2.goodFeaturesToTrack(frames[start],120,.015,4,mask=mask)
    if pts is None:
        return dict(count=0)
    origin=pts[:,0].copy()
    history=origin[None]
    lk=dict(winSize=(19,19),maxLevel=2)
    direction=1 if end>start else -1
    for i in range(start,end,direction):
        prev=frames[i]
        nxt=frames[i+direction]
        moved,status,_=cv2.calcOpticalFlowPyrLK(prev,nxt,pts,None,**lk)
        if moved is None:
            return dict(count=0)
        back,back_status,_=cv2.calcOpticalFlowPyrLK(nxt,prev,moved,None,**lk)
        if back is None:
            return dict(count=0)
        keep=(status.ravel()==1)&(back_status.ravel()==1)&(np.linalg.norm((back-pts)[:,0],axis=1)<=1.)
        pts=moved[keep]
        history=np.concatenate((history[:,keep],pts[:,0][None]))
        if len(pts)<3:
            return dict(count=0)
    origin=history[0]
    dest=history[-1]
    delta=dest-origin
    center_delta=(target[:2]+target[2:])/2-center
    distance=float(np.linalg.norm(center_delta))
    inside=np.all((dest>=target[:2])&(dest<=target[2:]),axis=1)
    moving=np.linalg.norm(delta,axis=1)>=max(5.,distance*.25)
    toward=delta@center_delta>=np.linalg.norm(delta,axis=1)*distance*.5
    eligible=inside&moving&toward
    selected=np.flatnonzero(eligible)
    if len(selected)<3:
        return dict(count=0,eligible=len(selected),survivors=len(dest))
    # Require several independent points with a consistent displacement.
    distances=np.linalg.norm(delta[selected,None]-delta[selected][None,:],axis=2)
    clusters=distances<=max(7.,distance*.35)
    group=selected[clusters[np.argmax(clusters.sum(axis=1))]]
    centers=np.median(history[:,group],axis=1)
    jumps=np.linalg.norm(np.diff(centers,axis=0),axis=1)
    return dict(count=len(group),eligible=len(selected),survivors=len(dest),
                displacement=(np.median(delta[group],axis=0)*2).round(1).tolist(),
                max_step=float(jumps.max()*2),spread=(np.ptp(origin[group],axis=0)*2).round(1).tolist(),
                trace=(centers*2).round(1).tolist())


def inside(pts,box):
 lo,hi=np.asarray(box).reshape(2,2)/2
 return np.all((pts>=lo)&(pts<=hi),axis=1)
def traces(frames,start,box,exclude,end):
 gray=frames[start]
 mask=np.zeros_like(gray)
 lo,hi=(np.asarray(box).reshape(2,2)/2).astype(int)
 cv2.rectangle(mask,tuple(lo),tuple(hi),255,-1)
 if exclude:
  lo,hi=(np.asarray(exclude).reshape(2,2)/2).astype(int)
  cv2.rectangle(mask,tuple(lo),tuple(hi),0,-1)
 pts=cv2.goodFeaturesToTrack(gray,140,.012,3,mask=mask)
 if pts is None: return None,None,0
 origin=pts[:,0].copy()
 initial=len(pts)
 direction=1 if end>=start else -1
 opts=dict(winSize=(19,19),maxLevel=2)
 for i in range(start,end,direction):
  prev,nxt=frames[i],frames[i+direction]
  moved,st,_=cv2.calcOpticalFlowPyrLK(prev,nxt,pts,None,**opts)
  if moved is None: return None,None,initial
  back,bt,_=cv2.calcOpticalFlowPyrLK(nxt,prev,moved,None,**opts)
  if back is None: return None,None,initial
  keep=(st.ravel()==1)&(bt.ravel()==1)&(np.linalg.norm((back-pts)[:,0],axis=1)<=1.)
  pts=moved[keep]
  origin=origin[keep]
  if len(pts)<3:return None,None,initial
 return origin,pts[:,0],initial
def support(frames,start,box,exclude,end,target,other):
 origin,dest,n=traces(frames,start,box,exclude,end)
 if origin is None:return dict(points=0,seed=n)
 moves=dest-origin
 keep=inside(dest,target)&~inside(dest,other)&(np.linalg.norm(moves,axis=1)>=5.)
 origin,dest,moves=origin[keep],dest[keep],moves[keep]
 if len(moves)<3:return dict(points=len(moves),seed=n)
 dist=np.linalg.norm(moves[:,None]-moves[None,:],axis=2)
 groups=dist<=max(7.,.25*float(np.median(np.linalg.norm(moves,axis=1))))
 group=groups[np.argmax(groups.sum(axis=1))]
 delta=np.median(moves[group],axis=0)*2
 return dict(points=int(group.sum()),seed=n,spread=(np.ptp(origin[group],axis=0)*2).tolist(),delta=delta.tolist(),
             survivors=len(moves))
def evidence(frames,start,box,exclude,end,pair):
 return [dict(forward=support(frames,start,box,exclude,end,target,pair[1-i]),
              reverse=support(frames,end,target,pair[1-i],start,box,exclude))
         for i,target in enumerate(pair)]
