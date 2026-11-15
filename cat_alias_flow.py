"""Local bidirectional pixel support for offline Cat fragment aliases."""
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
