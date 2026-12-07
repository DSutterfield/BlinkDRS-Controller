"""Bounded offline animal-route location search on unmodified source pixels."""
import hashlib
import logging
import math
import os
import time
from pathlib import Path
import numpy as np


class IncompleteAnimalAnalysis(TimeoutError):
    """Never publish intermediate labels after an animal-analysis deadline."""
    analysis_incomplete = True


def search_grid(width,height):
    """Full-size overlapping views include every camera-frame edge."""
    tile_w,tile_h=min(640,width),min(704,height)
    xs=sorted(set(range(0,max(1,width-tile_w+1),480))|{width-tile_w})
    ys=sorted(set(range(0,max(1,height-tile_h+1),528))|{height-tile_h})
    return [(x,y,tile_w,tile_h)for y in ys for x in xs]


def presence_reader(models):
    from subject_type_check import rank_types
    base = getattr(models, 'models', models)
    cache = {}
    evidence = {}
    def presence(jpeg):
        key = hashlib.sha256(jpeg).hexdigest()
        if key not in cache:
            crop = models.cv2.imdecode(np.frombuffer(jpeg,np.uint8),1)
            vector,version,quality = base.animal_type_embedding(crop)
            evidence[key] = dict(embedding=vector,embedding_model=version,quality_score=quality)
            ranks = rank_types(getattr(base,'type_references',[]),vector,version)
            from route_species import presence_result
            cache[key] = presence_result(ranks, quality)
        return cache[key]
    presence.evidence = evidence
    return presence


def collect(video, tracks, models, presence, checkpoint=lambda:None, background=None):
    from identity_video_decode import ExactFrameReader
    from identity_motion_zones import permits
    from cat_proposals import CatProposalDetector, MODEL_FILE
    from cat_vector_tracker import sources
    from animal_review_routes import eligible, overlap
    base = getattr(models,'models',models)
    detector = getattr(models,'proposal_detector',None) or getattr(base,'cat_proposal_detector',None)
    if detector is None:
        detector = CatProposalDetector(models.cv2,Path(__file__).parent/'ai-models'/MODEL_FILE)
        base.cat_proposal_detector = detector
    reader = ExactFrameReader(video, models.cv2, checkpoint); start=time.monotonic()
    calls=0; proposals=[]; weak=[];skipped=0
    try:
        fps=reader.capture.get(models.cv2.CAP_PROP_FPS);count=int(reader.capture.get(models.cv2.CAP_PROP_FRAME_COUNT))
        if not math.isfinite(fps) or fps<=0 or not 1<=count<=fps*45:
            raise ValueError('Unsupported route video duration')
        native=[t for t in tracks if eligible(t) and not presence(t['crop_jpeg'])['person_veto']]
        anchors={}
        for t in native:
            for at,box in sources(t,fps):
                anchors.setdefault(at,[]).append(box)
        from route_bridge_search import observed_guides
        strong=[]
        for t in native:
            info=presence(t['crop_jpeg']);ranks=info.get('type_ranks',[])
            if len(ranks)!=3:continue
            top=ranks[0];support=top['independent_similarities']
            if (t['subject_type']==top['subject_type']and top['subject_type']in('Cat','Dog')and
                    top['score']>=.75 and top['score']-ranks[1]['score']>=.3 and len(support)>=2 and support[1]>=.55):strong.append(t)
        intermediate=observed_guides(strong,getattr(base,'_route_observed_bodies',[]),fps)
        coverage_times=set(anchors)|set(intermediate)
        indices=sorted(set(range(0,count,max(1,round(fps*.25))))|{i for i in anchors if 0<=i<count})
        fast_intervals=[]
        from cat_vector_tracker import center,diagonal
        for first in native:
            for second in native:
                elapsed=second['crop_seconds']-first['crop_seconds']
                if not 0<elapsed<=3.25:continue
                speed=np.linalg.norm(center(first['review_crop_box'])-center(second['review_crop_box']))/max(1.,elapsed*max(diagonal(first['review_crop_box']),diagonal(second['review_crop_box'])))
                if speed>1:fast_intervals.append((round(first['crop_seconds']*fps),round(second['crop_seconds']*fps)))
        from portable_video import plan_frames
        plan_frames(reader,indices)
        last_grid=-1e9
        for i in indices:
            checkpoint()
            if time.monotonic()-start>900:
                raise TimeoutError('Offline animal-route search budget reached')
            image=reader.read(i);h,w=image.shape[:2];grid=[];windows=[]
            gray=background.gray(image) if background is not None else None
            # During an uncovered interval, an animal can cross the entire
            # porch between two coarse discovery samples.
            fast=any(a<=i<=b for a,b in fast_intervals)
            uncovered=(not any(abs(at-i)<=fps*.75 for at in coverage_times))or fast
            if i-last_grid>=fps*(.5 if uncovered else 2):
                # Include the doorway as well as the floor. A floor-only tile
                # can entirely miss an animal leaving the flap above it.
                from identity_motion_zones import search_view
                grid=[window for window in search_grid(w,h)
                      if search_view(models,[window[0],window[1],window[0]+window[2],window[1]+window[3]],image.shape)]
                last_grid=i
            nearby = list(anchors.get(i,[]))
            # Original saved boxes guide WHERE to look between observations;
            # they are never counted as detections or identity evidence.
            for at in sorted(anchors,key=lambda at:abs(at-i)):
                if at==i or abs(at-i)>fps*.75:continue
                for box in anchors[at]:
                    if not any(overlap(box,other)>=.6 for other in nearby):nearby.append(box)
            for box in nearby:
                # One contextual view corroborates an existing source crop.
                # Grid and weak-proposal searches handle wider discovery.
                size=min(512,w,h)
                windows.append((max(0,min(w-size,round((box[0]+box[2]-size)/2))),
                                max(0,min(h-size,round((box[1]+box[3]-size)/2))),size,size))
            detected = {}
            def detect(window):
                nonlocal calls
                checkpoint()
                if window in detected:
                    return detected[window]
                calls+=1
                x,y,ww,hh=window
                result=[]
                for d in detector.detect(image[y:y+hh,x:x+ww]):
                    if d['subject_type'] not in ('Cat','Dog'):continue
                    a,b,c,e=d['box'];mapped=dict(d,box=[a+x,b+y,c+x,e+y],frame=i)
                    if permits(models,mapped['box'],image.shape):result.append(mapped)
                detected[window] = result
                return result
            for window in grid:
                from cat_vector_tracker import coverage
                x,y,ww,hh=window
                contains_animal=any(coverage(box,[x,y,x+ww,y+hh])>=.8
                                    for boxes in anchors.values()for box in boxes)
                if background is not None and i>0 and not contains_animal and not background.changed(gray,window):
                    skipped+=1;continue
                for d in detect(window):
                    proposals.append(d)
                    if .1<=d['confidence']:
                        match=next((p for p in weak if overlap(p['box'],d['box'])>.4),None)
                        if match is None:weak.append(dict(box=d['box'],frame=i))
                        else:match.update(box=d['box'],frame=i)
            weak=[p for p in weak if i-p['frame']<=fps*6][-4:]
            for p in weak:
                box=p['box'];size=min(512,w,h)
                windows.append((max(0,min(w-size,round((box[0]+box[2]-size)/2))),
                                max(0,min(h-size,round((box[1]+box[3]-size)/2))),size,size))
            unique=[]
            for window in windows:
                x,y,ww,hh=window
                if any(overlap([x,y,x+ww,y+hh],[a,b,a+c,b+d])>=.65 for a,b,c,d in unique):continue
                unique.append(window)
            for window in unique:
                found=detect(window)
                proposals.extend(found)
                for d in found:
                    if d['confidence']<.1:continue
                    match=next((p for p in weak if overlap(p['box'],d['box'])>.2),None)
                    if match is not None:
                        match['box']=d['box']
                        if d['confidence']>=.35:match['frame']=i
        proposals.extend(r for r in getattr(base,'_route_observed_bodies',[])if 0<=r['frame']<count)
        return dict(fps=fps,count=count,proposals=proposals),dict(seconds=time.monotonic()-start,inference_calls=calls,unchanged_windows_skipped=skipped,intermediate_observation_frames=len(intermediate))
    finally:
        reader.close()


def run(video, tracks, models, checkpoint=None):
    from animal_review_routes import FLAG,recover
    if os.environ.get(FLAG)!='1':return tracks
    base=getattr(models,'models',models)
    for name in ('_animal_route_transfer','_animal_route_audit','_animal_route_data'):
        getattr(base,'__dict__',{}).pop(name,None)
    base._route_proposal_rejections=[]
    from review_link_pilot import _check,CheckpointAborted
    check=lambda:_check(checkpoint)
    try:
        from native_species_evidence import finalize_types
        tracks, type_audit = finalize_types(video, tracks, models, check)
        base._native_species_audit = type_audit
        background=None;rejected=[]
        if os.environ.get('BLINK_MOTION_BACKGROUND_FILTER')=='1':
            from route_background import Background
            background=Background(video,tracks,models.cv2,check)
        presence=presence_reader(models)
        if not tracks and os.environ.get('BLINK_MOTION_PRESENCE_DISCOVERY')=='1':
            from motion_presence_discovery import discover
            recovered=discover(video,presence,models.cv2,check,zones=getattr(models,'motion_zones',None))
            if recovered is not None:
                native,data,output,audit=recovered
                base._animal_route_data=data;base._animal_route_audit=dict(motion_presence=audit)
                base._animal_route_transfer=dict(native=native,data=data,presence=presence.evidence,model=base.pet_version)
                return output
        data,timing=collect(video,tracks,models,presence,check,background=background)
        from distant_subject_search import collect as collect_distant
        tracks,timing['distant_subject_search']=collect_distant(video,tracks,models,data,presence,check)
        from route_weak_singletons import screen as screen_weak_singletons
        tracks,weak_singletons=screen_weak_singletons(tracks,data,background)
        rejected.extend(weak_singletons)
        from route_oriented_locations import collect as collect_oriented_locations
        timing['oriented_locations']=collect_oriented_locations(video,tracks,models,data,check,presence=presence)
        if os.environ.get('BLINK_PROPOSAL_PRESENCE_CHECK')=='1':
            from route_proposal_presence import rejection
            kept=[]
            for track in tracks:
                reason=rejection(track,models,presence,check)
                if reason is None:kept.append(track)
                else:rejected.append(reason)
            tracks=kept
            base._route_proposal_rejections=list(rejected)
        if os.environ.get('BLINK_ROUTE_STATIC_BACKGROUND')=='1' or os.environ.get('BLINK_ROUTE_UNKNOWN_BACKGROUND')=='1':
            from route_static_background import screen as screen_stationary
            tracks,stationary_rejections=screen_stationary(tracks,models,presence,check,video=video,
                allow_unknown=os.environ.get('BLINK_ROUTE_UNKNOWN_BACKGROUND')=='1',allow_dogs=os.environ.get('BLINK_ROUTE_STATIC_BACKGROUND')=='1')
            rejected.extend(stationary_rejections)
            base._route_proposal_rejections=list(rejected)
        if background is not None:
            independent=list(getattr(base,'_route_native_proposals',[]))+[r for r in data['proposals']if not r.get('proposal_source')]
            from animal_track_cleanup import background_unknown
            def background_rejected(t):
                if t.get('subject_type')!='Dog':
                    return background_unknown(dict(t,subject_type='Unknown'),models)
                info=presence(t['crop_jpeg']);ranks=info.get('type_ranks',[])
                if info.get('quality_score',0)<.2 or len(ranks)!=3:return False
                top=ranks[0];support=top['independent_similarities']
                strong=(top['subject_type']in ('Cat','Dog') and top['score']>=.75 and
                        top['score']-ranks[1]['score']>=.3 and len(support)>=2 and support[1]>=.55)
                return not strong
            tracks,background_rejected_rows=background.screen(tracks,independent,
                background_rejected=background_rejected)
            rejected.extend(background_rejected_rows)
            base._route_background_rejections=rejected
        timing['native_bridge'] = collect_native_bridge(video, tracks, models, presence, data, check)
        timing['occlusion_bridge'] = collect_occlusion_bridge(video, tracks, models, presence, data, check)
        output,audit=recover(video,tracks,data,presence,models.cv2,check,budget=240)
        if not tracks and not output and audit.get('moving_gap_search'):
            timing['moving_gap_search']=collect_moving_gap(video,models,data,audit['moving_gap_search'],check)
            if timing['moving_gap_search']['observations']:
                output,audit=recover(video,tracks,data,presence,models.cv2,check,budget=240)
        from person_animal_correction import correct_routes
        tracks,data,output,audit=correct_routes(video,tracks,data,presence,models,check,output,audit)
        base=getattr(models,'models',models)
        base._animal_route_data=data;base._animal_route_audit=dict(audit,search=timing,background_rejections=rejected)
        if not audit.get('abstained') and not audit.get('disabled'):
            base._animal_route_transfer=dict(native=tracks,data=data,presence=presence.evidence,model=base.pet_version,
                                             omitted=sorted(r['key']for r in audit.get('ambiguous_sources',[])))
        return output
    except CheckpointAborted as exc:
        raise exc.original
    except TimeoutError as exc:
        raise IncompleteAnimalAnalysis('Animal analysis incomplete; existing labels retained: '+str(exc)) from exc
    except (ValueError,OSError) as exc:
        logging.info('Animal review routes abstained: %s',exc)
        return tracks


def collect_native_bridge(video, tracks, models, presence, data, checkpoint=lambda:None):
    """Spend bounded broad-detector observations between nearby saved crops."""
    from animal_review_routes import eligible, endpoint_evidence, overlap
    from identity_video_decode import ExactFrameReader
    from cat_vector_tracker import center, diagonal

    base = getattr(models, 'models', models)
    detector = getattr(base, 'detect', None)
    if not callable(detector):
        return dict(inference_calls=0)
    native = [track for track in tracks if eligible(track)
              and not presence(track['crop_jpeg'])['person_veto']]
    from animal_vector_links import groups, separated_sources
    by_key = {track['key']: track for track in native}
    observed_groups, _ = groups(data, native)
    completed = [
        set(group['keys']) for group in observed_groups
        if not separated_sources([by_key[key] for key in group['keys']], data['fps'])
    ]
    all_native = native
    # Many crops on a few established paths are not many independent animals.
    # Search only each path's outer endpoints; retain every native crop for
    # competing-endpoint checks and the subsequent association/source replay.
    frontier = {t['key'] for t in native}
    for keys in completed:
        members = [by_key[key] for key in keys]
        if len(members) < 2:continue
        first = min(members,key=lambda t:(t['first_seen_seconds'],t['key']))
        last = max(members,key=lambda t:(t['last_seen_seconds'],t['key']))
        frontier.difference_update(keys - {first['key'],last['key']})
    native = [t for t in native if t['key'] in frontier]
    if len(native) > 16:
        return dict(inference_calls=0, abstained='too many crop endpoints')
    fps = data['fps']
    indices = set();centres={};expanded_frames=set()
    for first in native:
        for second in native:
            # A bridge supplies evidence across a gap. Overlapping source
            # tracks already have observations at the same time.
            if second['first_seen_seconds'] <= first['last_seen_seconds'] + 1e-6:
                continue
            if any(first['key'] in group and second['key'] in group for group in completed):
                continue
            peers = [track for track in native if track['key'] not in (first['key'],second['key'])
                     and abs(track['crop_seconds']-first['crop_seconds']) <= .25]
            elapsed = second['crop_seconds'] - first['crop_seconds']
            from route_bridge_search import extended_pair
            extended=(3.25<elapsed<=6 and extended_pair(first,second,completed,by_key))
            if not 0 < elapsed <= 3.25 and not extended:continue
            left, right = first['review_crop_box'], second['review_crop_box']
            # Bound speed rather than total distance: a fast animal can cross
            # several body lengths during a multi-second detector gap. This
            # only schedules fresh observations, never authorizes a join.
            if np.linalg.norm(center(left)-center(right)) > max(2.5,3*elapsed)*max(diagonal(left),diagonal(right)):
                continue
            start, stop = round(first['crop_seconds']*fps), round(second['crop_seconds']*fps)
            speed=np.linalg.norm(center(left)-center(right))/max(1.,max(diagonal(left),diagonal(right))*elapsed)
            period=.25 if speed>1 else .5
            selected=set(range(start,stop+1,max(1,round(fps*period))))|{start,stop}
            indices.update(selected)
            if extended:expanded_frames.update(selected)
            for at in selected:
                fraction=(at-start)/max(1,stop-start)
                centres.setdefault(at,[]).append((1-fraction)*center(left)+fraction*center(right))
                if extended:centres[at].append(center(right))
    if len(indices) > 48:
        return dict(inference_calls=0, abstained='too many bridge frames')
    reader = ExactFrameReader(video,models.cv2,checkpoint)
    started = time.monotonic()
    observations = [];context_calls=0
    try:
        from portable_video import plan_frames
        plan_frames(reader,sorted(indices))
        for at in sorted(indices):
            checkpoint()
            if time.monotonic()-started > 120:
                raise TimeoutError('Offline native animal bridge budget reached')
            image = reader.read(at)
            observations.extend(dict(item,frame=at,proposal_source='long-gap-ssd'if at in expanded_frames else'native-ssd')for item in detector(image,checkpoint=checkpoint)if item['subject_type']in('Cat','Dog'))
            context_detector=getattr(base,'animal_location_view',None)
            if callable(context_detector):
                h,w=image.shape[:2];windows=[]
                for centre in centres.get(at,[]):
                  for requested in ((256,384,512)if at in expanded_frames else(384,512)):
                    size=min(requested,h,w)
                    x=max(0,min(w-size,round(centre[0]-size/2)));y=max(0,min(h-size,round(centre[1]-size/2)))
                    window=(x,y,size,size)
                    if any(overlap([x,y,x+size,y+size],[a,b,a+c,b+d])>=.65 for a,b,c,d in windows):continue
                    windows.append(window)
                for window in windows[:4]:
                    checkpoint();context_calls+=1
                    observations.extend(dict(item,frame=at,proposal_source='long-gap-ssd-context'if at in expanded_frames else'native-ssd-context')for item in context_detector(image,window,checkpoint))
                    if at in expanded_frames:
                        from identity_motion_zones import permits
                        proposal_detector=getattr(base,'cat_proposal_detector',None)
                        x,y,ww,hh=window
                        if proposal_detector is not None:
                            for item in proposal_detector.detect(image[y:y+hh,x:x+ww]):
                                a,b,c,d=item['box'];mapped=dict(item,box=[a+x,b+y,c+x,d+y],frame=at,proposal_source='long-gap-yolo-context')
                                if permits(models,mapped['box'],image.shape):observations.append(mapped)
                if at in expanded_frames and windows:
                    detail=getattr(models,'detail',None)
                    if detail is not None:
                        x,y,ww,hh=windows[min(3,len(windows)-1)]
                        observations.extend(dict(item,frame=at,proposal_source='long-gap-detail-context')
                                            for item in detail.detect(image,[x,y,x+ww,y+hh])
                                            if permits(models,item['box'],image.shape))

    finally:
        reader.close()
    data['proposals'].extend(observations)
    return dict(inference_calls=len(indices),context_calls=context_calls,observations=len(observations),
                seconds=time.monotonic()-started)


def collect_occlusion_bridge(video,tracks,models,presence,data,checkpoint=lambda:None):
    from route_occlusion_locations import collect
    return collect(video,tracks,models,presence,data,checkpoint)


def collect_moving_gap(video,models,data,gaps,checkpoint=lambda:None):
    """Look between already detected bodies; never discover from motion alone."""
    from identity_video_decode import ExactFrameReader
    from identity_motion_zones import permits
    from cat_proposals import CatProposalDetector,MODEL_FILE
    base=getattr(models,'models',models)
    detector=getattr(base,'cat_proposal_detector',None)
    if detector is None:
        detector=CatProposalDetector(models.cv2,Path(__file__).parent/'ai-models'/MODEL_FILE)
        base.cat_proposal_detector=detector
    selected={};fps=data['fps'];period=max(1,round(fps*.25))
    for gap in gaps[:2]:
        end,start=gap['end'],gap['start']
        for at in range((end//period+1)*period,start,period):
            fraction=(at-end)/(start-end)
            left,right=gap['left_box'],gap['right_box']
            centre=((1-fraction)*(left[0]+left[2])/2+fraction*(right[0]+right[2])/2,
                    (1-fraction)*(left[1]+left[3])/2+fraction*(right[1]+right[3])/2)
            selected.setdefault(at,[]).append(centre)
    reader=ExactFrameReader(video,models.cv2,checkpoint);observations=[];calls=0;started=time.monotonic()
    try:
        from portable_video import plan_frames
        plan_frames(reader,sorted(selected)[:6])
        for at,centres in sorted(selected.items())[:6]:
            checkpoint()
            if time.monotonic()-started>30:
                raise TimeoutError('Offline moving animal gap budget reached')
            image=reader.read(at);height,width=image.shape[:2];windows=set()
            for cx,cy in centres[:2]:
                for requested in(384,512):
                    size=min(requested,height,width);x=max(0,min(width-size,round(cx-size/2)));y=max(0,min(height-size,round(cy-size/2)))
                    if (x,y,size)in windows:continue
                    windows.add((x,y,size));checkpoint();calls+=1
                    for detection in detector.detect(image[y:y+size,x:x+size]):
                        a,b,c,d=detection['box'];mapped=dict(detection,frame=at,box=[a+x,b+y,c+x,d+y],proposal_source='moving-gap-yolo')
                        if detection['subject_type']in('Cat','Dog')and permits(models,mapped['box'],image.shape):observations.append(mapped)
                    if calls>=12:break
                if calls>=12:break
            if calls>=12:break
    finally:reader.close()
    if len(data['proposals'])+len(observations)>4096:return dict(inference_calls=calls,observations=0,abstained='proposal budget')
    data['proposals'].extend(observations)
    return dict(inference_calls=calls,observations=len(observations),seconds=time.monotonic()-started)
