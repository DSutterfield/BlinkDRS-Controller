"""Private hardened frame-cache qualification 1.0.0, 2026-12-09; no publication."""
from pathlib import Path
import os,sys,time,json,functools,traceback,sqlite3,hashlib,collections,signal
P=Path('/home/dan/BlinkDVR/.deployment-checks/frame-cache-pilot-20261209');cid=int(sys.argv[1]);runid=sys.argv[2];arm=sys.argv[3]if len(sys.argv)>3 else'baseline';F=P/'fixtures'/str(cid);run=P/'runs'/runid;run.mkdir(parents=True,exist_ok=False);refs=P/'frozen-references.sqlite';source=Path('/home/dan/BlinkDRS-Controller');sys.path[:0]=[str(P/'candidate'),str(source)]
for relative,expected in json.loads((P/'qualification-candidate-hashes.json').read_text()).items():
 assert hashlib.sha256((P/relative).read_bytes()).hexdigest()==expected,'Qualification source changed'
from pc_helper_background import route_environment,review_pilot_environment
cfg=json.loads((source/'.pi-standby-policy.json').read_text());os.environ.update(route_environment(cfg));os.environ.update(review_pilot_environment(cfg));os.environ.update(json.loads(Path('/home/dan/BlinkDVR/.deployment-checks/route-long-20261209/dell-route-flags.json').read_text()));os.environ.update(BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',BLINK_SOURCE_FFMPEG=cfg['source_ffmpeg'],BLINK_ROUTE_FRAME_CACHE_MB='64',BLINK_ROUTE_MOTION_CACHE_MB='512',BLINK_ROUTE_LAZY_MOTION_SPILL='1',BLINK_ROUTE_SOURCE_IO_SECONDS='120',BLINK_ROUTE_REPLAY_SECONDS='180',BLINK_ROUTE_FRAME_SPOOL_DIR=str(run/'frames'))
start=time.monotonic();phase='setup';timings={};trace_calls=[];readers={};budgets=[];out={'version':'1.0.0','date_updated':'2026-12-09','catalog_id':cid,'run_id':runid,'arm':arm,'passed':False,'no_publication':True};flow_shapes=collections.Counter();last_progress=0

def save(name,value):(run/name).write_text(json.dumps(value,indent=2,allow_nan=False))
def progress(force=False):
 global last_progress
 if force or time.monotonic()-last_progress>5:
  save('progress.json',dict(utc=time.time(),phase=phase,elapsed=time.monotonic()-start,timings=timings,trace_calls=len(trace_calls)));last_progress=time.monotonic()
def wrap(label,fn,*,stage=None):
 @functools.wraps(fn)
 def call(*a,**k):
  global phase
  old=phase
  if stage:phase=stage;progress(True)
  key=phase+':'+label;t=time.monotonic()
  try:return fn(*a,**k)
  finally:
   v=timings.setdefault(key,dict(calls=0,seconds=0.));v['calls']+=1;v['seconds']+=time.monotonic()-t
   if stage:progress(True)
   phase=old
 return call
try:
 import cv2;cv2.setNumThreads(1)
 import animal_review_routes as routes,route_motion_points as motion,route_frame_store as stores,route_motion_views as views,route_association_budget as clock,cat_path_runtime as detail,portable_video as video,name_first_evidence as name,subject_type_check as types,subject_type_learning as learning,identity_candidates as candidates,crossing_flow as crossing,identity_analysis as identity
 from pc_helper_wire import decode,canonical,encode_rows,sha
 from pc_helper_inputs import validate_reference_guard,reference_context,clip_context
 from pc_helper_route_transfer import replay
 for module,names in [(routes,['mergeable','separated','can_join']),(motion,['support']),(views,['recover']),(crossing,['trace']),(types,['prepare_references','rank_types','resolve_animal_type']),(learning,['load_references']),(name,['prepare']),(candidates,['rank_candidates'])]:
  for n in names:setattr(module,n,wrap(module.__name__+'.'+n,getattr(module,n)))
 import numpy as np
 np.linalg.solve=wrap('linalg.solve',np.linalg.solve)
 old_trace=motion.trace
 def trace(*a,**k):
  t=time.monotonic();entry=dict(phase=phase,seed=int(a[1]),box=list(a[2]));trace_calls.append(entry)
  try:
   history=old_trace(*a,**k);entry['frames']=len(history);return history
  finally:entry['seconds']=time.monotonic()-t;progress()
 motion.trace=wrap('motion.trace',trace)
 flow=cv2.calcOpticalFlowPyrLK
 def optical(*a,**k):
  flow_shapes[phase+':'+str(a[0].shape)+':'+str(len(a[2]))]+=1
  return flow(*a,**k)
 cv2.calcOpticalFlowPyrLK=wrap('optical_flow',optical)
 restart=clock.AssociationBudget.restart
 def begin_clock(self):budgets.append(self);return restart(self)
 clock.AssociationBudget.restart=begin_clock
 native_recover=routes.recover
 def recover(*a,**k):
  try:return native_recover(*a,**k)
  finally:
   if budgets:out['route_clock_at_return']=budgets[-1].elapsed()
 routes.recover=wrap('route.total',recover,stage='route')
 detail.replay=wrap('detail.total',detail.replay,stage='detail')
 identity.prepare_detections=wrap('publication.prepare',identity.prepare_detections,stage='scoring')
 old_init=video.Reader.__init__;old_read=video.Reader._read;old_start=video.Reader._start
 def reader_init(self,*a,**k):
  old_init(self,*a,**k);self._profile_reader_id=len(readers);readers[self._profile_reader_id]=dict(phase=phase,requests=[],starts=0)
 def reader_read(self,index):
  readers[self._profile_reader_id]['requests'].append(index);return old_read(self,index)
 def reader_start(self):readers[self._profile_reader_id]['starts']+=1;return old_start(self)
 video.Reader.__init__=wrap('reader.init',reader_init);video.Reader._read=wrap('reader.read',reader_read);video.Reader._start=wrap('reader.decoder_start',reader_start)
 stores.ExactFrameMap.__getitem__=wrap('frame_bank.read',stores.ExactFrameMap.__getitem__)
 close=stores.FrameStores.__exit__
 def close_banks(self,*a):
  out['frame_banks']=[dict(frames=len(b),loads=b.loads,writes=b.writes,written_bytes=b.written_bytes,peak_cache_bytes=b.peak_cache_bytes)for b in self.banks];return close(self,*a)
 stores.FrameStores.__exit__=close_banks
 manifest=json.loads((F/'manifest.json').read_text());raw=(F/'pending-result.json').read_bytes();packet,observations=decode(raw);out['packet_sha256']=sha(raw)
 assert sha((F/'video.mp4').read_bytes())==manifest['video_sha256']
 reference_sha=sha(refs.read_bytes())
 with sqlite3.connect(refs.as_uri()+'?mode=ro',uri=True)as c:
  c.row_factory=sqlite3.Row;assert validate_reference_guard(c,cid,manifest['reference_guard']);assert reference_context(c,cid)==manifest['reference_context_sha256'];assert clip_context(c,cid)==manifest['clip_context_sha256']
 out['reference_guard_exact']=True;out['clip_context_exact']=True;out['private_snapshot_sha256']=reference_sha;out['original_snapshot_file_hash_exact']=reference_sha==manifest['references_sha256']
 private_manifest=dict(manifest,references_sha256=reference_sha)
 os.environ['BLINK_ROUTE_VALIDATION_CACHE_MB']='128'if arm=='hardened'else'0'
 os.environ['BLINK_ROUTE_REPLAY_SECONDS']='240'if cid==42069 else'180'
 import pc_helper_route_transfer as transfer
 audit=transfer._cache_audit
 def capture_audit(packet,manifest,metrics,started,error):
  out['hardened_cache']=dict(metrics);return audit(packet,manifest,metrics,started,error)
 transfer._cache_audit=capture_audit
 phase='replay_setup';progress(True);t=time.monotonic();recovered=replay(packet,observations,private_manifest,F/'video.mp4',refs,identity_db=refs);out['replay_seconds']=time.monotonic()-t
 wire=canonical(encode_rows(recovered,True));(run/'recovered.json').write_bytes(wire);out['recovered_sha256']=sha(wire);out['retained_observations_exact']=wire==canonical(encode_rows(observations,True));out['observations']=len(recovered)
 phase='scoring';progress(True)
 with sqlite3.connect(refs.as_uri()+'?mode=ro',uri=True)as c:
  c.row_factory=sqlite3.Row;prepared=identity.prepare_detections(c,cid,recovered,fingerprint=manifest['video_sha256'])
 scores=[dict(item=encode_rows([item],True)[0],identity_id=iid,similarity=similarity,ranks=ranks,cat_review=item.get('_cat_review'),dog_review=item.get('_dog_review'))for item,iid,similarity,ranks in prepared]
 score_data=canonical(scores);(run/'prepared.json').write_bytes(score_data);out['prepared_sha256']=sha(score_data);out['prepared_count']=len(scores);assert sha(refs.read_bytes())==reference_sha;out.update(passed=True,reference_file_unchanged=True,source_unchanged=sha((F/'video.mp4').read_bytes())==manifest['video_sha256'],threads=cv2.getNumThreads())
except BaseException as e:out.update(error=type(e).__name__+': '+str(e),traceback=traceback.format_exc())
finally:
 out.update(total_seconds=time.monotonic()-start,timings=timings,traces=trace_calls,flow_shapes=dict(flow_shapes),readers=list(readers.values()),completed_utc=time.time());save('result.json',out);print(json.dumps({k:v for k,v in out.items()if k not in ['traces','readers','traceback','flow_shapes']}),flush=True)
sys.exit(0 if out['passed']else 2)
