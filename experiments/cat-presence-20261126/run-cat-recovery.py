from pathlib import Path
from contextlib import closing
import os,sys,json,sqlite3,base64,hashlib,time,copy
P=Path(__file__).resolve().parent;R=Path('/home/dan/BlinkDRS-Controller');sys.path[:0]=[str(P),str(R)]
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PORTABLE_SOURCE='1',BLINK_SOURCE_FFMPEG=str(R/'source-renderer/ffmpeg'),BLINK_ANIMAL_REVIEW_ROUTES='1',BLINK_POSSIBLE_ID_ZOOM='0',BLINK_SHADOW_ADJUSTMENT='0',BLINK_MOTION_PRESENCE_DISCOVERY='0')
import cv2,numpy as np
cv2.setNumThreads(1)
from portable_video import Reader
from pc_helper_wire import decode
from pc_helper_route_transfer import source_crop_validator
from subject_type_check import prepare_references,resolve_animal_type
from subject_type_learning import load_references
from name_first_evidence import prepare
from name_first_review import references
from crossing_flow import trace
from offline_cat_recovery import geometry,route,recover_stationary,screen_static,certify
from identity_analysis import publish_prepared
from identity_store import get_clip_identities,assign_identity,ensure_identities
D=P/'cat-recovery-04/catalog.sqlite';D.parent.mkdir(exist_ok=True)
assert D.resolve().is_relative_to(P.resolve())
if D.exists():raise RuntimeError('Use a new private catalog per test')
with closing(sqlite3.connect('/home/dan/BlinkDVR/.deployment-checks/three-slots-20261124/catalog.sqlite'))as s,closing(sqlite3.connect(D))as d:s.backup(d)
gallery=Path('/home/dan/BlinkDVR/.deployment-checks/three-slots-20261124/catalog.sqlite');gallery_sha=hashlib.sha256(gallery.read_bytes()).hexdigest()
all_candidates=json.loads((P/'recovery-candidates.json').read_text());results=[]
for number,cid in [('263300050',39336),('263300005',39291)]:
 started=time.monotonic();video=P/'audit'/number/'original.mp4';manifest=json.loads((P/f'manifest-{cid}.json').read_text());fingerprint=hashlib.sha256(video.read_bytes()).hexdigest();assert fingerprint==manifest['video_sha256']
 packet,tracks=decode((P/f'packet-{cid}.json').read_bytes());data=packet['route_evidence']['data'];fps=data['fps'];count=data['count'];native_keys={t['key']for t in tracks}
 groups={}
 for t in tracks:groups.setdefault(tuple(t.get('_review_link_keys')or[t['key']]),[]).append(t)
 for t in tracks:t.pop('_review_link_keys',None)
 candidates=[]
 for item in all_candidates:
  if item['clip_number']!=number:continue
  c=dict(item);assert c['video_sha256']==fingerprint;c['crop_jpeg']=base64.b64decode(c['crop_jpeg']);candidates.append(c)
 extra=[dict(c,first_seen_seconds=c['seconds'],last_seen_seconds=c['seconds'],crop_seconds=c['seconds'],review_crop_box=c['box'],views=[])for c in candidates]
 validator=source_crop_validator(tracks+extra,fps,count,cv2)
 wanted=sorted(set(range(0,count,2))|set(validator.pending)|{count-1});grays={};patches={c['key']:[]for c in extra+tracks};at_patch={}
 for c in extra+tracks:at_patch[c['key']]=round(c.get('seconds',c.get('crop_seconds',c['first_seen_seconds']))*fps)
 reader=Reader(video,cv2)
 try:
  for at in wanted:
   image=reader.read(at);validator(at,image);gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY);grays[at]=cv2.resize(gray,(gray.shape[1]//2,gray.shape[0]//2))
   if at%(max(1,round(fps*.5)))<2 or at==count-1 or at in at_patch.values():
    for c in extra+tracks:
     x,y,r,b=map(round,c.get('review_crop_box',c['box']));patches[c['key']].append((at,gray[y:b,x:r].copy()))
 finally:reader.close()
 assert not validator.pending
 def structure(item):
  seq=patches[item['key']];target=at_patch[item['key']];anchor=min(seq,key=lambda r:abs(r[0]-target))[1].astype(float);a=anchor-anchor.mean();values=[]
  for at,im in seq:
   v=im.astype(float)-im.mean();values.append(float(np.sum(a*v)/max(1e-9,np.linalg.norm(a)*np.linalg.norm(v))))
  return dict(p10=float(np.percentile(values,10)),minimum=min(values),samples=len(seq),span=(seq[-1][0]-seq[0][0])/fps)
 print(number,'source verified',len(wanted),'frames',flush=True)
 with closing(sqlite3.connect('file:/home/dan/BlinkDVR/.deployment-checks/three-slots-20261124/catalog.sqlite?mode=ro',uri=True))as c:
  c.row_factory=sqlite3.Row;model=next(t['embedding_model']for t in tracks if t.get('embedding'));ref=prepare_references(load_references('/home/dan/BlinkDVR/.deployment-checks/three-slots-20261124/catalog.sqlite',model,cid,read_only=True));prepared=prepare(c,next(t for t in tracks if t.get('embedding')),cid,references(c,model,cid))
  for candidate in candidates:candidate['resolved_type']=resolve_animal_type(ref,'Dog',candidate['embedding'],candidate['embedding_model'])
  decisions={};attempts={}
  for keys,members in groups.items():
   views=[dict(t,seconds=t.get('crop_seconds',t['first_seen_seconds']))for t in members]+[v for t in members for v in t.get('views',[])];seen=set();hit=None;n=0
   for view in sorted(views,key=lambda v:v['seconds']):
    if not view.get('embedding'):continue
    stamp=(view['seconds'],tuple(view['embedding']))
    if stamp in seen:continue
    seen.add(stamp);n+=1;hit=prepared.pooled_match(view)
    if hit:break
   if hit:
    decisions[keys]=hit
    for t in members:t['subject_type']=hit['kind']
   attempts[str(keys)]=dict(scored_views=n,accepted=prepared.profiles[hit['identity_id']]['name']if hit else None)
 # Serialized baseline memberships are not capabilities: require location-chain evidence again.
 validated=[]
 for keys,members in groups.items():
  ordered=sorted(members,key=lambda t:t['first_seen_seconds']);proofs=[]
  for left,right in zip(ordered,ordered[1:]):
   views=[dict(left,seconds=left.get('crop_seconds',left['first_seen_seconds']))]+left.get('views',[]);last=max(views,key=lambda v:v['seconds']);seed=dict(frame=round(last['seconds']*fps),box=last.get('box',left['box']));target=dict(frame=round(right['first_seen_seconds']*fps),box=right['first_box']);path=route(seed,data['proposals']+[target],target,fps)
   if path is None:raise ValueError('Baseline membership lacks fresh location chain: '+str(keys))
   proofs.append(path)
  validated.append(members)
 recovered=recover_stationary(tracks,candidates,structure)
 for group in recovered:tracks.extend(group);validated.append(group)
 # Each fragment must reach exactly one physical component through consistent points.
 bridge_audit=[]
 for group in list(validated):
  if len(group)!=1 or group[0].get('embedding')or group[0]['subject_type']!='Unknown':continue
  t=group[0];end=round(t['first_seen_seconds']*fps);owners=[];support=[]
  carriers=[q for q in data['proposals']if 0<(end-q['frame'])/fps<=3 and geometry(q['box'],t['first_box'])[0]<=2]
  indices=sorted(set(i for i in grays if min([q['frame']for q in carriers]+[end])<=i<=end)|{end}|{q['frame']for q in carriers});missing=[i for i in indices if i not in grays]
  if missing:
   reader=Reader(video,cv2)
   try:
    for i in missing:
     im=reader.read(i);grays[i]=cv2.cvtColor(cv2.resize(im,(im.shape[1]//2,im.shape[0]//2)),cv2.COLOR_BGR2GRAY)
   finally:reader.close()
  frames=[grays[i]for i in indices];lookup={v:i for i,v in enumerate(indices)}
  for carrier in carriers:
   f=trace(frames,lookup[carrier['frame']],carrier['box'],lookup[end],t['first_box']);r=trace(frames,lookup[end],t['first_box'],lookup[carrier['frame']],carrier['box'])
   if max(f.get('count',0),r.get('count',0))<3:continue
   for owner in validated:
    if owner is group:continue
    views=[dict(o,seconds=o.get('crop_seconds',o['first_seen_seconds']))for o in owner]+[v for o in owner for v in o.get('views',[])];last=max(views,key=lambda v:v['seconds']);seed=dict(frame=round(last['seconds']*fps),box=last['box']);path=route(seed,data['proposals'],carrier,fps)
    if path:
     if not any(owner is v for v in owners):owners.append(owner)
     support.append(dict(owner_keys=[o['key']for o in owner],carrier_frame=carrier['frame'],forward_points=f.get('count',0),reverse_points=r.get('count',0)))
  if len(owners)==1 and owners[0][0]['subject_type']in('Cat','Dog'):
   t['subject_type']=owners[0][0]['subject_type'];owners[0].append(t);validated.remove(group)
  bridge_audit.append(dict(fragment=t['key'],owner_count=len(owners),support=support))
 # Create process-local source-bound certificates only after geometric validation.
 for group in validated:
  if len(group)>1:certify(group,fingerprint)
 tracks,rejected=screen_static(tracks,candidates,structure)
 # Policy output before confirmation, no expected-name annotation fed into detector or linker.
 audit=dict(reference_gallery='pristine Nov24 snapshot, read-only for BOTH clips; test confirmations excluded',clip_number=number,recovered_groups=[[t['key']for t in g]for g in recovered],rejected=rejected,bridge=bridge_audit,decisions=attempts,candidate_types=[dict(key=c['key'],detector=c['subject_type'],resolved=c['resolved_type'])for c in candidates])
 (P/f'cat-policy-{cid}.json').write_text(json.dumps(audit,indent=2))
 with closing(sqlite3.connect(D))as c,c:
  c.row_factory=sqlite3.Row;ensure_identities(c)
  if not c.execute('SELECT 1 FROM clips WHERE id=?',(cid,)).fetchone():
   columns=[r[1]for r in c.execute('PRAGMA table_info(clips)')];base=dict(c.execute('SELECT *FROM clips LIMIT 1').fetchone());base['id']=cid
   for name in('clip_id','blink_id','media_id','blink_media_id','video_path','thumbnail_path'):
    if name in base:base[name]=str(cid)if name not in('video_path','thumbnail_path')else str(video)
   base['sidecar_path']=None;base['local_present']=1;base['filename']=number+'-offline.mp4'
   c.execute('INSERT INTO clips('+','.join(columns)+')VALUES('+','.join('?'for _ in columns)+')',[base[n]for n in columns])
  # No current control has prior decisions in the pre-clip gallery.
  assert not c.execute('SELECT 1 FROM clip_detections WHERE catalog_id=?',(cid,)).fetchone()
  rows=[]
  for t in tracks:
   key=next((k for k in decisions if t['key']in k),None);hit=decisions.get(key);iid=hit['identity_id']if hit else None
   if iid is None and t['subject_type']=='Cat':
    for keys,h in decisions.items():
     group=next((g for g in validated if any(m['key']in keys for m in g)),[])
     if any(t is m for m in group):iid=h['identity_id'];break
   rows.append((t,iid,None,[]))
  publish_prepared(c,cid,fingerprint,tracks,rows)
 active=get_clip_identities(D,cid);cards={}
 for row in active:
  if not row.get('analysis_excluded'):cards.setdefault(row.get('path_key')or str(row['detection_id']),[]).append(row)
 audit['cards_before_review']=[dict(type=rr[0]['subject_type'],name=rr[0].get('name'),crops=len(rr))for rr in cards.values()]
 audit.update(cards=len(cards),crop_count=len(active),card_sizes=[len(v)for v in cards.values()],types=[v[0]['subject_type']for v in cards.values()])
 # Human ground truth is used ONLY after policy decisions, as review input.
 expected={'263300050':['Kushka','Jiminy','Lola'],'263300005':['Bella']}[number]
 assert len(cards)==len(expected),(number,audit)
 import identity_analysis
 def no_rescore(*args,**kwargs):raise AssertionError('Confirmation restarted scoring')
 identity_analysis.prepare_detections=no_rescore
 confirmations=[]
 for name in expected:
  remaining=[(key,rr)for key,rr in cards.items()if not all(r['confirmed']for r in rr)]
  # Locate ground truth using saved source geometry for this test assertion only.
  bykey={hashlib.sha256(f"{fingerprint}:{t['key']}".encode()).hexdigest():t for t in tracks}
  with closing(sqlite3.connect(D))as c:
   mapping={did:bykey[k]for did,k in c.execute('SELECT detection_id,detection_key FROM identity_evidence WHERE catalog_id=?',(cid,))};iid=c.execute("SELECT identity_id FROM identities WHERE name=?AND subject_type='Cat'",(name,)).fetchone()[0]
  def matches(rr):
   boxes=[mapping[r['detection_id']]['review_crop_box']for r in rr]
   if number=='263300005':return True
   if name=='Kushka':return all(b[0]>1000 for b in boxes)
   if name=='Lola':return all(b[1]<500 for b in boxes)
   return all(b[1]>500 and b[0]<1000 for b in boxes)
  choices=[(key,rr)for key,rr in remaining if matches(rr)];assert len(choices)==1,(name,choices);key,rr=choices[0]
  with closing(sqlite3.connect(D))as c:before={r[0]:tuple(r)for r in c.execute('SELECT *FROM clip_detections WHERE detection_id NOT IN('+','.join('?'for _ in rr)+')',[r['detection_id']for r in rr])}
  updated=assign_identity(D,cid,iid,'Cat',detection_id=rr[0]['detection_id'],path_key=rr[0].get('path_key'))
  assert all(r['confirmed']and r['identity_id']==iid for r in updated if r['detection_id']in{v['detection_id']for v in rr})
  with closing(sqlite3.connect(D))as c:after={r[0]:tuple(r)for r in c.execute('SELECT *FROM clip_detections WHERE detection_id NOT IN('+','.join('?'for _ in rr)+')',[r['detection_id']for r in rr])}
  assert before==after,'Confirmation changed another animal';confirmations.append(dict(name=name,confirmed_crops=len(rr),other_animals_unchanged=True))
  if name!=expected[-1]:
   with closing(sqlite3.connect(D))as c:assert not c.execute('SELECT 1 FROM clip_reviews WHERE catalog_id=?',(cid,)).fetchone(),'Review flag cleared before all paths confirmed'
  cards={}
  for r in updated:cards.setdefault(r.get('path_key')or str(r['detection_id']),[]).append(r)
 with closing(sqlite3.connect(D))as c:assert c.execute('SELECT 1 FROM clip_reviews WHERE catalog_id=?',(cid,)).fetchone()
 assert hashlib.sha256(gallery.read_bytes()).hexdigest()==gallery_sha,'Reference gallery changed'
 assert hashlib.sha256(video.read_bytes()).hexdigest()==fingerprint,'Original recording changed'
 audit.update(reference_gallery_unchanged=True,original_video_unchanged=True,confirmations=confirmations,scoring_stopped=True,seconds=time.monotonic()-started,live_writes=0)
 results.append(audit);(P/'cat-recovery-result.json').write_text(json.dumps(dict(passed=len(results)==2,completed_clips=len(results),offline_only=True,clips=results),indent=2));print(json.dumps(audit),flush=True)
