"""PRIVATE exact source suffix-cache prototype 1.0.0, 2026-12-09.
No model, frame-selection, route, Type, score or publication changes.
"""
from pathlib import Path
import json,atexit
VERSION='1.0.0'
LIMIT_BYTES=128*1024**2

def remember(scope,index,image,wanted,limit,stats):
 if index not in wanted or index in scope['frames']:return
 size=image.nbytes
 if size>limit:return
 if scope['bytes']+size>limit and scope['frames']and index<=min(scope['frames']):return
 while scope['bytes']+size>limit and scope['frames']:
  old=min(scope['frames']);scope['bytes']-=len(scope['frames'].pop(old));stats['evictions']+=1
 pixels=image.tobytes();assert len(pixels)==size
 scope['frames'][index]=pixels;scope['bytes']+=size;stats['stored_frames']+=1;stats['peak_bytes']=max(stats['peak_bytes'],scope['bytes']);assert scope['bytes']<=limit

def wanted_indices(packet,observations):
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

def install(out,wrap):
 from pc_helper_wire import decode
 import portable_video as video
 P=Path('/home/dan/BlinkDVR/.deployment-checks/water-profile-20261209');F=P/'fixtures'/str(out['catalog_id']);packet,observations=decode((F/'pending-result.json').read_bytes());wanted=wanted_indices(packet,observations)
 stats={'version':VERSION,'limit_bytes':LIMIT_BYTES,'planned_indices':len(wanted),'hits':0,'misses':0,'evictions':0,'stored_frames':0,'peak_bytes':0};out['candidate_cache']=stats
 scope=dict(path=str((F/'video.mp4').resolve()),key=None,frames={},bytes=0);token=video._endpoints.set(scope);original=video.Reader._read
 def read(self,index):
  bound=video.endpoint_scope(self)
  if bound is scope:
   if index in scope['frames']:stats['hits']+=1
   else:stats['misses']+=1
  image=original(self,index) # preserves native range, plan and source checks
  if video.endpoint_scope(self)is scope:remember(scope,index,image,wanted,LIMIT_BYTES,stats)
  return image
 video.Reader._read=read
 def cleanup():scope['frames'].clear();video._endpoints.reset(token)
 atexit.register(cleanup)
