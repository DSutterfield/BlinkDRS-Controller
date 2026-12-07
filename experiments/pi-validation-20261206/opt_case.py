"""Isolated one-thread validation stage optimization comparison 1.0.3, 2026-12-06."""
import os,sys,json,time,shutil,sqlite3,hashlib,functools,importlib,traceback
from pathlib import Path
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-opt-20261206-v4');arm=sys.argv[1];assert arm in('baseline','candidate','reference','repeat');cid=int(sys.argv[2]);run=P/arm/str(cid);run.mkdir(exist_ok=False)
sys.path.insert(0,str(P/'source')if arm in('candidate','repeat')else str(P/'reference-source')if arm=='reference'else'/home/dan/BlinkDRS-Controller')
cfg=json.loads(Path('/home/dan/.local/share/BlinkDRS/pc-helper/config.json').read_text());cfg.update(json.loads(Path('/home/dan/BlinkDRS-Controller/.pi-standby-policy.json').read_text()))
from pc_helper_background import route_environment,review_pilot_environment
os.environ.update(route_environment(cfg));os.environ.update(review_pilot_environment(cfg))
(run/'frames').mkdir()
os.environ.update(BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',BLINK_SOURCE_FFMPEG=cfg['source_ffmpeg'],BLINK_PI_REPLAY_FRAME_CACHE='1'if arm in('candidate','repeat')else'0',BLINK_ROUTE_FRAME_CACHE_MB='64',BLINK_ROUTE_MOTION_CACHE_MB='64'if arm=='baseline'else'512',BLINK_ROUTE_LAZY_MOTION_SPILL='1'if arm in('candidate','repeat')else'0',BLINK_ROUTE_FRAME_SPOOL_DIR=str(run/'frames'),BLINK_POSSIBLE_ID_ZOOM='0',BLINK_SHADOW_ADJUSTMENT='0',BLINK_MOTION_PRESENCE_DISCOVERY='0')
times={}
def timed(label,fn):
 @functools.wraps(fn)
 def wrapped(*args,**kwargs):
  wall=time.perf_counter();cpu=time.process_time()
  try:return fn(*args,**kwargs)
  finally:
   v=times.setdefault(label,dict(calls=0,wall_seconds=0.,cpu_seconds=0.));v['calls']+=1;v['wall_seconds']+=time.perf_counter()-wall;v['cpu_seconds']+=time.process_time()-cpu
 return wrapped
def patch(module,name,label):
 m=importlib.import_module(module);setattr(m,name,timed(label,getattr(m,name)))
start=time.monotonic();out=dict(catalog_id=cid,arm=arm,passed=False,scope='private frozen-input replay/scoring/publication, not live lease RPC');stage='setup'
try:
 corpus=Path('/home/dan/BlinkDVR/.deployment-checks/dell-profile-20261206/corpus');row=next(r for r in json.loads((corpus/'corpus.json').read_text())['clips']if r['catalog_id']==cid)
 manifest=json.loads((corpus/f'inputs/{cid}/manifest.json').read_text());video=corpus/f'inputs/{cid}/video.mp4';refs=run/'references.sqlite';shutil.copyfile(corpus/row['references'],refs)
 catalog=run/'catalog.sqlite';shutil.copyfile('/home/dan/BlinkDVR/.deployment-checks/pi-memory-20261202/catalog-base.sqlite',catalog)
 assert catalog.resolve().is_relative_to(P)
 from opt_review import review
 from pc_helper_wire import decode,canonical,encode_rows
 packet,observations=decode((Path('/home/dan/BlinkDVR/.deployment-checks/dell-profile-20261206')/f'packet-{cid}.json').read_bytes())
 import cv2;cv2.setNumThreads(1)
 for mod,name,label in [('subject_type_learning','load_references','load_type_references'),('subject_type_check','prepare_references','prepare_type_references'),('subject_type_check','rank_types','type_ranking'),('animal_review_routes','recover','route_recovery_inclusive'),('cat_path_runtime','replay','detail_path_replay'),('identity_analysis','prepare_detections','identity_scoring'),('identity_analysis','publish_prepared','publication')]:patch(mod,name,label)
 import pc_helper_route_transfer as route
 factory=route.source_crop_validator
 def validator_factory(*a,**kw):return timed('source_crop_checks',factory(*a,**kw))
 route.source_crop_validator=validator_factory
 replay=timed('replay_total',route.replay)
 from identity_analysis import prepare_detections,publish_prepared
 import route_frame_store as stores
 old_exit=stores.FrameStores.__exit__
 def store_exit(self,*args):
  out.setdefault('frame_banks',[]).extend(dict(loads=b.loads,frames=len(b),peak_cache_bytes=b.peak_cache_bytes,writes=getattr(b,'writes',None),written_bytes=getattr(b,'written_bytes',None),files=len(list(b.root.glob('*.gray'))))for b in self.banks)
  return old_exit(self,*args)
 stores.FrameStores.__exit__=store_exit
 if arm in('candidate','repeat'):
  import replay_frame_cache as fc
  old_close=fc.FrameCache.close
  def frame_close(self):
   out['original_frame_cache']=dict(hits=self.hits,stored=self.stored,disk_bytes=self.disk_bytes,hot_bytes=self.hot_bytes)
   return old_close(self)
  fc.FrameCache.close=frame_close
 stage='replay';replayed=replay(packet,observations,manifest,video,refs,identity_db=catalog)
 encoded=canonical(encode_rows(replayed,True));(run/'replayed.json').write_bytes(encoded)
 stage='scoring/publication'
 with sqlite3.connect(catalog,timeout=3)as c:
  c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA cache_size=-16384')
  prepared=prepare_detections(c,cid,replayed,fingerprint=manifest['video_sha256']);publish_prepared(c,cid,manifest['video_sha256'],replayed,prepared)
  rows=[]
  for row in c.execute('SELECT d.subject_type,d.identity_id,d.confirmed,d.confidence,d.first_seen_seconds,d.last_seen_seconds,e.detection_key,e.crop_jpeg,e.embedding,e.embedding_model,e.quality_score FROM clip_detections d LEFT JOIN identity_evidence e USING(detection_id)WHERE d.catalog_id=?ORDER BY e.detection_key,d.detection_id',(cid,)):
   v=dict(row);crop=v.pop('crop_jpeg');v['crop_sha256']=hashlib.sha256(crop).hexdigest()if crop else None;rows.append(v)
 (run/'published.json').write_text(json.dumps(rows))
 (run/'review-state.json').write_text(json.dumps(review(catalog,cid)))
 if cid in(40906,40907):
  old=Path('/home/dan/BlinkDVR/.deployment-checks/dell-benchmark-20261205')/f'replay-{cid}'
  out['replayed_control_exact']=encoded==(old/'replayed.json').read_bytes()
  out['published_control_exact']=rows==json.loads((old/'published.json').read_text())
  assert out['replayed_control_exact']and out['published_control_exact'],'Profiled output differs from uninstrumented Pi control'
 out.update(passed=True,opencv_threads=cv2.getNumThreads(),observations=len(observations),published=len(rows))
except BaseException:out.update(error=traceback.format_exc(),stage=stage)
out.update(total_seconds=time.monotonic()-start,timings=times);(run/'result.json').write_text(json.dumps(out,indent=2));print(json.dumps(out),flush=True)
if not out['passed']:raise SystemExit(1)









