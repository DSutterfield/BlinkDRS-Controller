"""Source-bound animal detail paths, candidate 0.3.1, 2026-11-26.
Opt-in only. Model weights, Type/identity gates and human decisions are unchanged.
"""
from pathlib import Path
from contextlib import closing
from dataclasses import dataclass
import hashlib,json,math,os,sqlite3,time
import numpy as np
FLAG='BLINK_CAT_PRESENCE_PATHS'
ISSUER=object()
@dataclass(frozen=True)
class Decision:
 issuer: object
 members: tuple
 fingerprint: str
 revision: int
 identity_id: int

def structure_summary(seq,target):
 anchor=min(seq,key=lambda r:abs(r[0]-target))[1].astype(float);a=anchor-anchor.mean();values=[];anchor_norm=np.linalg.norm(a)
 for at,im in seq:
  v=im.astype(float)-im.mean();values.append(float(np.sum(a*v)/max(1e-9,anchor_norm*np.linalg.norm(v))))
 return dict(p10=float(np.percentile(values,10)),minimum=min(values),samples=len(seq),span=seq[-1][0]-seq[0][0])

def collect(video,models,checkpoint=lambda:None,*,empty=False):
 from portable_video import Reader,preview
 from animal_detail_models import DetailAnimalDetector,MODEL_FILE
 from identity_worker import overlap
 from identity_motion_zones import permits,search_view
 from PIL import Image
 base=getattr(models,'models',models);cv2=base.cv2
 detail=getattr(base,'_cat_path_detail',None)
 reader=Reader(video,cv2,checkpoint);saved=[];started=time.monotonic()
 try:
  fps=reader.capture.get(cv2.CAP_PROP_FPS);count=int(reader.capture.get(cv2.CAP_PROP_FRAME_COUNT))
  from portable_video import plan_frames
  plan_frames(reader,sorted({0,min(count-1,round(fps*8))}))
  for at in sorted({0,min(count-1,round(fps*8))}):
   checkpoint();image=reader.read(at);h,w=image.shape[:2];size=512;items=[]
   xs=sorted(set(range(0,max(1,w-size+1),384))|{max(0,w-size)});ys=sorted(set(range(0,max(1,h-size+1),384))|{max(0,h-size)})
   for y in ys:
    for x in xs:
     checkpoint()
     if not search_view(base,[x,y,min(w,x+size),min(h,y+size)],image.shape):continue
     if time.monotonic()-started>300:raise TimeoutError('Cat path detail search incomplete')
     if detail is None:
      detail=DetailAnimalDetector(base,Path(base.model_dir if hasattr(base,'model_dir')else Path(__file__).parent/'ai-models')/MODEL_FILE);base._cat_path_detail=detail
     tensor=detail.transform(Image.fromarray(cv2.cvtColor(image[y:y+size,x:x+size],cv2.COLOR_BGR2RGB)))
     with base.torch.inference_mode():raw=detail.detector([tensor])[0]
     for label,score,box in zip(raw['labels'],raw['scores'],raw['boxes']):
      label=int(label);score=float(score)
      if label not in(1,17,18)or score<.3:continue
      a,b,c,d=box.tolist();items.append(dict(subject_type={1:'Person',17:'Cat',18:'Dog'}[label],confidence=score,box=[a+x,b+y,c+x,d+y]))
   unique=[]
   for item in sorted(items,key=lambda d:-d['confidence']):
    if any(overlap(item['box'],q['box'])>.35 for q in unique):continue
    unique.append(item)
   for d in unique:
    if not permits(base,d['box'],image.shape):continue
    a,b,c,e=map(int,d['box']);box=[max(0,a),max(0,b),min(w,c),min(h,e)];a,b,c,e=box
    if min(c-a,e-b)<16:continue
    v,m,q=base.animal_type_embedding(image[b:e,a:c]);ok,jpeg=cv2.imencode('.jpg',preview(cv2,image[b:e,a:c]),[cv2.IMWRITE_JPEG_QUALITY,85])
    if not ok:raise ValueError('Detail source JPEG failed')
    saved.append(dict(key=f'detail:{at}:{a}:{b}:{c}:{e}',subject_type=d['subject_type'],confidence=d['confidence'],first_seen_seconds=at/fps,last_seen_seconds=at/fps,crop_seconds=at/fps,box=box,first_box=box,review_crop_box=box,crop_jpeg=jpeg.tobytes(),embedding=v,embedding_model=m,quality_score=q,detector_model=detail.version,views=[]))
   if len(saved)>64:raise ValueError('Too many detail path candidates')
 finally:reader.close()
 if empty and os.environ.get('BLINK_DISTANT_SUBJECT_SEARCH')=='1':
  from motion_event_details import collect as collect_motion
  if detail is None:
   detail=DetailAnimalDetector(base,Path(base.model_dir if hasattr(base,'model_dir')else Path(__file__).parent/'ai-models')/MODEL_FILE);base._cat_path_detail=detail
  saved.extend(collect_motion(video,base,detail,checkpoint))
  if len(saved)>64:raise ValueError('Too many combined detail path candidates')
 return saved

def replay(video,tracks,data,candidates,db,cid,fingerprint,checkpoint=lambda:None):
 from portable_video import Reader
 from pc_helper_route_transfer import source_crop_validator
 from animal_review_routes import group_for,signature,eligible
 from cat_presence_policy import geometry,reachable,recover_stationary,screen_static,certify
 from subject_type_learning import load_references
 from subject_type_check import prepare_references,resolve_animal_type,rank_types
 from name_first_evidence import prepare
 from name_first_review import references
 from pc_helper_revisions import identity_revision
 from crossing_flow import trace
 import cv2
 if os.environ.get(FLAG)!='1':raise ValueError('Cat presence replay disabled')
 if hashlib.sha256(Path(video).read_bytes()).hexdigest()!=fingerprint:raise ValueError('Cat path source changed')
 from motion_event_details import validate_refinements
 validate_refinements(video,candidates,data,cv2,checkpoint)
 fps=data['fps'];count=data['count'];groups={}
 for t in tracks:
  keys=tuple(group_for(t,tracks)or[t['key']]);groups.setdefault(keys,[]).append(dict(t))
 tracks=[t for group in groups.values()for t in group]
 for t in tracks:t.pop('_review_link_keys',None);t.pop('_animal_route_certificate',None)
 validator=source_crop_validator(candidates+tracks,fps,count,cv2);at_patch={c['key']:round(c['crop_seconds']*fps)for c in candidates+tracks};patches={key:[]for key in at_patch};grays={}
 # Retain exactly the old structural samples and every original source check.
 # Dense half-size frames are needed only within a possible Unknown bridge.
 legacy=set(range(0,count,2))|set(validator.pending)|{count-1}
 patch_frames={at for at in legacy if at%max(1,round(fps*.5))<2 or at==count-1 or at in at_patch.values()}
 flow_frames=set()
 for members in groups.values():
  if len(members)!=1 or members[0].get('embedding')or members[0]['subject_type']!='Unknown':continue
  t=members[0];end=round(t['first_seen_seconds']*fps)
  carriers=[q for q in data['proposals']if 0<(end-q['frame'])/fps<=3 and geometry(q['box'],t['first_box'])[0]<=2]
  if carriers:flow_frames.update(at for at in legacy if min(q['frame']for q in carriers)<=at<=end)
 wanted=sorted(patch_frames|set(validator.pending)|flow_frames);reader=Reader(video,cv2,checkpoint)
 try:
  from portable_video import plan_frames
  plan_frames(reader,wanted)
  for at in wanted:
   checkpoint();image=reader.read(at);validator(at,image)
   if at not in patch_frames and at not in flow_frames:continue
   gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
   if at in flow_frames:grays[at]=cv2.resize(gray,(gray.shape[1]//2,gray.shape[0]//2))
   if at in patch_frames:
    for c in candidates+tracks:
     x,y,r,b=c['review_crop_box'];patches[c['key']].append((at,gray[y:b,x:r].copy()))
 finally:reader.close()
 if validator.pending:raise ValueError('Cat path source crops missing')
 structure_cache={}
 def structure(item):
  if item['key']in structure_cache:return structure_cache[item['key']]
  result=structure_summary(patches[item['key']],at_patch[item['key']]);result['span']/=fps;structure_cache[item['key']]=result;return result
 decisions={}
 with closing(sqlite3.connect(Path(db).as_uri()+'?mode=ro',uri=True))as c:
  c.row_factory=sqlite3.Row;c.execute('BEGIN');revision=identity_revision(c);model=next((t['embedding_model']for t in tracks+candidates if t.get('embedding')),None)
  if model is None:return tracks
  ref=prepare_references(load_references(db,model,cid,read_only=True));scorer=prepare(c,next(t for t in tracks+candidates if t.get('embedding')),cid,references(c,model,cid))
  for candidate in candidates:
   candidate['seconds']=candidate['crop_seconds'];candidate['resolved_type']=resolve_animal_type(ref,'Dog',candidate['embedding'],candidate['embedding_model'])
  from path_type_support import resolve as resolve_path_types
  rank=lambda t:rank_types(ref,t.get('embedding'),t.get('embedding_model'))
  resolve_path_types(list(groups.values()),candidates,data,rank)
  for keys,members in groups.items():
   views=[dict(t,seconds=t['crop_seconds'])for t in members]+[v for t in members for v in t.get('views',[])];seen=set()
   for view in sorted(views,key=lambda v:v['seconds']):
    if not view.get('embedding'):continue
    stamp=(view['seconds'],tuple(view['embedding']))
    if stamp in seen:continue
    seen.add(stamp);hit=scorer.pooled_match(view)if scorer else None
    if hit:
     if all(eligible(t)for t in members):
      decisions[keys]=hit['identity_id']
      for t in members:t['subject_type']=hit['kind']
     break
 validated=list(groups.values())
 moving=[]
 if os.environ.get('BLINK_DISTANT_SUBJECT_SEARCH')=='1' and any(c['key'].startswith('motion-detail:')for c in candidates):
  from motion_detail_paths import recover as recover_moving
  moving,moving_audit=recover_moving(video,tracks,candidates,fps,checkpoint)
  for group in moving:tracks.extend(group);validated.append(group)
 used={c['key']for group in moving for c in group}
 recovered=recover_stationary(tracks,[c for c in candidates if c['key']not in used],structure)
 for group in recovered:tracks.extend(group);validated.append(group)
 bridges=[]
 for group in list(validated):
  if len(group)!=1 or group[0].get('embedding')or group[0]['subject_type']!='Unknown':continue
  t=group[0];end=round(t['first_seen_seconds']*fps);owners=[]
  carriers=[q for q in data['proposals']if 0<(end-q['frame'])/fps<=3 and geometry(q['box'],t['first_box'])[0]<=2]
  if not carriers:continue
  indices=sorted(set(i for i in grays if min(q['frame']for q in carriers)<=i<=end)|{end}|{q['frame']for q in carriers});missing=[i for i in indices if i not in grays]
  if missing:
   reader=Reader(video,cv2,checkpoint)
   try:
    from portable_video import plan_frames
    plan_frames(reader,missing)
    for i in missing:
     checkpoint();im=reader.read(i);grays[i]=cv2.cvtColor(cv2.resize(im,(im.shape[1]//2,im.shape[0]//2)),cv2.COLOR_BGR2GRAY)
   finally:reader.close()
  frames=[grays[i]for i in indices];lookup={v:i for i,v in enumerate(indices)}
  reach=[]
  for owner in validated:
   if owner is group:continue
   views=[dict(o,seconds=o['crop_seconds'])for o in owner]+[v for o in owner for v in o.get('views',[])];last=max(views,key=lambda v:v['seconds']);seed=dict(frame=round(last['seconds']*fps),box=last['box'])
   reach.append((owner,reachable(seed,data['proposals'],max(q['frame']for q in carriers),fps)))
  for carrier in carriers:
   possible=[owner for owner,nodes in reach if id(carrier)in nodes]
   if not possible:continue
   checkpoint();f=trace(frames,lookup[carrier['frame']],carrier['box'],lookup[end],t['first_box']);r=trace(frames,lookup[end],t['first_box'],lookup[carrier['frame']],carrier['box'])
   if max(f.get('count',0),r.get('count',0))<3:continue
   for owner in possible:
    if not any(owner is v for v in owners):owners.append(owner)
   if len(owners)>1:break
  if len(owners)==1 and owners[0][0]['subject_type']in('Cat','Dog'):
   t['subject_type']=owners[0][0]['subject_type'];owners[0].append(t);validated.remove(group);bridges.append(t['key'])
 for group in validated:
  if len(group)>1:certify(group,fingerprint)
  identities={iid for keys,iid in decisions.items()if any(t['key']in keys for t in group)}
  if len(identities)==1:
   decision=Decision(ISSUER,tuple(sorted(signature(t)for t in group)),fingerprint,revision,next(iter(identities)))
   for t in group:t['_cat_path_decision']=decision
 tracks,rejected=screen_static(tracks,candidates,structure)
 from path_type_support import screen_unsupported
 tracks,unsupported=screen_unsupported(tracks,candidates,data,rank)
 if hashlib.sha256(Path(video).read_bytes()).hexdigest()!=fingerprint:raise ValueError('Cat path source changed during replay')
 return tracks

def qualified(conn,item,observations,fingerprint):
 from animal_review_routes import signature,group_for
 from pc_helper_revisions import identity_revision
 d=item.get('_cat_path_decision')
 if not isinstance(d,Decision)or d.issuer is not ISSUER or d.fingerprint!=fingerprint or d.revision!=identity_revision(conn):return None
 keys=group_for(item,observations)or[item['key']];by={t['key']:t for t in observations}
 if any(k not in by for k in keys)or tuple(sorted(signature(by[k])for k in keys))!=d.members:return None
 row=conn.execute('SELECT subject_type FROM identities WHERE identity_id=?AND active=1',(d.identity_id,)).fetchone()
 return d.identity_id if row and row[0]==item['subject_type']else None
