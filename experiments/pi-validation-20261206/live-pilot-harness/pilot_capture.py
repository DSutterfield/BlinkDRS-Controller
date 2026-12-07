"""Nonintrusive live replay/publication evidence capture1.1.0,2026-12-06."""
from pathlib import Path
import json,hashlib,sqlite3,time,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-live-opt-20261206');context={}
def freeze(v):
 if isinstance(v,bytes):return {'bytes_sha256':hashlib.sha256(v).hexdigest(),'length':len(v)}
 if isinstance(v,dict):return {str(k):freeze(x)for k,x in sorted(v.items(),key=lambda x:str(x[0]))}
 if isinstance(v,(list,tuple)):return[freeze(x)for x in v]
 if v is None or isinstance(v,(str,int,float,bool)):return v
 if hasattr(v,'tolist'):return freeze(v.tolist())
 raise TypeError(type(v).__name__)
def save(path,value):path.write_text(json.dumps(freeze(value),sort_keys=True,separators=(',',':'),allow_nan=False))
def capture_error(exc):
 sample=context.pop('sample',None);v=dict(error=type(exc).__name__+': '+str(exc),utc=time.time(),sample=str(sample)if sample else None)
 try:
  if sample:(sample/'capture-failure.json').write_text(json.dumps(v))
  with(P/'capture-errors.jsonl').open('a')as f:f.write(json.dumps(v)+'\n')
 except Exception:pass
 # All instrumentation failures are observational; never escape into a job.
def safely(function,*args,**kwargs):
 try:return function(*args,**kwargs)
 except Exception as exc:capture_error(exc);return None

def install(control):
 from pc_helper_queue import Coordinator,path_in
 import pc_helper_route_transfer as route,identity_analysis as ia
 from pc_helper_wire import decode,canonical,encode_rows
 from pilot_review import review
 oldcommit=Coordinator.commit;oldreplay=route.replay;oldprepare=ia.prepare_detections
 def begin(self,data):
  packet,obs=decode(data);token=packet['token'];root=P/'samples';root.mkdir(exist_ok=True);phase=control['phase'];limit=2 if control['arm']=='candidate'else 1;sample=root/token
  candidates=[f for f in root.glob('*/sample.json')if json.loads(f.read_text())['phase']==phase and json.loads(f.read_text()).get('eligible',True)]
  with sqlite3.connect(self.db,timeout=3)as c:
   cid,raw,status=c.execute('SELECT catalog_id,manifest,status FROM pc_helper_leases WHERE token=?',(token,)).fetchone();video_path=c.execute('SELECT video_path FROM clips WHERE id=?',(cid,)).fetchone()[0]
  suitable=any(o.get('subject_type')in('Cat','Dog')for o in obs)or bool((packet.get('route_evidence')or{}).get('details'))
  if status!='accepted'and suitable and(sample.exists()or len(candidates)<limit):
   sample.mkdir(exist_ok=True);context['sample']=sample;context['cid']=cid;manifest=json.loads(raw);outgoing=self.transfer_root/'outgoing'/token
   (sample/'packet.json').write_bytes(data);save(sample/'manifest.json',manifest)
   for src,dst in((outgoing/'references.sqlite',sample/'references.sqlite'),(path_in(self.archive,video_path),sample/'video.mp4')):
    if not dst.exists():os.link(src,dst)
   save(sample/'sample.json',dict(token=token,catalog_id=cid,phase=phase,arm=control['arm'],captured_utc=time.time(),live_status=status,environment={k:v for k,v in os.environ.items()if k.startswith(('BLINK_','OPENBLAS_','OMP_','HF_','TRANSFORMERS_'))}))
 def finish(self,result):
  sample=context.get('sample')
  if not sample or result.get('status')!='accepted':return
  with sqlite3.connect(self.db,timeout=3)as c:
   c.row_factory=sqlite3.Row;rows=[dict(r)for r in c.execute('SELECT d.subject_type,d.identity_id,d.confirmed,d.confidence,d.first_seen_seconds,d.last_seen_seconds,e.detection_key,e.crop_jpeg,e.embedding,e.embedding_model,e.quality_score FROM clip_detections d LEFT JOIN identity_evidence e USING(detection_id)WHERE d.catalog_id=?ORDER BY e.detection_key,d.detection_id',(context['cid'],))]
  save(sample/'live-published.json',rows);save(sample/'live-review-state.json',review(self.db,context['cid']));save(sample/'receipt.json',result)
 def commit(self,data):
  context.clear();safely(begin,self,data)
  try:
   result=oldcommit(self,data);safely(finish,self,result);return result
  finally:context.clear()
 def record_replay(result,seconds):
  sample=context.get('sample')
  if not sample:return
  (sample/'live-replayed.json').write_bytes(canonical(encode_rows(result,True)))
  eligible=any(o.get('subject_type')in('Cat','Dog')for o in result)and seconds<=240;meta=json.loads((sample/'sample.json').read_text());meta.update(eligible=eligible,replay_seconds=seconds);save(sample/'sample.json',meta)
  if not eligible:context.pop('sample',None)
 def replay(*a,**kw):
  begun=time.monotonic();result=oldreplay(*a,**kw);safely(record_replay,result,time.monotonic()-begun);return result
 def snapshot(conn):
  sample=context.get('sample')
  if not sample:return
  from pc_helper_revisions import identity_revision
  before=identity_revision(conn);db=sample/'catalog.sqlite';timing=sample/'capture-timing.json';started=time.monotonic()
  if timing.exists():
   if json.loads(timing.read_text())['identity_revision']!=before:raise RuntimeError('Identity gallery changed; sample unqualified')
   return
  owned=not conn.in_transaction
  if owned:conn.execute('BEGIN');conn.execute('SELECT count(*) FROM sqlite_master').fetchone()
  try:
   def progress(status,remaining,total):
    if time.monotonic()-started>240:raise TimeoutError('Bounded snapshot240second limit')
   with sqlite3.connect(db)as target:conn.backup(target,pages=1024,sleep=.01,progress=progress)
  finally:
   if owned:conn.rollback()
  save(timing,dict(seconds=time.monotonic()-started,identity_revision=before))
 def prepare(conn,*a,**kw):
  safely(snapshot,conn)
  # Process-local route certificates stay entirely inside original scoring.
  return oldprepare(conn,*a,**kw)
 Coordinator.commit=commit;route.replay=replay;ia.prepare_detections=prepare
