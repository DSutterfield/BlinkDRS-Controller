"""Opt-in review-only recovery of one textured-poor, moving foreground body.

No identities or supplied endpoint boxes enter discovery. Both machines rebuild
the body measurements and original crops; serialized groups are never trusted.
"""
import os,math,hashlib,time
import numpy as np

FLAG='BLINK_MOTION_PRESENCE_DISCOVERY'
MODEL='motion-presence-review-v1'

def center(box):return (np.asarray(box[:2])+box[2:])/2
def diagonal(box):return float(np.linalg.norm(np.asarray(box[2:])-box[:2]))

def components(gray,median,cv2,polarity,zones=None):
    delta=(gray.astype(np.int16)-median.astype(np.int16))*polarity
    mask=(delta>20).astype(np.uint8)*255
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))
    mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
    _,_,stats,_=cv2.connectedComponentsWithStats(mask)
    rows=sorted((dict(box=list(map(int,(2*x,2*y,2*(x+w),2*(y+h)))),area=int(area))
                 for x,y,w,h,area in stats[1:]if area>=150 and min(w,h)>=12),key=lambda r:-r['area'])
    if zones is not None:
        rows=[r for r in rows if zones.allows(r['box'],(gray.shape[0]*2,gray.shape[1]*2,3))]
    if not rows or rows[0]['area']<600:return None
    first=rows[0]
    # A second substantial body cannot be swallowed by the dominant one.
    for other in rows[1:]:
        if other['area']<600:continue
        if other['area']>=.4*first['area']or np.linalg.norm(center(first['box'])-center(other['box']))>.75*diagonal(first['box']):
            return 'ambiguous'
    return first

def body_paths(samples,median,cv2,fps,zones=None):
    paths=[]
    for polarity in (-1,1):
        runs=[];run=[]
        for at,gray in samples.items():
            item=components(gray,median,cv2,polarity,zones)
            if item=='ambiguous':return []
            if item is None:
                if run:runs.append(run);run=[]
                continue
            if run:
                old=run[-1];ratio=item['area']/old['area']
                if (at-old['frame']>fps*.4 or not .25<=ratio<=4 or
                    np.linalg.norm(center(item['box'])-center(old['box']))>.75*max(diagonal(item['box']),diagonal(old['box']))):
                    runs.append(run);run=[]
            run.append(dict(item,frame=at))
        if run:runs.append(run)
        for run in runs:
            if len(run)<6 or run[-1]['frame']-run[0]['frame']<fps:continue
            points=np.asarray([center(r['box'])for r in run]);net=float(np.linalg.norm(points[-1]-points[0]))
            travel=float(np.linalg.norm(np.diff(points,axis=0),axis=1).sum())
            if net<max(64,.5*float(np.median([diagonal(r['box'])for r in run])))or net<.85*travel:continue
            paths.append(run)
    # This fallback deliberately abstains on multiple bodies/crossings. The
    # ordinary detector/crossing tracker remains responsible for those clips.
    return paths if len(paths)==1 else []

def discover(video,presence,cv2,checkpoint=lambda:None,*,zones=None):
    if os.environ.get(FLAG)!='1':return None
    from identity_video_decode import ExactFrameReader
    from route_background import Background
    from portable_video import preview
    started=time.monotonic()
    def check():
        checkpoint()
        if time.monotonic()-started>90:raise TimeoutError('Motion-presence discovery budget reached')
    reader=ExactFrameReader(video,cv2,check)
    try:
        fps=reader.capture.get(cv2.CAP_PROP_FPS);count=int(reader.capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if not math.isfinite(fps)or not 1<=count<=fps*15:return None
    finally:reader.close()
    background=Background(video,[],cv2,check)
    reader=ExactFrameReader(video,cv2,check);samples={}
    try:
        for at in range(0,count,max(1,round(fps*.125))):
            check();samples[at]=background.gray(reader.read_view(at))
    finally:reader.close()
    paths=body_paths(samples,background.median,cv2,fps,zones)
    if not paths:return None
    path=paths[0]
    # Sample a bounded set across the observed body, not a hand-picked endpoint.
    indices=sorted(set(np.linspace(0,len(path)-1,min(24,len(path)),dtype=int)))
    plans=[]
    for index in indices:
        item=path[index]
        quiet=min(samples,key=lambda i:background.stats(samples[i],item['box'])['fraction'])
        if background.stats(samples[quiet],item['box'])['fraction']<.03:plans.append((item,quiet))
    needed={}
    for item,quiet in plans:
        for at in (item['frame'],quiet):needed.setdefault(at,set()).add(tuple(item['box']))
    reader=ExactFrameReader(video,cv2,check);crops={};previews={};qualified=[]
    try:
        for at,boxes in sorted(needed.items()):
            check();image=reader.read_view(at)
            for box in boxes:
                a,b,c,d=box;crop=image[b:d,a:c]
                ok,jpeg=cv2.imencode('.jpg',crop,[cv2.IMWRITE_JPEG_QUALITY,85])
                if not ok:raise ValueError('Motion-presence source crop could not be encoded')
                crops[at,box]=jpeg.tobytes()
                ok,jpeg=cv2.imencode('.jpg',preview(cv2,crop),[cv2.IMWRITE_JPEG_QUALITY,85])
                if not ok:raise ValueError('Motion-presence review crop could not be encoded')
                previews[at,box]=jpeg.tobytes()
        for item,quiet in plans:
            check();at=item['frame'];box=tuple(item['box']);support=presence(crops[at,box])
            if not support.get('animal_supported')or support.get('person_veto'):continue
            # The same original source rectangle must have a quiet, unsupported
            # background view. No median/generated pixels become evidence.
            if presence(crops[quiet,box]).get('animal_supported'):continue
            qualified.append(dict(key='motion-presence:'+str(at)+':'+str(item['box']),subject_type='Unknown',
                confidence=0.,first_seen_seconds=path[0]['frame']/fps,last_seen_seconds=path[-1]['frame']/fps,
                crop_seconds=at/fps,first_box=list(path[0]['box']),box=list(path[-1]['box']),
                review_crop_box=list(item['box']),crop_jpeg=previews[at,box],embedding=None,
                embedding_model=None,quality_score=0.,detector_model=MODEL,views=[]))
    finally:reader.close()
    # Two independently supported source views on one measured body, with an
    # observed interval between them; Type stays Unknown for human review.
    if len(qualified)<2 or qualified[-1]['crop_seconds']-qualified[0]['crop_seconds']<.4:return None
    tracks=[qualified[0],qualified[-1]]
    data=dict(fps=fps,count=count,proposals=[])
    return tracks,data,certify(tracks,video),dict(body_samples=len(path),qualified_views=len(qualified),seconds=time.monotonic()-started)

def certify(tracks,video):
    from animal_review_routes import Certificate,ISSUER,signature
    keys=sorted(t['key']for t in tracks)
    output=[dict(t)for t in tracks]
    certificate=Certificate(ISSUER,tuple(sorted(signature(t)for t in output)),hashlib.sha256(__import__('pathlib').Path(video).read_bytes()).hexdigest())
    for t in output:t['_animal_route_certificate']=certificate;t['_review_link_keys']=keys
    return output
