"""Type-only consistency for existing native observations, before broad search.

Never discovers an animal, changes crop/ID features, publishes a link, or learns
from a guessed Type. Motion certificates are consumed only for Type evidence.
"""
import copy,hashlib,math,time
from pathlib import Path


def _ranks(answer,kind,strong=False):
    rows=answer.get('type_ranks',[])
    if answer.get('person_veto') or answer.get('quality_score',0)<.2 or len(rows)!=3:return False
    top=rows[0];support=top.get('independent_similarities',[])
    if top['subject_type']!=kind or len(support)<2 or support[1]<.5:return False
    if strong:return top['score']>=.75 and top['score']-rows[1]['score']>=.3
    return (answer.get('animal_supported',False) and top['score']-rows[1]['score']>=.15)


def apply_verified_types(tracks,recovered,presence,fingerprint):
    """Copy only Type from a validated route and two supported source views."""
    from animal_review_routes import eligible,valid,bound
    by_key={t['key']:t for t in tracks};outputs={t['key']:t for t in recovered};changes=[];result=[]
    def area(t):
        a,b,c,d=t['review_crop_box'];return max(0,c-a)*max(0,d-b)
    for original in tracks:
        chosen=outputs.get(original['key']);kind=chosen.get('subject_type')if chosen else None
        if not eligible(original) or kind not in ('Cat','Dog') or kind==original['subject_type']:
            result.append(original);continue
        keys=chosen.get('_review_link_keys',[])
        if not 2<=len(keys)<=16 or len(set(keys))!=len(keys) or any(k not in by_key or k not in outputs for k in keys):
            result.append(original);continue
        if not all(eligible(by_key[k])for k in keys):
            result.append(original);continue
        group=[outputs[k]for k in keys]
        if not valid(group) or not all(bound(t,fingerprint)for t in group):
            result.append(original);continue
        if any(outputs[k]['crop_jpeg']!=by_key[k]['crop_jpeg']or
               outputs[k]['review_crop_box']!=by_key[k]['review_crop_box']or
               outputs[k]['crop_seconds']!=by_key[k]['crop_seconds']for k in keys):
            result.append(original);continue
        sources=[by_key[k]for k in keys];largest=max(map(area,sources))
        answer=presence(original['crop_jpeg'])
        if not _ranks(answer,kind):
            result.append(original);continue
        anchor=[];own_time=original['crop_seconds'];own_hash=hashlib.sha256(original['crop_jpeg']).digest()
        for t in sources:
            if (t['key']==original['key'] or area(t)<largest*.25 or
                    abs(t['crop_seconds']-own_time)<.5 or
                    hashlib.sha256(t['crop_jpeg']).digest()==own_hash):continue
            if _ranks(presence(t['crop_jpeg']),kind,strong=True):anchor.append(t['key'])
        if not anchor:
            result.append(original);continue
        result.append(dict(original,subject_type=kind))
        changes.append(dict(key=original['key'],before=original['subject_type'],after=kind,anchors=anchor))
    return result,changes


def finalize_types(video,tracks,models,checkpoint=lambda:None):
    from animal_review_routes import eligible,recover
    from animal_route_runtime import presence_reader
    from identity_video_decode import ExactFrameReader
    from review_link_pilot import CheckpointAborted,PilotBudgetExceeded
    start=time.monotonic();sources=[t for t in tracks if eligible(t)]
    kinds={t['subject_type']for t in sources}
    if not 2<=len(sources)<=16 or kinds in ({'Cat'},{'Dog'}):return tracks,dict(skipped='no unresolved native Type group')
    if any(not isinstance(t.get('crop_seconds'),(int,float)) or not math.isfinite(t['crop_seconds']) or len(t.get('review_crop_box',[]))!=4 for t in sources):return tracks,dict(skipped='missing native geometry')
    if getattr(models,'cv2',None) is None:return tracks,dict(skipped='native video interface unavailable')
    reader=None
    try:
        checkpoint();reader=ExactFrameReader(video,models.cv2,checkpoint)
        fps=reader.capture.get(models.cv2.CAP_PROP_FPS);count=int(reader.capture.get(models.cv2.CAP_PROP_FRAME_COUNT))
        reader.close();reader=None
        if not math.isfinite(fps)or fps<=0 or not 1<=count<=fps*15:return tracks,dict(skipped='outside bounded native Type duration')
        base=getattr(models,'models',models);proposals=[]
        # These are existing CNN locations, not independent new detector votes.
        for row in getattr(base,'_route_observed_bodies',[]):
            if row.get('subject_type')in('Cat','Dog') and row.get('confidence',0)>=.35:
                proposals.append(dict(row,proposal_source='type-only-native-location'))
        if len(proposals)>256:return tracks,dict(skipped='native location bound exceeded')
        presence=presence_reader(models);fingerprint=hashlib.sha256(Path(video).read_bytes()).hexdigest()
        recovered,audit=recover(video,copy.deepcopy(tracks),dict(fps=fps,count=count,proposals=proposals),presence,models.cv2,checkpoint,budget=90.)
        if audit.get('abstained')or audit.get('disabled'):return tracks,dict(abstained=audit.get('abstained','disabled'),seconds=time.monotonic()-start)
        if hashlib.sha256(Path(video).read_bytes()).hexdigest()!=fingerprint:raise ValueError('Native Type source changed')
        result,changes=apply_verified_types(tracks,recovered,presence,fingerprint)
        return result,dict(changes=changes,seconds=time.monotonic()-start,routes=audit.get('routes',0),new_observations=0,identity_links_created=False)
    except CheckpointAborted:raise
    except (ValueError,OSError,PilotBudgetExceeded)as error:
        return tracks,dict(abstained=str(error),seconds=time.monotonic()-start)
    finally:
        if reader is not None:reader.close()
