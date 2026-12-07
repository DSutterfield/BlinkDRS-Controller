"""Offline Cat paths: frequent boxes, joint vectors, reserved ambiguous paths.

Individual names and embedding confidence never enter association. Raw proposal
boxes cannot start paths without an independent native animal fragment.
"""
import itertools,math,time,logging,os
import numpy as np

def center(box):return (np.asarray(box[:2])+box[2:])/2
def diagonal(box):return math.hypot(box[2]-box[0],box[3]-box[1])
def area(box):return max(0,box[2]-box[0])*max(0,box[3]-box[1])

def observed_velocity(history,index,box,fps):
    points=sorted((i,center(v['box']))for i,v in history.items()if v['observed']and not v['ambiguous']and not v.get('partial'))[-3:]+[(index,center(box))]
    if len(points)<3 or points[-1][0]-points[0][0]<fps*.25:return None
    slopes=[((b-a)/((j-i)/fps),(j-i)/fps)for n,(i,a)in enumerate(points)for j,b in points[n+1:]if j>i]
    result=[]
    for axis in (0,1):
        values=sorted((float(v[axis]),w)for v,w in slopes);half=sum(w for _,w in values)/2;total=0
        for value,weight in values:
            total+=weight
            if total>=half:result.append(value);break
    return np.asarray(result)
def coverage(body,crop):
    from crossing_tracker import fraction
    return fraction(body,crop,'box')

def sources(track,fps):
    values=[(track.get('crop_seconds'),track.get('review_crop_box')),
            (track['first_seen_seconds'],track.get('first_box')),
            (track['last_seen_seconds'],track.get('box'))]
    values += [(v['seconds'],v.get('box')) for v in track.get('views',[])]
    return sorted({(round(at*fps),tuple(map(float,box))) for at,box in values if at is not None and box is not None})

def candidates(tracks):
    from cat_path_candidates import unresolved_cat_fragment
    return [t for t in tracks if not t.get('confirmed') and not t.get('analysis_excluded') and
            (t['subject_type']=='Cat' or unresolved_cat_fragment(t))]

def cost(path,detection,seconds,allow_parts=False,max_gap=1.):
    elapsed=seconds-path['seen']
    if elapsed>path.get('gap_limit',max_gap)+1e-6:return None
    box=path['box'];other=detection['box']
    predicted=center(box)+path['velocity']*(min(elapsed,1.) if max_gap>1 and path['samples']<2 else elapsed)
    body_scale=diagonal(box)
    if path.get('conservation'):
        recent=[v['box'] for _,v in sorted(path['history'].items()) if v['observed'] and not v['ambiguous']][-4:]
        body_scale=max([body_scale,*map(diagonal,recent)])
    scale=(body_scale+diagonal(other))/2
    ratio=area(other)/max(1.,area(box))
    if path.get('conservation') and elapsed>=.2:
        # A body can stop along its measured velocity ray. Keep the strict
        # perpendicular-distance gate instead of demanding constant speed.
        travel=predicted-center(box);length=float(travel@travel)
        if length>1:predicted=center(box)+float(np.clip((center(other)-center(box))@travel/length,0,1))*travel
    partial=allow_parts and path.get('conservation') and detection.get('proposal_source')=='occlusion-foreground' and detection['confidence']<.35 and .1<=ratio<.75 and np.all(np.asarray(other[2:])-other[:2]<=np.asarray(box[2:])-box[:2])
    feasible=np.clip(predicted,np.asarray(other[2:])-(np.asarray(box[2:])-box[:2])/2,np.asarray(other[:2])+(np.asarray(box[2:])-box[:2])/2)if partial else center(other)
    distance=float(np.linalg.norm(predicted-feasible))/max(1.,scale)
    turning=max_gap>1 and elapsed>=.5 and .15<=ratio<=6 and distance<=(.65 if path.get('conservation') else .5)
    footprint=np.asarray(box)+np.tile(predicted-center(box),2) if path.get('conservation')else box
    contained=allow_parts and (.1 if path.get('conservation') else .2)<=ratio<=4 and max(coverage(footprint,other),coverage(other,footprint))>=.8
    if (not .4<=ratio<=2.5 and not contained and not turning) or distance>.65:return None
    if allow_parts and not (max_gap>1 and path.get("samples",2)==1 and elapsed>=.2) and not contained and distance>max(.15,min(.65,1.5*elapsed)):return None
    return distance+.12*abs(math.log(ratio))

def _assignments(paths,detections,seconds,allow_parts=False,max_gap=1.):
    """Enumerate bounded joint associations; each box can serve one path only."""
    proposals=[]
    costs=[[cost(p,d,seconds,allow_parts,max_gap)for d in detections]for p in paths]
    options=[[None]+[j for j,value in enumerate(row)if value is not None]for row in costs]
    for order in itertools.product(*options):
        used=[j for j in order if j is not None]
        if len(set(used))!=len(used):continue
        # Two detector views of the same physical body cannot satisfy two
        # conserved individuals. Keep both trajectories until separate body
        # observations can support a joint assignment.
        if allow_parts and any(p.get('conservation') for p in paths):
            if any(max(coverage(detections[a]['box'],detections[b]['box']),coverage(detections[b]['box'],detections[a]['box']))>=.8
                   for n,a in enumerate(used) for b in used[:n]):continue
        value=sum(.8 if j is None else costs[k][j]for k,j in enumerate(order))
        proposals.append((value,order))
    proposals.sort(key=lambda p:p[0])
    return proposals


def assignments(paths,detections,seconds,allow_parts=False,max_gap=1.):
    if len(paths)<=4 and len(detections)<=8:
        return _assignments(paths,detections,seconds,allow_parts,max_gap)
    from route_joint_assignment import factored
    return factored(paths,detections,seconds,allow_parts,max_gap,cost,_assignments)


def same_observation_order(first,second,detections):
    """Overlapping views of one box are not a permutation of two animals."""
    for k,(a,b) in enumerate(zip(first,second)):
        if a==b:continue
        if a is None or b is None:
            visible=b if a is None else a
            if visible in first[:k]+first[k+1:] or visible in second[:k]+second[k+1:]:return False
            continue
        if b in first[:k]+first[k+1:] or a in second[:k]+second[k+1:]:return False
        overlaps=[coverage(detections[a]['box'],detections[b]['box']),coverage(detections[b]['box'],detections[a]['box'])]
        if min(overlaps)<.5 and max(overlaps)<.8:return False
    return True


def separate_observations(paths,detections,seconds):
    """A merged proposal must not erase two unambiguous fresh observations."""
    fresh=[d for d in detections if d.get('fresh')]
    options=assignments(paths,fresh,seconds,True)
    if not options or any(j is None for j in options[0][1]):return False
    if any(value-options[0][0]<.15 and not same_observation_order(options[0][1],order,fresh)
           for value,order in options[1:]):return False
    boxes=[fresh[j]['box'] for j in options[0][1]]
    return all(min(coverage(a,b),coverage(b,a))<.1 and
               np.linalg.norm(center(a)-center(b))>.6*max(diagonal(a),diagonal(b))
               for i,a in enumerate(boxes) for b in boxes[:i])

def corroborated_seed(detection, index, at, box, fps, allow_parts, max_gap):
    close = abs(at-index) <= max(1, round(fps*.10))
    if close and coverage(detection['box'], box) >= .7:
        return True
    if (allow_parts and max_gap > 1 and detection.get('fresh')
            and detection['confidence'] >= .75 and 0 < at-index <= fps*.5
            and coverage(detection['box'], box) >= .5):
        return True
    if close and os.environ.get('BLINK_CAT_FRAGMENT_ALIASES') == '1':
        from cat_fragment_alias import contained_anchor
        return contained_anchor(detection['box'], box)
    return False


def follow(data,tracks,*,native=None,allow_parts=False,max_gap=1.,saved_anchors=False,weak_locations=False,initial_velocity=None,source_size=None):
    fps=data['fps'];paths=[];audit=[]
    native=candidates(tracks) if native is None else native
    source_map={t['key']:sources(t,fps) for t in native}
    photos={}
    for t in native:
        for at,box in [(t.get('crop_seconds'),t.get('review_crop_box'))]+[(v['seconds'],v.get('box'))for v in t.get('views',[])]:
            if at is not None and box is not None:photos.setdefault(round(at*fps),[]).append(box)
    def observe(p,d,index,seconds):
        delta=seconds-p['seen']
        ratio=area(d['box'])/max(1.,area(p['box']))
        partial=allow_parts and weak_locations and p['samples']>=3 and d.get('proposal_source')=='occlusion-foreground' and d['confidence']<.35 and .1<=ratio<.75 and np.all(np.asarray(d['box'][2:])-d['box'][:2]<=np.asarray(p['box'][2:])-p['box'][:2])
        body=d['box']
        if partial:
            size=np.asarray(p['box'][2:])-p['box'][:2];predicted=center(p['box'])+p['velocity']*max(0,delta)
            position=np.clip(predicted,np.asarray(d['box'][2:])-size/2,np.asarray(d['box'][:2])+size/2)
            body=np.concatenate((position-size/2,position+size/2)).tolist()
        if delta>0 and not partial:
            velocity=(center(d['box'])-center(p['box']))/(max(delta,.125)if allow_parts else delta)
            p['velocity']=velocity if p['samples']==1 else .5*p['velocity']+.5*velocity
            if weak_locations:
                robust=observed_velocity(p['history'],index,d['box'],fps)
                if robust is not None:p['velocity']=robust
        p.update(box=body,seen=seconds,samples=p['samples']+1)
        p['history'][index]=dict(box=d['box'],confidence=d['confidence'],observed=True,ambiguous=False,weak=d.get('fresh',False)and d['confidence']<.35,**({'partial':True,'body_box':body}if partial else {}))
        if any(min(coverage(d['box'],b),coverage(b,d['box']))>=.5 for b in photos.get(index,[])):p.setdefault('native_times',set()).add(index)
        if weak_locations and source_size is not None and len(p.get('native_times',()))>=2 and p['samples']>=3:
            w,h=source_size;a,b,c,e=d['box']
            if a>.04*w and b>.04*h and c<.96*w and e<.96*h:p['gap_limit']=max(max_gap,3.25)
    for index,raw in sorted((int(i),v) for i,v in data['rows'].items()):
        seconds=index/fps
        active=[p for p in paths if seconds-p['seen']<=p.get('gap_limit',max_gap)+1e-6]
        if len(active)>8 or len(raw)>16:return [],dict(abstained='too many animal locations')
        detections=[d for d in raw if d['subject_type']=='Cat' and (d['confidence']>=.35 or saved_anchors and not d.get('fresh',True))]
        weak=[d for d in raw if weak_locations and d.get('fresh')and .15<=d['confidence']<.35]
        blocked=set();reserved=set();discard=set()
        # One merged box cannot replace two conserved objects.
        for j,d in enumerate(detections):
            covered=[]
            for k,p in enumerate(active):
                pred=center(p['box'])+p['velocity']*(seconds-p['seen'])
                if d['box'][0]<=pred[0]<=d['box'][2] and d['box'][1]<=pred[1]<=d['box'][3]:covered.append(k)
            if len(covered)>1:
                if allow_parts and separate_observations([active[k] for k in covered],
                        [other for n,other in enumerate(detections) if n!=j],seconds):
                    discard.add(j)
                else:blocked.update(covered);reserved.add(j)
        if discard:
            kept=[j for j in range(len(detections)) if j not in discard]
            reserved={n for n,j in enumerate(kept) if j in reserved}
            detections=[detections[j] for j in kept]
        options=assignments(active,detections,seconds,allow_parts,max_gap)
        if options is None:return [],dict(abstained='too many mutually competing animal paths')
        best=options[0][1] if options else ()
        # Keep both hypotheses during an unresolved crossing; never pick an
        # arbitrary permutation merely because it appears first in a list.
        for value,other in options[1:]:
            if value-options[0][0]>=.15:break
            if allow_parts and same_observation_order(best,other,detections):continue
            for k,(a,b) in enumerate(zip(best,other)):
                if a!=b:
                    blocked.add(k)
                    if a is not None:reserved.add(a)
                    if b is not None:reserved.add(b)
        used=set()
        for k,(p,j) in enumerate(zip(active,best)):
            if k in blocked or j is None or j in reserved:
                p['history'][index]=dict(box=(np.asarray(p['box'])+np.tile(p['velocity']*(seconds-p['seen']),2)).tolist(),observed=False,ambiguous=k in blocked)
                continue
            d=detections[j];observe(p,d,index,seconds)
            used.add(j)
        # Low-score locations can rescue an unmatched conserved body. They
        # cannot compete with a clear assigned body or start a new animal.
        missing=[p for k,p in enumerate(active)if k not in blocked and not p['history'].get(index,{}).get('observed')]
        low=[d for d in weak if not any(max(coverage(d['box'],detections[j]['box']),coverage(detections[j]['box'],d['box']))>=.7 for j in used)]
        options_low=assignments(missing,low,seconds,allow_parts,max_gap) if missing and low else []
        if options_low:
            order=options_low[0][1];uncertain=set()
            for value,other in options_low[1:]:
                if value-options_low[0][0]>=.15:break
                if same_observation_order(order,other,low):continue
                uncertain.update(k for k,(a,b)in enumerate(zip(order,other))if a!=b)
            for k,(p,j)in enumerate(zip(missing,order)):
                if k not in uncertain and j is not None:observe(p,low[j],index,seconds)
        newborn = []
        for j,d in enumerate(detections):
            if j in used or j in reserved:continue
            if saved_anchors and not d.get('fresh',True):
                part_candidates=[]
                for p in active:
                    if p['samples']<3 or seconds-p['seen']>.3 or area(d['box'])>.25*area(p['box']):continue
                    body=np.asarray(p['box'])+np.tile(p['velocity']*(seconds-p['seen']),2)
                    padding=.12*max(body[2]-body[0],body[3]-body[1]);body+=np.array([-padding,-padding,padding,padding])
                    if coverage(body,d['box'])>=.9:part_candidates.append(p)
                if len(part_candidates)==1:
                    part_candidates[0].setdefault('parts',{}).setdefault(index,[]).append(d['box']);continue
            # Native endpoint corroboration, not repeated vegetation detections,
            # is required for a birth. No identity label is examined.
            from cat_fragment_alias import contained_anchor
            seeds=[key for key,anchors in source_map.items() if any(
                corroborated_seed(d,index,at,box,fps,allow_parts,max_gap) for at,box in anchors)]
            if not seeds:continue
            if any(coverage(p['box'],d['box'])>=.5 and seconds-p['seen']<=1 for p in active+newborn):continue
            hint=initial_velocity(index,d['box'])if initial_velocity is not None else None
            paths.append(dict(id=len(paths),box=d['box'],velocity=np.asarray(hint)if hint is not None else np.zeros(2),seen=seconds,samples=1,conservation=weak_locations,
                              native_times={index}if any(min(coverage(d['box'],b),coverage(b,d['box']))>=.5 for b in photos.get(index,[]))else set(),
                              history={index:dict(box=d['box'],confidence=d['confidence'],observed=True,ambiguous=False)}))
            # Alternate detector views at this frame cannot create a second
            # conserved animal for the same observed footprint.
            newborn.append(paths[-1])
        if blocked:audit.append(dict(frame=index,reserved=[active[k]['id'] for k in blocked]))
    return paths,dict(reservations=audit)

def match_box(paths,at,box,fps):
    values=[]
    for path in paths:
        part=[(abs(i-at),b)for i,boxes in path.get('parts',{}).items()if abs(i-at)<=max(1,round(fps*.10))for b in boxes]
        if part:
            _,body=min(part,key=lambda item:item[0]);value=coverage(body,box)
            if value>=.7:values.append((value,path['id'],dict(box=body,observed=True,ambiguous=False),path['samples']))
        entries=[(abs(i-at),entry) for i,entry in path['history'].items() if abs(i-at)<=max(1,round(fps*.10)) and entry['observed'] and not entry['ambiguous']]
        if not entries:continue
        distance,entry=min(entries,key=lambda p:p[0])
        value=coverage(entry['box'],box)
        if path.get('conservation') and .5<=value<.7:
            body=entry['box'];ratio=area(box)/max(1.,area(body));position=center(box)
            if .25<=ratio<=1.5 and body[0]<=position[0]<=body[2] and body[1]<=position[1]<=body[3]:
                # Permit bounded detector-edge jitter on a real observed body,
                # never on a ghost prediction or a tiny unrelated part.
                pad=.08*max(body[2]-body[0],body[3]-body[1])
                expanded=np.asarray(body)+np.array([-pad,-pad,pad,pad])
                value=max(value,coverage(expanded,box))
        if value>=.7:values.append((value,path['id'],entry,path['samples']))
    unique={}
    for value in values:
        if value[1] not in unique or value[0]>unique[value[1]][0]:unique[value[1]]=value
    values=sorted(unique.values(),key=lambda p:p[0],reverse=True)
    if not values or (len(values)>1 and values[0][0]-values[1][0]<.25):return None
    return values[0]

def next_frame(index,fps,count,paths,tracks):
    """Spend dense inference on moving/lost/competing paths, retaining native anchors."""
    fast=max(1,round(fps*.125));normal=2*fast;seconds=index/fps
    active=[p for p in paths if seconds-p['seen']<=1.000001]
    urgent=len(active)>1 or any(not p['history'].get(index,{}).get('observed',False) or
                               np.linalg.norm(p['velocity'])*(normal/fps)>.08*diagonal(p['box']) for p in active)
    proposed=index+(fast if urgent else normal)
    anchors=[at for t in candidates(tracks) for at,_ in sources(t,fps) if index<at<count]
    return min([proposed,*anchors]) if anchors else proposed

def group(data,tracks):
    from review_path_policy import compatible
    paths,audit=follow(data,tracks);fps=data['fps'];owners={}
    for t in candidates(tracks):
        votes={m[1] for at,box in sources(t,fps) if (m:=match_box(paths,at,box,fps)) is not None}
        owners[t['key']]=next(iter(votes)) if len(votes)==1 else None
    output=[dict(t) for t in tracks];by_key={t['key']:t for t in output}
    known={t['key'] for t in tracks if t['subject_type']=='Cat'}
    for path in paths:
        members=sorted((t for t in candidates(tracks) if owners.get(t['key'])==path['id']),key=lambda t:t['first_seen_seconds'])
        if not 2<=len(members)<=8 or not known.intersection(t['key'] for t in members):continue
        proofs=[];valid=True
        for a,b in zip(members,members[1:]):
            end,start=a['last_seen_seconds'],b['first_seen_seconds']
            if end<start:continue
            if abs(end-start)>1e-6:valid=False;break
            left,right=a.get('box'),b.get('first_box')
            if left is None or right is None:valid=False;break
            at=round(start*fps);one=match_box(paths,at,left,fps);two=match_box(paths,at,right,fps)
            if one is None or two is None or one[1]!=path['id'] or two[1]!=path['id'] or one[3]<4:valid=False;break
            proofs.append(dict(method='dense_cat_occupancy',left=a['key'],right=b['key'],seconds=start,
                               body_box=one[2]['box'],left_box=left,right_box=right,
                               confidence=one[2]['confidence'],samples=one[3],ambiguous=False))
        if not valid:continue
        keys=sorted(t['key'] for t in members)
        proposed=[dict(t,subject_type='Cat',_review_link_keys=keys,_review_touch_pairs=proofs) for t in members]
        if not compatible(proposed):continue
        for t in proposed:
            if by_key[t['key']]['subject_type']!='Cat':t['_motion_recovered_type']=by_key[t['key']]['subject_type']
            by_key[t['key']].update(t)
    audit.update(paths=len(paths),owners=owners)
    return output,audit

def annotate(path,tracks,models,checkpoint=None):
    if os.environ.get('BLINK_CROSSING_TRACKER')!='1' or len(candidates(tracks))<2:return tracks
    from cat_proposals import CatProposalDetector,MODEL_FILE
    from identity_video_decode import ExactFrameReader
    from identity_motion_zones import permits
    from review_link_pilot import _check,CheckpointAborted,PilotBudgetExceeded
    from pathlib import Path
    reader=ExactFrameReader(path,models.cv2,lambda:_check(checkpoint));start=time.monotonic()
    try:
        fps=reader.capture.get(models.cv2.CAP_PROP_FPS);count=int(reader.capture.get(models.cv2.CAP_PROP_FRAME_COUNT))
        if not math.isfinite(fps) or fps<=0 or not 1<=count<=45*fps:return tracks
        base=getattr(models,'models',models)
        detector=getattr(models,'proposal_detector',None) or getattr(base,'cat_proposal_detector',None)
        if detector is None:
            detector=CatProposalDetector(models.cv2,Path(__file__).parent/'ai-models'/MODEL_FILE)
            base.cat_proposal_detector=detector
        rows={};paths=[];i=0;last_full=-1e9;inference_calls=0;inference_seconds=0.;decode_seconds=0.;association_seconds=0.
        local_before=getattr(detector,'_motion_local_calls',0)
        while i<count:
            _check(checkpoint)
            if time.monotonic()-start>(140 if os.environ.get('BLINK_CAT_FRAGMENT_ALIASES')=='1' else 100):raise PilotBudgetExceeded('Cat vector tracking budget reached')
            tick=time.monotonic();image=reader.read(i);decode_seconds+=time.monotonic()-tick
            tick=time.monotonic()
            alias_mode=os.environ.get('BLINK_CAT_FRAGMENT_ALIASES')=='1'
            # Native full-pipeline observations establish the source fragments.
            # Search the full scene once per second; local original-pixel boxes
            # still refresh every motion sample and can observe competing cats.
            if not alias_mode or i-last_full>=max(1,round(fps)):
                detections=detector.detect(image);last_full=i;inference_calls+=1
            else:detections=[]
            if os.environ.get('BLINK_CAT_FRAGMENT_ALIASES')=='1':
                from cat_fragment_alias import local_proposals
                detections += local_proposals(detector,image,tracks,fps,i)
            inference_seconds+=time.monotonic()-tick
            tick=time.monotonic()
            kept=[]
            for d in sorted(detections,key=lambda d:d['confidence'],reverse=True):
                if d['subject_type']!='Cat' or d['confidence']<.35 or not permits(models,d['box'],image.shape):continue
                if any(coverage(k['box'],d['box'])>.65 and coverage(d['box'],k['box'])>.65 for k in kept):continue
                kept.append(d)
            rows[str(i)]=kept
            paths,_=follow(dict(fps=fps,rows=rows),tracks)
            association_seconds+=time.monotonic()-tick
            proposed=next_frame(i,fps,count,paths,tracks)
            if os.environ.get('BLINK_CAT_FRAGMENT_ALIASES')=='1':
                from cat_fragment_alias import next_sample
                i=next_sample(i,fps,count,paths,tracks)
            else:i=proposed
        output,audit=group(dict(fps=fps,count=count,rows=rows),tracks)
        if os.environ.get('BLINK_CAT_FRAGMENT_ALIASES')=='1':
            from cat_fragment_alias import annotate as aliases
            output,alias_audit=aliases(path,output,dict(fps=fps,count=count,rows=rows),models.cv2,lambda:_check(checkpoint))
            base._cat_alias_audit=alias_audit
            base._cat_alias_data=dict(fps=fps,count=count,rows=rows)
            logging.info('Cat fragment aliases: %s',alias_audit)
        base._cat_motion_metrics=dict(frames=len(rows),full_scene_calls=inference_calls,local_calls=getattr(detector,'_motion_local_calls',0)-local_before,inference_seconds=inference_seconds,decode_seconds=decode_seconds,association_seconds=association_seconds,seconds=time.monotonic()-start)
        logging.info('Cat vector tracker: %s',audit)
        return output
    except CheckpointAborted as exc:raise exc.original
    except (PilotBudgetExceeded,ValueError,OSError) as exc:
        logging.info('Cat vector tracker abstained: %s',exc);return tracks
    finally:reader.close()
