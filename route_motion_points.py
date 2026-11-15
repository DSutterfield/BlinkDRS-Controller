"""Offline species-neutral pixel trajectories, seeded by detector locations.

No names, identity vectors, or human endpoint boxes enter point propagation.
"""
import numpy as np


def trace(frames, seed, box, cv2, foreground=None, checkpoint=lambda:None):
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
    history = {seed: dict(box=list(box), points=(points[:, 0]*2).tolist(), count=len(points))}
    for direction in (-1, 1):
        pts = points.copy()
        origins = pts[:, 0].copy()
        locked = False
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
            moved, origins = moved[keep]+offset, origins[keep]
            if len(moved) < 6:
                break
            total = moved[:, 0]-origins
            # Once coherent foreground movement is observed, drop stationary
            # background features. A stationary animal can retain its points.
            foreground = np.linalg.norm(total, axis=1) > 3
            if not locked and foreground.sum() >= max(8, .4*len(moved)):
                moved, origins, total = moved[foreground], origins[foreground], total[foreground]
                locked = True
            median = np.median(total, axis=0)
            coherent = np.linalg.norm(total-median, axis=1) <= max(6., .3*np.linalg.norm(median))
            if coherent.sum() < 6:
                break
            pts, origins = moved[coherent], origins[coherent]
            if min(np.ptp(origins, axis=0)) < 1.5:
                break
            shift = np.median(pts[:, 0]-origins, axis=0)*2
            history[j] = dict(box=(np.asarray(box)+np.tile(shift, 2)).tolist(),
                              points=(pts[:, 0]*2).tolist(), count=len(pts))
    return history


def support(history, frame, box):
    value = history.get(frame)
    if value is None:
        return 0, 0.
    points = np.asarray(value['points'])
    inside = np.all((points >= box[:2]) & (points <= box[2:]), axis=1)
    return int(inside.sum()), float(inside.mean())
