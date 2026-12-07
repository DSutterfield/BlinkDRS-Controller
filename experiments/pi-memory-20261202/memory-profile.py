"""Profile retained packet validation using private, frozen inputs only."""
import os,sys,json,time,sqlite3,shutil,resource,argparse,hashlib,gc,ctypes
from pathlib import Path
a=argparse.ArgumentParser();a.add_argument('--mode',choices=['loaded','released','lean','full-release','full-maintain','allocator-control','bank-replay','full-banked','full-banked-reference'],required=True);a.add_argument('--cid',type=int,default=40907);args=a.parse_args()
p=Path(__file__).resolve().parent;sys.path.insert(0,str(p/'source'));run=p/('profile-'+args.mode+'-'+str(args.cid));run.mkdir(exist_ok=False)
cfg=json.loads((p/'base-config.json').read_text());cfg.update(json.loads((p/'policy.json').read_text()))
from pc_helper_background import route_environment,review_pilot_environment
os.environ.update(route_environment(cfg));os.environ.update(review_pilot_environment(cfg))
os.environ.update(BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',BLINK_SOURCE_FFMPEG=cfg['source_ffmpeg'],BLINK_POSSIBLE_ID_ZOOM='0',BLINK_SHADOW_ADJUSTMENT='0',BLINK_MOTION_PRESENCE_DISCOVERY='0')
if args.mode in('bank-replay','full-banked','full-banked-reference'):
 os.environ.update(BLINK_ROUTE_FRAME_CACHE_MB='64',BLINK_ROUTE_FRAME_SPOOL_DIR=str(p/'frame-spool'))
started=time.monotonic();stage='setup';records=[]
def rss():
 return int(next(l.split()[1]for l in Path('/proc/self/status').read_text().splitlines()if l.startswith('VmRSS:')))*1024
def mark(event,**fields):
 row=dict(utc=time.time(),elapsed=time.monotonic()-started,stage=stage,event=event,rss_bytes=rss(),maxrss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,**fields);records.append(row)
 with(run/'phases.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
 (run/'progress.json').write_text(json.dumps(row))
last_checkpoint_report=0
maintenance_poll_time=0
maintenance=None
maintenance_metrics={'calls':0,'seconds':0}
def checkpoint():
 global last_checkpoint_report,maintenance_poll_time
 if time.monotonic()-last_checkpoint_report>=10:mark('checkpoint');last_checkpoint_report=time.monotonic()
 if(p/'profile-stop').exists():raise RuntimeError((p/'profile-stop').read_text())
 if maintenance is not None and stage=='complete one-thread inference'and time.monotonic()-maintenance_poll_time>=5:
  maintenance_poll_time=time.monotonic();maintenance()
def phase(name,fn):
 global stage
 prev=stage;stage=name;mark('enter')
 try:checkpoint();return fn()
 finally:mark('exit');stage=prev
if args.mode=='allocator-control':
 exec(compile((p/'memory-allocator-control.py').read_text(),str(p/'memory-allocator-control.py'),'exec'),globals())
 raise SystemExit(0)
if args.mode=='full-maintain':
 import importlib.util
 spec=importlib.util.spec_from_file_location('memory_candidate',p/'pi_memory_worker_candidate.py');candidate=importlib.util.module_from_spec(spec);spec.loader.exec_module(candidate)
 def tracked_reclaim():
  before=rss();start=time.perf_counter();candidate.reclaim_unused_memory();seconds=time.perf_counter()-start;maintenance_metrics['calls']+=1;maintenance_metrics['seconds']+=seconds;mark('unused_heap_reclaimed',before_rss=before,cleanup_seconds=seconds)
 maintenance=candidate.InferenceMemoryMaintenance(reclaim=tracked_reclaim)
inp=p/'inputs'/str(args.cid);catalog=run/'catalog.sqlite';phase('copy private catalog',lambda:shutil.copyfile(p/'catalog-base.sqlite',catalog))
manifest=json.loads((inp/'manifest.json').read_text());video=inp/'video.mp4';refs=inp/'references.sqlite'
assert hashlib.sha256(refs.read_bytes()).hexdigest()==manifest['references_sha256']
models=None;fresh_packet=None
try:
 if args.mode not in('lean','bank-replay'):
  from identity_models import LocalModels
  from cat_proposals import CatProposalDetector,MODEL_FILE
  models=phase('load retained inference models',lambda:LocalModels(cfg['models']))
  models.cat_proposal_detector=CatProposalDetector(models.cv2,p/'source/ai-models'/MODEL_FILE)
  if args.mode not in('full-release','full-maintain','full-banked','full-banked-reference'):
   from animal_detail_models import DetailAnimalDetector,MODEL_FILE as DETAIL
   models._cat_path_detail=phase('load retained detail detector',lambda:DetailAnimalDetector(models,p/'source/ai-models'/DETAIL))
   from portable_video import Reader
   reader=Reader(video,models.cv2,checkpoint)
   try:frame=reader.read(0)
   finally:reader.close()
   phase('warm exact inference models',lambda:models.detect(frame,checkpoint))
   phase('warm detail model',lambda:models._cat_path_detail.detect(frame[:512,:512]))
   phase('warm pet embedding',lambda:models.animal_type_embedding(frame[:256,:256]))
   del frame
   mark('retained inference footprint')
  else:
   incoming=run/'inference-references.sqlite';shutil.copyfile(refs,incoming);shutil.copyfile(p/'variants-base.sqlite',run/'variants.sqlite')
   from pc_helper_client import analyze
   fresh_packet=phase('complete one-thread inference',lambda:analyze(manifest,video,incoming,models,run/'variants.sqlite',checkpoint))
   (run/'packet.json').write_bytes(fresh_packet)
  if args.mode in('released','full-release','full-maintain','full-banked','full-banked-reference'):
   stage='release inference state';before=rss()
   import importlib.util
   spec=importlib.util.spec_from_file_location('memory_candidate',p/'pi_memory_worker_candidate.py');candidate=importlib.util.module_from_spec(spec);spec.loader.exec_module(candidate)
   candidate.release_inference_state(models);models=None;mark('released',before_rss=before)
 from pc_helper_wire import decode,canonical,encode_rows
 packet,observations=decode(fresh_packet if fresh_packet is not None else(inp/'pending-result.json').read_bytes())
 import pc_helper_route_transfer,cat_path_runtime,subject_type_learning,identity_analysis,name_first_review
 def wrap(module,name,label):
  original=getattr(module,name)
  def wrapped(*a,**kw):return phase(label,lambda:original(*a,**kw))
  setattr(module,name,wrapped)
 wrap(cat_path_runtime,'replay','cat path validation')
 wrap(subject_type_learning,'load_references','load Type reference vectors')
 wrap(name_first_review,'references','load identity reference vectors')
 replayed=phase('controller route replay',lambda:pc_helper_route_transfer.replay(packet,observations,manifest,video,refs,identity_db=catalog))
 (run/'replayed.json').write_bytes(canonical(encode_rows(replayed,True)))
 with sqlite3.connect(catalog,timeout=3)as conn:
  conn.row_factory=sqlite3.Row;conn.execute('PRAGMA foreign_keys=ON');conn.execute('PRAGMA cache_size=-16384')
  prepared=phase('identity scoring',lambda:identity_analysis.prepare_detections(conn,args.cid,replayed,fingerprint=manifest['video_sha256']))
  phase('private publication',lambda:identity_analysis.publish_prepared(conn,args.cid,manifest['video_sha256'],replayed,prepared))
  rows=[]
  for row in conn.execute('SELECT d.subject_type,d.identity_id,d.confirmed,d.confidence,d.first_seen_seconds,d.last_seen_seconds,e.detection_key,e.crop_jpeg,e.embedding,e.embedding_model,e.quality_score FROM clip_detections d LEFT JOIN identity_evidence e USING(detection_id)WHERE d.catalog_id=?ORDER BY e.detection_key,d.detection_id',(args.cid,)):
   v=dict(row);jpeg=v.pop('crop_jpeg');v['crop_sha256']=hashlib.sha256(jpeg).hexdigest()if jpeg else None;rows.append(v)
  (run/'published.json').write_text(json.dumps(rows))
 out=dict(passed=True,mode=args.mode,catalog_id=args.cid,maintenance=maintenance_metrics,packet_identical_to_retained=(fresh_packet==(inp/'pending-result.json').read_bytes())if fresh_packet is not None and(inp/'pending-result.json').exists()else None,observations=len(observations),replayed=len(replayed),published=len(rows),elapsed=time.monotonic()-started,maxrss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,stages=records)
except BaseException as exc:
 import traceback
 out=dict(passed=False,mode=args.mode,catalog_id=args.cid,error=repr(exc),traceback=traceback.format_exc(),elapsed=time.monotonic()-started,stages=records)
(run/'result.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items()if k!='stages'}),flush=True)
if not out['passed']:raise SystemExit(1)








