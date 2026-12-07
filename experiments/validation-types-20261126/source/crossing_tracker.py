"""Motion linking: Cat vectors and joint Dog crossing recovery."""
import itertools
import logging
import math
import os
import time
from collections import OrderedDict

from identity_video_decode import ExactFrameReader
from review_link_pilot import CheckpointAborted, PilotBudgetExceeded, _check

PILOT = 'BLINK_CROSSING_TRACKER'
MAX_ANIMAL_TRACKS = 12
MAX_DETECTOR_FRAMES = 80


def enabled():
    return os.environ.get(PILOT) == '1'


class Frames:
    def __init__(self,path,cv2,checkpoint):
        self.reader=ExactFrameReader(path,cv2,lambda: _check(checkpoint))
        self.cv2=cv2
        self.checkpoint=checkpoint
        self.deadline=time.monotonic()+100
        self.fps=self.reader.capture.get(cv2.CAP_PROP_FPS)
        self.count=int(self.reader.capture.get(cv2.CAP_PROP_FRAME_COUNT))
        self.gray=OrderedDict()
        self.flow_reader=None
        self.motion={}

    def check(self):
        _check(self.checkpoint)
        if time.monotonic()>self.deadline:
            raise PilotBudgetExceeded('Crossing tracker time budget reached')

    def image(self,index):
        self.check()
        return self.reader.read(index)

    def __getitem__(self,index):
        self.check()
        if index not in self.gray:
            cv=self.cv2
            if self.flow_reader is None:
                self.flow_reader=ExactFrameReader(self.reader.path,cv,self.check)
            for i in range(index,min(index+16,self.count)):
                self.check()
                try:
                    image=self.flow_reader.read(i)
                except ValueError:
                    if i==index:
                        raise
                    break
                gray=cv.cvtColor(image,cv.COLOR_BGR2GRAY)
                self.gray[i]=cv.resize(gray,None,fx=.5,fy=.5,interpolation=cv.INTER_AREA)
                self.gray.move_to_end(i)
                if len(self.gray)>max(16,min(224,128*1024*1024//self.gray[i].nbytes)):
                    self.gray.popitem(last=False)
        self.gray.move_to_end(index)
        return self.gray[index]

    def close(self):
        if self.flow_reader is not None:
            self.flow_reader.close()
        self.reader.close()


def fraction(a,b,denominator='union'):
    shared=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    areas=[(r[2]-r[0])*(r[3]-r[1]) for r in (a,b)]
    total=sum(areas)-shared if denominator=='union' else min(areas) if denominator=='minimum' else areas[1]
    return shared/total if total>0 else 0


def similarity(a,b):
    return float(a@b) if a is not None and b is not None and a.shape==b.shape else -1.


def unit(v):
    import numpy as np
    a=np.asarray(v,dtype=float) if v is not None else np.empty(0)
    n=np.linalg.norm(a)
    return a/n if a.ndim==1 and n>0 and np.isfinite(n) else None


def detail_proposals(models,frame,region):
    # The scene wrapper caches detail proposals by ROI for its current frame.
    # These passes visit independent source frames, so bypass that cache.
    if hasattr(models,'model_path'):
        if models.detail is None:
            from animal_detail_models import DetailAnimalDetector
            models.detail=DetailAnimalDetector(models.models,models.model_path)
        return models.detail.detect(frame,region)
    return models.detail_detections(frame,region)


def detect_pairs(frames,models,dogs,anchors,*,include_detail=False,base_cache=None,expanded_only=False):
    species=dogs[0].get("subject_type","Dog")
    from identity_motion_zones import permits
    base=getattr(models,'models',models)
    step=max(1,round(frames.fps*.25))
    intervals=[]
    for a,b in itertools.combinations(dogs,2):
        first=max(a['first_seen_seconds'],b['first_seen_seconds'])
        last=min(a['last_seen_seconds'],b['last_seen_seconds'])
        if first<=last+.25:
            intervals.append((max(0,round((first-1.5)*frames.fps)),
                              min(frames.count-1,round((last+1.5)*frames.fps))))
    indices=sorted({i for first,last in intervals for i in range((first//step)*step,last+1,step)}
                   | {i for i,_ in anchors.values() if any(a<=i<=b for a,b in intervals)})
    if len(indices)>MAX_DETECTOR_FRAMES:
        return {}
    pairs={}
    if base_cache is None:
        base_cache={}
    for i in indices:
        frame=frames.image(i)
        h,w=frame.shape[:2]
        if i not in base_cache:
            if hasattr(base,'detect_with_checkpoint'):
                base_cache[i]=base.detect_with_checkpoint(frame,frames.check)
            else:
                base_cache[i]=base.detect(frame)
        proposals=base_cache[i]
        def select(proposals):
            dogs=[]
            for d in proposals:
                if d['subject_type']!=species or d['confidence']<.52:
                    continue
                x,y,r,b=d['box'];box=[max(0,int(x)),max(0,int(y)),min(w,int(r)),min(h,int(b))]
                if min(box[2]-box[0],box[3]-box[1])>=48 and permits(models,box,frame.shape):
                    dogs.append(box)
            return dogs
        boxes=select(proposals)
        if include_detail and (len(boxes)<2 or expanded_only) and hasattr(models,'detail_detections'):
            nearby=[b for at,b in anchors.values() if abs(at-i)<=1.25*frames.fps]
            if nearby:
                def regional(source,padding):
                    region=(max(0,min(b[0] for b in source)-padding),max(0,min(b[1] for b in source)-padding),
                            min(w,max(b[2] for b in source)+padding),min(h,max(b[3] for b in source)+padding))
                    distinct=[]
                    for box in select(detail_proposals(models,frame,tuple(map(int,region)))):
                        if all(fraction(box,other,'minimum')<.65 for other in distinct):
                            distinct.append(box)
                    return distinct
                distinct=[] if expanded_only else regional(nearby,50)
                if len(distinct)<2:
                    expanded=nearby+[d['box'] for t,ds in base_cache.items() if abs(t-i)<=.4*frames.fps
                                     for d in ds if d['subject_type']==species]
                    distinct=regional(expanded,80)
                if len(distinct)>=2:
                    boxes=distinct
                elif len(distinct)==len(boxes)==1 and fraction(distinct[0],boxes[0],'minimum')<.25:
                    boxes+=distinct
        if len(boxes)!=2:
            continue
        contained=fraction(*boxes,'minimum')
        if fraction(*boxes)>.20 or contained>.75:
            continue
        embeddings=[]
        for x,y,r,b in boxes:
            frames.check()
            vector,_,quality=base.embedding(frame[y:b,x:r],species)
            embeddings.append(unit(vector) if quality>=.2 else None)
        if all(v is not None for v in embeddings) and similarity(*embeddings)<=(.55 if contained>.40 else .72):
            pairs[i]=(boxes,embeddings)
    return pairs


def flow(frames,i,x,j,y):
    from crossing_flow import trace
    key=(i,tuple(x),j,tuple(y))
    if key not in frames.motion:
        f=trace(frames,i,x,j,y)
        r=trace(frames,j,y,i,x)
        frames.motion[key]=min(f['count'],r['count'])>=3 and max(f.get('max_step',0),r.get('max_step',0))<=20
    return frames.motion[key]


def episodes(frames,pairs):
    times=sorted(pairs)
    windows=[(a,b) for a,b in zip(times,times[1:]) if .5<=(b-a)/frames.fps<=4]
    nearby=[(a,b) for a in times for b in times if .5<=(b-a)/frames.fps<=1.25]
    for i,j in list(dict.fromkeys(windows+nearby))[:64]:
        left,v=pairs[i]
        right,w=pairs[j]
        scores=[[similarity(a,b) for b in w] for a in v]
        logging.debug("Crossing candidate %s to %s: %s",i,j,scores)
        for order in itertools.permutations(range(2)):
            diag=[scores[a][b] for a,b in enumerate(order)]
            margin=sum(diag)-sum(scores[a][1-b] for a,b in enumerate(order))
            support=[max(scores[a][b]-scores[1-a][b],scores[a][b]-scores[a][1-b]) for a,b in enumerate(order)]
            if min(diag)<.45 or max(diag)<.60 or margin<.35 or min(support)<.10:
                continue
            if any(flow(frames,i,left[a],j,right[b]) or
                   (scores[a][b]>=.70 and fraction(left[a],right[b])>=.65)
                   for a,b in enumerate(order)):
                yield i,j,order
                break


def crop_owner(frames,track,anchor,episode,pairs):
    i,j,order=episode
    at,crop=anchor
    endpoints=[(i,(0,1)),(j,order)]
    votes=set()
    for t,ordering in endpoints:
        if abs(at-t)>.27*frames.fps:
            continue
        for mode,minimum,margin in [('box',.80,.15),('minimum',.85,.25)]:
            values=[fraction(crop,pairs[t][0][k],mode) for k in ordering]
            best=max(range(2),key=values.__getitem__)
            if values[best]>=minimum and values[best]-values[1-best]>=margin:
                votes.add(best)
    if votes:
        return next(iter(votes)) if len(votes)==1 else None
    v=unit(track.get('embedding'))
    values=[max(similarity(v,pairs[t][1][k]) for (t,order),k in zip(endpoints,route))
            for route in zip(*[order for _,order in endpoints])]
    best=max(range(2),key=values.__getitem__)
    if values[best]<.45 or values[best]-values[1-best]<.10:
        return None
    if track['last_seen_seconds']>=i/frames.fps-.6 and track['first_seen_seconds']<=j/frames.fps+.6:
        return best
    t,order=endpoints[1 if at>j else 0]
    boxes,features=pairs[t]
    if abs(at-t)<=6*frames.fps and similarity(v,features[order[best]])>=.60:
        if flow(frames,t,boxes[order[best]],at,crop) and not flow(frames,t,boxes[order[1-best]],at,crop):
            return best
    return None


def exclusive_owner(frames,start,source,other,endpoint,pairs):
    from crossing_flow import evidence
    def winner(edges):
        counts=[min(e['forward']['points'],e['reverse']['points']) for e in edges]
        for i,e in enumerate(edges):
            if counts[i]<5 or counts[i]<2*counts[1-i]+2:
                continue
            f,r=e['forward'],e['reverse']
            if any(min(x['spread'])<12 or max(x['spread'])<24 for x in (f,r)):
                continue
            a,b=f['delta'],r['delta']
            if math.hypot(a[0]+b[0],a[1]+b[1])<=.45*max(math.hypot(*a),math.hypot(*b)):
                return i
        return None
    targets=pairs[endpoint][0]
    routes=set()
    direct=winner(evidence(frames,start,source,other,endpoint,targets))
    if direct is not None:
        routes.add(direct)
    for t in sorted(pairs):
        if not start<t<endpoint or endpoint-t>frames.fps:
            continue
        boxes=pairs[t][0]
        mid=winner(evidence(frames,start,source,other,t,boxes))
        if mid is None:
            continue
        end=winner(evidence(frames,t,boxes[mid],boxes[1-mid],endpoint,targets))
        if end is not None:
            routes.add(end)
    return next(iter(routes)) if len(routes)==1 else None



def collect_groups(frames,dogs,anchors,pairs):
    candidates=[]
    for episode in itertools.islice(episodes(frames,pairs),6):
        owners={t['key']:crop_owner(frames,t,anchors[t['key']],episode,pairs) for t in dogs}
        for t in dogs:
            key=t['key']
            if owners[key] is not None:
                continue
            at,source=anchors[key]
            competitors=[(other,box) for other,(i,box) in anchors.items()
                         if i==at and owners[other] is not None]
            if len(competitors)!=1 or not 0<episode[0]-at<=2.5*frames.fps:
                continue
            other,box=competitors[0]
            owner=exclusive_owner(frames,at,source,box,episode[0],pairs)
            if owner is not None and owner!=owners[other]:
                owners[key]=owner
        groups={}
        count=0
        for owner in (0,1):
            members=sorted((t for t in dogs if owners[t['key']]==owner),key=lambda t:t['first_seen_seconds'])
            if 1<len(members)<=8 and all(a['last_seen_seconds']<b['first_seen_seconds'] for a,b in zip(members,members[1:])):
                keys=sorted(t['key'] for t in members)
                groups.update((key,keys) for key in keys)
                count+=len(keys)-1
        if count:
            candidates.append((count,episode,groups))
            # Two established paths already account for all observed dogs.
            if len(owners)-count==2:
                break
    return candidates

def annotate_species(path,tracks,models,species,checkpoint=None):
    if not enabled():
        return tracks
    dogs=[t for t in tracks if t['subject_type']==species and t.get('review_crop_box') is not None
          and t.get('crop_seconds') is not None]
    if not 3<=len(dogs)<=MAX_ANIMAL_TRACKS:
        return tracks
    frames=Frames(path,models.cv2,checkpoint)
    try:
        if not math.isfinite(frames.fps) or frames.fps<=0 or not 1<=frames.count<=45*frames.fps:
            return tracks
        anchors={t['key']:(round(t['crop_seconds']*frames.fps),list(map(int,t['review_crop_box']))) for t in dogs}
        if any(not 0<=i<frames.count for i,_ in anchors.values()):
            return tracks
        base_cache={}
        pairs=detect_pairs(frames,models,dogs,anchors,base_cache=base_cache)
        candidates=collect_groups(frames,dogs,anchors,pairs)
        if not candidates and hasattr(models,'detail_detections'):
            pairs=detect_pairs(frames,models,dogs,anchors,include_detail=True,base_cache=base_cache)
            candidates=collect_groups(frames,dogs,anchors,pairs)
        if not candidates and hasattr(models,'detail_detections'):
            pairs=detect_pairs(frames,models,dogs,anchors,include_detail=True,base_cache=base_cache,expanded_only=True)
            candidates=collect_groups(frames,dogs,anchors,pairs)
        if not candidates:
            logging.info("Crossing tracker: no qualified crop links among %s",sorted(pairs))
            return tracks
        _,episode,groups=max(candidates,key=lambda c:c[0])
        for _,_,alternative in candidates:
            if any(key in groups and not set(keys)<=set(groups[key]) and
                   not set(groups[key])<=set(keys) for key,keys in alternative.items()):
                logging.info('Crossing tracker abstained on competing crop groups')
                return tracks
        logging.info('Crossing tracker: episode %s, linked %s',episode,groups)
        output=[dict(t) for t in tracks]
        for t in output:
            if t['subject_type']==species:
                t.pop('_review_link_keys',None)
                if t['key'] in groups:
                    t['_review_link_keys']=groups[t['key']]
        return output
    except CheckpointAborted as exc:
        raise exc.original
    except (PilotBudgetExceeded,ValueError,IndexError) as exc:
        logging.info("Crossing tracker skipped: %s",exc)
        return tracks
    finally:
        frames.close()


def annotate(path,tracks,models,checkpoint=None):
    if not enabled():
        return tracks
    # Independent species partitions: no Cat endpoint can acquire a Dog path.
    from cat_vector_tracker import annotate as cat_vectors
    output=cat_vectors(path,tracks,models,checkpoint)
    return annotate_species(path,output,models,'Dog',checkpoint)
