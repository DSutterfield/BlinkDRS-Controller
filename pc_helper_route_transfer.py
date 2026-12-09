"""Controller route transfer 1.2.138, 2026-12-09: scoped exact-frame cache.

Detector proposals/feature vectors have the same trust boundary as ordinary PC
inference. Membership, source pixels, Type ranking and publication fences do not.
"""
import os,re
from pathlib import Path
from pc_helper_wire import canonical,sha,number,text,vector,box,geometry,encode_rows,decode
from source_frame_health import scoped_decode

CONTRACT='animal-route-replay-v5'

def pack_evidence(proof):
    from portable_video import RENDERING
    result=dict(native=encode_rows(proof['native'],True),data=proof['data'],presence=proof['presence'],model=proof['model'],rendering=RENDERING,omitted=sorted(proof.get('omitted',[])))
    result['details']=encode_rows(proof.get('details',[]),True)
    return result

def validate_evidence(proof):
    from portable_video import RENDERING
    if not isinstance(proof,dict) or set(proof)!= {'native','data','presence','model','rendering','details','omitted'} or proof['rendering']!=RENDERING:raise ValueError('Missing/unsupported route evidence rendering')
    details=proof['details']
    if not isinstance(details,list)or len(details)>64 or any('_review_link_keys'in t for t in details):raise ValueError('Invalid detail path evidence')
    decode(canonical(dict(schema=1,token='detail',manifest_sha256='detail',video_sha256='detail',contract='detail',observations=details)))
    _,detail_rows=decode(canonical(dict(schema=1,token='detail',manifest_sha256='detail',video_sha256='detail',contract='detail',observations=details)))
    MODEL_SHA256='fb6a3cc702b1df54c18a44b26708cd083614211062d0c36d2ca7bf9270df3533'
    for source,target in zip(details,detail_rows):
        geometry(source,target,target['first_seen_seconds'],target['last_seen_seconds'])
        if (target['detector_model']!='fasterrcnn-mobilenet-v3-large-fpn:'+MODEL_SHA256 or
                target['subject_type']not in('Cat','Dog','Person')or target['confidence']<.3 or target['views']or
                target['first_seen_seconds']!=target['last_seen_seconds']or
                target['crop_seconds']!=target['first_seen_seconds']or
                target.get('embedding')is not None and(target['embedding_model']!=proof['model']or len(target['embedding'])!=384)):
            raise ValueError('Unsupported detail path evidence')
    model=text(proof['model'])
    if not model.startswith('dinov2-small-cls-v1:'):raise ValueError('Unsupported route feature model')
    native=proof['native']
    if not isinstance(native,list) or len(native)>64:raise ValueError('Too many route sources')
    if any(not isinstance(t,dict) or '_review_link_keys' in t for t in native):raise ValueError('Route source already grouped')
    # Reuse all ordinary image/vector/time/duplicate-key limits. Geometry is
    # separately validated; native inputs cannot carry a serialized certificate.
    stub=dict(schema=1,token='source',manifest_sha256='source',video_sha256='source',contract='source',observations=native)
    _,tracks=decode(canonical(stub))
    omitted=proof['omitted'];keys={t['key']for t in tracks}
    if (not isinstance(omitted,list)or len(omitted)>16 or any(not isinstance(k,str)or k not in keys for k in omitted)
            or omitted!=sorted(set(omitted))):raise ValueError('Invalid ambiguous source omissions')
    for source,target in zip(native,tracks):
        geometry(source,target,target['first_seen_seconds'],target['last_seen_seconds'])
        for a,b in zip(source.get('views',[]),target['views']):
            if 'box' in a:b['box']=box(a['box'])
    data=proof['data']
    if not isinstance(data,dict) or set(data)!= {'fps','count','proposals'}:raise ValueError('Malformed route observations')
    fps=number(data['fps'],.01,120);count=data['count']
    if type(count) is not int or not 1<=count<=45*fps:raise ValueError('Unsupported route duration')
    proposals=data['proposals']
    if not isinstance(proposals,list) or len(proposals)>4096:raise ValueError('Too many motion proposals')
    for r in proposals:
        if not isinstance(r,dict) or type(r.get('frame')) is not int or not 0<=r['frame']<count:raise ValueError('Invalid proposal frame')
        box(r.get('box'));number(r.get('confidence'),0,1)
        if r.get('subject_type') not in ('Cat','Dog'):raise ValueError('Invalid animal proposal')
    presence=proof['presence']
    if not isinstance(presence,dict) or len(presence)>256:raise ValueError('Too much presence evidence')
    for key,item in presence.items():
        if not re.fullmatch('[a-f0-9]{64}',key) or not isinstance(item,dict):raise ValueError('Invalid presence evidence')
        v=vector(item.get('embedding'));number(item.get('quality_score'),0,1)
        if v is None:
            # The model deliberately abstains on tiny or low-detail crops.
            # This is unavailable evidence, never positive animal support.
            if item.get('embedding_model') is not None or item['quality_score']>=.2:raise ValueError('Presence feature mismatch')
        elif item.get('embedding_model')!=model or len(v)!=384:
            raise ValueError('Presence feature mismatch')
    return tracks

def validation_cache_indices(packet,observations):
 from pc_helper_wire import decode,canonical,geometry
 from pc_helper_route_transfer import validate_evidence,source_crop_validator
 from cat_presence_policy import geometry as proximity
 import cv2
 proof=packet['route_evidence'];validate_evidence(proof);data=proof['data'];fps=data['fps'];count=data['count']
 stub=dict(schema=1,token='detail',manifest_sha256='detail',video_sha256='detail',contract='detail',observations=proof['details']);_,details=decode(canonical(stub))
 for source,target in zip(proof['details'],details):geometry(source,target,target['first_seen_seconds'],target['last_seen_seconds'])
 validator=source_crop_validator(details+observations,fps,count,cv2);at_patch={round(t['crop_seconds']*fps)for t in details+observations};legacy=set(range(0,count,2))|set(validator.pending)|{count-1};patch={at for at in legacy if at%max(1,round(fps*.5))<2 or at==count-1 or at in at_patch};flow=set()
 # Conservatively plan every eligible Unknown, including grouped ones. This
 # chooses cache candidates only; the native algorithm still chooses all reads.
 for t in observations:
  if t.get('embedding')or t['subject_type']!='Unknown':continue
  end=round(t['first_seen_seconds']*fps);carriers=[q for q in data['proposals']if 0<(end-q['frame'])/fps<=3 and proximity(q['box'],t['first_box'])[0]<=2]
  if carriers:
   flow.update(at for at in legacy if min(q['frame']for q in carriers)<=at<=end);flow.update([end]);flow.update(q['frame']for q in carriers)
 return patch|set(validator.pending)|flow


def _cache_audit(packet,manifest,metrics,started,error):
    directory=os.environ.get('BLINK_ROUTE_VALIDATION_CACHE_AUDIT_DIR')
    if not directory:return
    try:
        import json,time,uuid,logging
        root=Path(directory).resolve();base=Path('/home/dan/BlinkDVR/.deployment-checks').resolve()
        if not root.is_relative_to(base)or root==base:raise ValueError('Invalid cache audit directory')
        token=packet.get('token','')
        if not re.fullmatch('[a-f0-9]{32}',token):raise ValueError('Invalid cache audit token')
        root.mkdir(parents=True,exist_ok=True)
        record=dict(pid=os.getpid(),component='validation-frame-cache',version='1.0.0',token=token,catalog_id=manifest['catalog_id'],started_utc=started,finished_utc=time.time(),metrics=metrics,error=error)
        try:
            group=Path('/proc/self/cgroup').read_text().split('0::',1)[1].strip();cg=Path('/sys/fs/cgroup')/group.lstrip('/')
            record['cgroup']=group;record['resources']={n:(cg/n).read_text().strip()for n in ('memory.current','memory.peak','memory.max','memory.swap.max','memory.events','cpu.max')}
        except (OSError,IndexError):pass
        target=root/(token+'-'+uuid.uuid4().hex+'.json');temporary=target.with_suffix('.partial');temporary.write_text(json.dumps(record));temporary.replace(target)
    except Exception:
        import logging
        logging.warning('Optional validation cache audit write deferred')

@scoped_decode
def replay(packet,observations,manifest,video,references,*,identity_db=None):
    value=os.environ.get('BLINK_ROUTE_VALIDATION_CACHE_MB','0')
    if value not in('0','128'):raise ValueError('Invalid validation frame-cache setting')
    if value=='0':return _replay(packet,observations,manifest,video,references,identity_db=identity_db)
    import time
    started=time.time();metrics={'enabled':False};error=None;scope=None
    try:
        proof=packet.get('route_evidence')
        if proof is not None and not isinstance(proof,dict):raise ValueError('Invalid route evidence')
        if proof is None or not proof.get('details'):
            metrics['skipped_reason']='no_detail_rows'
            return _replay(packet,observations,manifest,video,references,identity_db=identity_db)
        indices=validation_cache_indices(packet,observations)
        from portable_video import validation_frames
        with validation_frames(video,indices,manifest['video_sha256'])as scope:
            if scope is not None:metrics=scope.stats;metrics['enabled']=True
            else:metrics['skipped_reason']='nested_or_unavailable'
            return _replay(packet,observations,manifest,video,references,identity_db=identity_db)
    except BaseException as exc:
        error=type(exc).__name__;raise
    finally:
        _cache_audit(packet,manifest,metrics,started,error)

@scoped_decode
@scoped_decode
def _replay(packet,observations,manifest,video,references,*,identity_db=None):
    """Return controller-created groups, after replay on pinned ORIGINAL pixels."""
    if os.environ.get('BLINK_ANIMAL_REVIEW_ROUTES')!='1' or manifest['contract']!=CONTRACT:raise ValueError('Route replay is disabled')
    from portable_video import enabled
    if not enabled():raise ValueError('Portable source rendering is disabled')
    proof=packet['route_evidence']
    if sha(Path(video).read_bytes())!=manifest['video_sha256'] or sha(Path(references).read_bytes())!=manifest['references_sha256']:raise ValueError('Route replay input changed')
    if proof is None:
        if any('_review_link_keys' in t for t in observations):raise ValueError('Route evidence is required')
        verify_source_crops(video,observations)
        return observations
    tracks=validate_evidence(proof)
    # Association may add a discovered animal, but never drop or rewrite a
    # native observation. Reject incomplete/altered transfers before decoding.
    by_key={t['key']:t for t in observations}
    for source in tracks:
        target=by_key.get(source['key'])
        if target is None:
            if source['key']not in proof['omitted']:raise ValueError('Missing native source observation')
            continue # Original source pixels are still verified below.
        if source['key']in proof['omitted']:raise ValueError('Ambiguous source is still published')
        left=encode_rows([source],True)[0];right=encode_rows([target],True)[0]
        if right['subject_type']!=left['subject_type'] and not (right['subject_type'] in ('Cat','Dog','Unknown') and left['subject_type'] in ('Cat','Dog','Unknown')):raise ValueError('Altered native source type')
        for row in (left,right):row.pop('subject_type',None);row.pop('_review_link_keys',None)
        if canonical(left)!=canonical(right):raise ValueError('Altered native source observation')
    from subject_type_learning import load_references
    from subject_type_check import prepare_references,rank_types
    from animal_review_routes import recover
    import cv2
    threads=int(os.environ.get('BLINK_AI_CV_THREADS','1'))
    if not 1<=threads<=3:raise ValueError('Invalid controller route thread budget')
    cv2.setNumThreads(threads)
    refs=prepare_references(load_references(references,proof['model'],manifest['catalog_id'],read_only=True))
    presence_cache={}
    def presence(jpeg):
        key=sha(jpeg)
        if key not in presence_cache:
            item=proof['presence'].get(key)
            if item is None:raise ValueError('Missing source-bound presence feature')
            ranks=rank_types(refs,item['embedding'],item['embedding_model'])
            from route_species import presence_result
            presence_cache[key]=presence_result(ranks,item['quality_score'])
        return presence_cache[key]
    presence.evidence=proof['presence']
    from motion_presence_discovery import MODEL,discover
    if any(t.get('detector_model')==MODEL or t['key'].startswith('motion-presence:')for t in tracks):
        from identity_motion_zones import MotionZones
        rebuilt=discover(video,presence,cv2,zones=MotionZones(manifest['zones']))
        if rebuilt is None:raise ValueError('Motion-presence source could not be independently recovered')
        native,data,expected,audit=rebuilt
        if canonical(encode_rows(native,True))!=canonical(encode_rows(tracks,True))or canonical(data)!=canonical(proof['data']):
            raise ValueError('Motion-presence source geometry/evidence mismatch')
        if canonical(encode_rows(expected,True))!=canonical(encode_rows(observations,True)):
            raise ValueError('Controller motion-presence membership mismatch')
        if sha(Path(video).read_bytes())!=manifest['video_sha256']:raise ValueError('Recording changed during route replay')
        return expected
    validator=source_crop_validator(tracks,proof['data']['fps'],proof['data']['count'],cv2)
    budget=float(os.environ.get('BLINK_ROUTE_REPLAY_SECONDS','180'))
    if not 1<=budget<=240:raise ValueError('Invalid controller route replay budget')
    expected,audit=recover(video,tracks,proof['data'],presence,cv2,budget=budget,frame_observer=validator)
    if validator.pending:raise ValueError('Source crops were not all verified')
    if audit.get('abstained') or audit.get('disabled'):raise ValueError('Controller route replay abstained')
    if sorted(r['key']for r in audit.get('ambiguous_sources',[]))!=proof['omitted']:raise ValueError('Controller ambiguous source omission mismatch')
    if canonical(encode_rows(expected,True))!=canonical(encode_rows(observations,True)):raise ValueError('Controller route membership/evidence mismatch')
    if sha(Path(video).read_bytes())!=manifest['video_sha256']:raise ValueError('Recording changed during route replay')
    if proof['details']:
        if identity_db is None:raise ValueError('Cat path reference catalog unavailable')
        stub=dict(schema=1,token='detail',manifest_sha256='detail',video_sha256='detail',contract='detail',observations=proof['details'])
        _,details=decode(canonical(stub))
        for source,target in zip(proof['details'],details):geometry(source,target,target['first_seen_seconds'],target['last_seen_seconds'])
        from cat_path_runtime import replay as cat_replay
        expected=cat_replay(video,expected,proof['data'],details,identity_db,manifest['catalog_id'],manifest['video_sha256'])
    return expected

@scoped_decode
def verify_source_crops(video,tracks):
    import cv2
    # Re-read and verify native review JPEGs against the same source coordinates.
    # This also detects geometry/crop substitutions before motion association.
    from identity_video_decode import SampledFrameReader
    reader=SampledFrameReader(video,cv2)
    try:
        fps=reader.capture.get(cv2.CAP_PROP_FPS)
        number(fps,.01,120);count=int(reader.capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if not 1<=count<=45*fps:raise ValueError('Unsupported source recording duration')
        validator=source_crop_validator(tracks,fps,count,cv2)
        from portable_video import plan_frames
        plan_frames(reader,sorted(validator.pending))
        for index in sorted(validator.pending):validator(index,reader.read(index))
        if validator.pending:raise ValueError('Source crops were not all verified')
    finally:reader.close()


def source_crop_validator(tracks,fps,count,cv2):
    """Exact crop checks consume the same original decode as motion replay.

    Every native canonical crop and saved view must be checked. Nothing is
    cached across attempts and no packet can provide decoded source pixels.
    """
    pending={}
    number(fps,.01,120)
    for t in tracks:
        if t['subject_type'] not in ('Cat','Dog','Unknown'):continue
        if 'crop_seconds' not in t or 'review_crop_box' not in t:raise ValueError('Missing route crop geometry')
        # Motion-generated review pictures are retained at source resolution
        # by SourceCrops/route_motion_views; native detector previews are 256px.
        # Select the producer's exact format, never accept either opportunistically.
        original=(t.get('detector_model')=='motion-animal-location-v1' and
                  t['key'].startswith(('motion-animal:','motion-path-view:')))
        images=[(t['crop_seconds'],t['review_crop_box'],t['crop_jpeg'],t['key'],original)]
        for v in t.get('views',[]):
            if 'box' not in v:raise ValueError('Missing source view geometry')
            images.append((v['seconds'],v['box'],v['crop_jpeg'],t['key']+':view',False))
        for at,coordinates,jpeg_bytes,key,original in images:
            index=round(at*fps)
            if not 0<=index<count:raise ValueError('Source crop time outside recording')
            pending.setdefault(index,[]).append((coordinates,jpeg_bytes,key,original))
    def verify(index,image):
        for coordinates,jpeg_bytes,key,original in pending.get(index,[]):
            a,b,c,d=coordinates
            if any(type(n) is not int for n in (a,b,c,d)) or not 0<=a<c<=image.shape[1] or not 0<=b<d<=image.shape[0]:raise ValueError('Source crop outside recording')
            from portable_video import preview as source_preview
            crop=image[b:d,a:c];preview=crop if original else source_preview(cv2,crop)
            ok,jpeg=cv2.imencode('.jpg',preview,[cv2.IMWRITE_JPEG_QUALITY,85])
            if not ok or jpeg.tobytes()!=jpeg_bytes:raise ValueError('Source crop differs from recording: '+key)
        pending.pop(index,None)
    verify.pending=pending
    return verify
