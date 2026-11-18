"""Offline species-neutral pixel trajectories, seeded by detector locations.

No names, identity vectors, or human endpoint boxes enter point propagation.
"""
import numpy as np
import os
from collections import Counter

stats=Counter()

class History(dict):
    def __init__(self,*a,**kw):
        super().__init__(*a,**kw);self.support_cache={}

def point_values(points,compact):
    values=points[:,0]*2
    if not compact:return values.tolist()
    values=values.astype(np.float64);values.flags.writeable=False
    return values


def trace(frames, seed, box, cv2, foreground=None, checkpoint=lambda:None):
    """Optionally serialize small LK windows, restoring the caller's CV budget."""
    serial=os.environ.get('BLINK_ROUTE_SERIAL_FLOW','0')
    if serial not in ('0','1'):raise ValueError('Serial motion flow must be 0 or 1')
    adaptive=os.environ.get('BLINK_ROUTE_ADAPTIVE_FLOW','0')
    if adaptive not in('0','1'):raise ValueError('Adaptive motion flow must be 0 or 1')
    if serial=='0'and adaptive=='1'and len(frames)>=600:
        serial='1';stats['adaptive_long_traces']+=1
    if serial=='0':return _trace(frames,seed,box,cv2,foreground,checkpoint)
    previous=cv2.getNumThreads()
    if previous==1:return _trace(frames,seed,box,cv2,foreground,checkpoint)
    cv2.setNumThreads(1)
    try:
        stats['serial_scopes']+=1
        return _trace(frames,seed,box,cv2,foreground,checkpoint)
    finally:
        cv2.setNumThreads(previous)


def _trace(frames, seed, box, cv2, foreground=None, checkpoint=lambda:None):
    mode=os.environ.get('BLINK_ROUTE_COMPACT_MATH','1')
    if mode not in ('0','1'):raise ValueError('Compact motion math must be 0 or 1')
    compact=mode=='1';stats['traces']+=1
    h, w = frames[seed].shape
    b = np.asarray(box, float)/2
    mask = np.zeros((h, w), np.uint8)
    cx, cy = (b[:2]+b[2:])/2
    axes = np.maximum(3, (b[2:]-b[:2])*.37).astype(int)
    cv2.ellipse(mask, (round(cx), round(cy)), tuple(axes), 0, 0, 360, 255, -1)
    if foreground is not None:
        mask[:] = 0
        a,c,d,e=np.maximum(0,np.rint(b).astype(int))
        mask[c:min(h,e),a:min(w,d)] = foreground[c:min(h,e),a:min(w,d)]
    points = cv2.goodFeaturesToTrack(frames[seed], 100, .012, 3, mask=mask)
    if points is None or len(points) < 6:
        return {}
    history = (History if compact else dict)({seed: dict(box=list(box), points=point_values(points,compact), count=len(points))})
    for direction in (-1, 1):
        pts = points.copy()
        origins = pts[:, 0].copy()
        locked = False
        span=np.ptp(origins,axis=0) if compact else None
        for i in range(seed, 0 if direction < 0 else len(frames)-1, direction):
            if i%16==0:
                checkpoint()
            j = i+direction
            # Both frames use the same window. Keep the pyramid aligned with
            # the source and leave room for both the search and its LK patch.
            lo = np.floor(pts[:, 0].min(axis=0) / 4).astype(int)*4 - 96
            hi = np.ceil(pts[:, 0].max(axis=0) / 4).astype(int)*4 + 96
            x0, y0 = np.maximum(0, lo)
            x1, y1 = np.minimum((w, h), hi)
            source, target = frames[i][y0:y1, x0:x1], frames[j][y0:y1, x0:x1]
            offset = np.array([x0, y0], dtype=np.float32)
            local = pts - offset
            moved, status, _ = cv2.calcOpticalFlowPyrLK(source, target, local, None, winSize=(19,19), maxLevel=2)
            if moved is None:
                break
            back, reverse, _ = cv2.calcOpticalFlowPyrLK(target, source, moved, None, winSize=(19,19), maxLevel=2)
            if back is None:
                break
            keep = ((status.ravel() == 1) & (reverse.ravel() == 1) &
                    (np.linalg.norm((back-local)[:, 0], axis=1) <= .75))
            changed=not bool(keep.all())
            moved, origins = moved[keep]+offset, origins[keep]
            if len(moved) < 6:
                break
            total = moved[:, 0]-origins
            # Once coherent foreground movement is observed, drop stationary
            # background features. A stationary animal can retain its points.
            foreground = np.linalg.norm(total, axis=1) > 3 if not compact or not locked else None
            if compact and locked:stats['locked_norms_skipped']+=1
            if not locked and foreground.sum() >= max(8, .4*len(moved)):
                changed|=not bool(foreground.all())
                moved, origins, total = moved[foreground], origins[foreground], total[foreground]
                locked = True
            median = np.median(total, axis=0)
            coherent = np.linalg.norm(total-median, axis=1) <= max(6., .3*np.linalg.norm(median))
            if coherent.sum() < 6:
                break
            all_coherent=bool(coherent.all());changed|=not all_coherent
            pts, origins = moved[coherent], origins[coherent]
            if not compact or changed:span=np.ptp(origins,axis=0)
            elif compact:stats['spans_reused']+=1
            if min(span) < 1.5:
                break
            if compact and all_coherent:
                shift=median*2;stats['medians_reused']+=1
            else:shift=np.median(total[coherent] if compact else pts[:,0]-origins,axis=0)*2
            history[j] = dict(box=(np.asarray(box)+np.tile(shift, 2)).tolist(),
                              points=point_values(pts,compact), count=len(pts))
    return history


def support(history, frame, box):
    value = history.get(frame)
    if value is None:
        return 0, 0.
    coords=value['points'];cache=getattr(history,'support_cache',None)
    key=(frame,tuple(box));entry=cache.get(key)if cache is not None else None
    if entry is not None and entry[0]is coords:
        stats['support_hits']+=1;return entry[1]
    points = np.asarray(coords)
    inside = np.all((points >= box[:2]) & (points <= box[2:]), axis=1)
    result=int(inside.sum()),float(inside.mean())
    if cache is not None and isinstance(coords,np.ndarray)and not coords.flags.writeable and len(cache)<512:cache[key]=(coords,result)
    stats['support_computations']+=1
    return result
