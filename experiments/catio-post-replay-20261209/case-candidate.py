"""Read-only scoring plus rolled-back private publication; no live publication."""
from pathlib import Path
import json,os,sys,time,hashlib,sqlite3,functools,traceback
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');R=Path('/home/dan/BlinkDRS-Controller');runid=sys.argv[1];run=P/'runs'/runid;run.mkdir(parents=True,exist_ok=False);sys.path[:0]=([str(P/'candidate')]if runid.startswith('candidate')else[])+[str(R)];os.environ.update(json.loads((P/'route-flags.json').read_text()));os.environ['BLINK_ROUTE_VALIDATION_CACHE_AUDIT_DIR']='';os.environ['BLINK_PREPARED_IDENTITY_SCORING']='1';db=P/'scoring.sqlite';refs=P/'references.sqlite';out={'run_id':runid,'passed':False,'timings':{},'calls':[],'started_utc':time.time(),'harness_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()};phase='setup';start=time.monotonic();last=0

def file_sha(path):
 h=hashlib.sha256()
 with path.open('rb')as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
def save(n,v):(run/n).write_text(json.dumps(v,indent=2,allow_nan=False))
def progress(force=False):
 global last
 if force or time.monotonic()-last>4:save('progress.json',dict(utc=time.time(),phase=phase,elapsed=time.monotonic()-start,timings=out['timings']));last=time.monotonic()
def wrap(label,fn):
 @functools.wraps(fn)
 def call(*a,**k):
  global phase
  previous=phase;phase=label;progress(True);t=time.monotonic()
  try:return fn(*a,**k)
  finally:
   elapsed=time.monotonic()-t;s=out['timings'].setdefault(label,{'calls':0,'seconds':0.});s['calls']+=1;s['seconds']+=elapsed;out['calls'].append(dict(function=label,seconds=elapsed));phase=previous;progress(True)
 return call
try:
 for name,digest in json.loads((P/'candidate-hashes.json').read_text()).items():assert file_sha(P/'candidate'/name)==digest,'Candidate source changed'
 import cv2;cv2.setNumThreads(1)
 from pc_helper_wire import decode,canonical,encode_rows,sha
 from pc_helper_inputs import validate_reference_guard,reference_context,clip_context,publication_context
 import identity_analysis as identity,identity_candidates as ranking,cat_review_evidence as cats,dog_review_evidence as dogs,cat_path_runtime as paths,review_link_pilot as links,name_first_evidence as names,name_first_review as review,identity_paths as ipaths,possible_id_zoom as zoom
 scopes=[];native_scope=ranking.ScoringPreparation
 def record_scope(*a,**k):
  scope=native_scope(*a,**k);scopes.append(scope);return scope
 ranking.ScoringPreparation=record_scope
 for module,functions in [(identity,['match_identity']),(ranking,['rank_candidates']),(cats,['recommend']),(dogs,['recommend']),(paths,['qualified']),(links,['publication_sources','scoring_item']),(names,['prepare','build']),(review,['references']),(ipaths,['publish']),(zoom,['reconsider'])]:
  for f in functions:setattr(module,f,wrap(module.__name__+'.'+f,getattr(module,f)))
 cats.rank_candidates=ranking.rank_candidates
 m=json.loads((P/'manifest.json').read_text());raw=(P/'pending-result.json').read_bytes();packet,observations=decode(raw);assert packet['manifest_sha256']==sha(canonical(m));assert sha(raw)==json.loads((P/'packet-sha.json').read_text())['sha256'];assert sha((P/'video.mp4').read_bytes())==m['video_sha256'];before=json.loads((P/'snapshot-result.json').read_text())['scoring_context_sha256']
 with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)as c:
  c.row_factory=sqlite3.Row;assert publication_context(c)==before;assert clip_context(c,42669)==m['clip_context_sha256'];assert validate_reference_guard(c,42669,m['reference_guard']);assert reference_context(c,42669)==m['reference_context_sha256']
 with sqlite3.connect(refs.as_uri()+'?mode=ro',uri=True)as c:
  c.row_factory=sqlite3.Row;assert validate_reference_guard(c,42669,m['reference_guard']);assert reference_context(c,42669)==m['reference_context_sha256'];assert clip_context(c,42669)==m['clip_context_sha256']
 private_manifest=dict(m,references_sha256=file_sha(refs));out['all_reference_and_clip_contexts_exact']=True
 from pc_helper_route_transfer import replay
 phase='route_replay';progress(True);recovered=wrap('replay',replay)(packet,observations,private_manifest,P/'video.mp4',refs,identity_db=db)
 wire=canonical(encode_rows(recovered,True));out['recovered_sha256']=sha(wire);(run/'recovered.json').write_bytes(wire)
 with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=2)as c:
  c.row_factory=sqlite3.Row;out['publication_context_before']=wrap('publication_context',publication_context)(c);prepared=wrap('prepare_detections',identity.prepare_detections)(c,42669,recovered,fingerprint=m['video_sha256']);assert publication_context(c)==out['publication_context_before']
 data=canonical([dict(item=encode_rows([item],True)[0],identity_id=iid,similarity=similarity,ranks=ranks,cat_review=item.get('_cat_review'),dog_review=item.get('_dog_review'))for item,iid,similarity,ranks in prepared]);(run/'prepared.json').write_bytes(data);out['prepared_sha256']=sha(data);out['prepared_count']=len(prepared)
 with sqlite3.connect(db,timeout=2)as c:
  c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');c.execute('SAVEPOINT private_publication');wrap('publish_prepared',identity.publish_prepared)(c,42669,m['video_sha256'],recovered,prepared)
  rows=[dict(r)for r in c.execute('SELECT d.detection_id,d.identity_id,d.subject_type,d.confidence,d.first_seen_seconds,d.last_seen_seconds,d.confirmed,d.model_version,e.detection_key,e.embedding,e.embedding_model,e.quality_score,e.similarity FROM clip_detections d JOIN identity_evidence e USING(detection_id)WHERE d.catalog_id=42669 ORDER BY e.detection_key')];out['published_semantic_sha256']=sha(canonical(rows));c.execute('ROLLBACK TO private_publication');c.execute('RELEASE private_publication')
 with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)as c:
  c.row_factory=sqlite3.Row;assert publication_context(c)==before and clip_context(c,42669)==m['clip_context_sha256']and validate_reference_guard(c,42669,m['reference_guard']);assert c.execute('SELECT count(*)FROM clip_detections WHERE catalog_id=42669').fetchone()[0]==0
 assert sha((P/'video.mp4').read_bytes())==m['video_sha256'];out.update(passed=True,source_unchanged=True,private_scoring_snapshot_unchanged=True,live_catalog_not_opened=True,threads=cv2.getNumThreads())
except BaseException as e:out.update(error=type(e).__name__+': '+str(e),traceback=traceback.format_exc())
finally:
 if 'scopes'in locals():out['scoring_scopes']=[dict(x.stats,retained_sample_bytes=x.bytes,retained_heads=len(x.heads),closed=x.closed)for x in scopes]
 out.update(total_seconds=time.monotonic()-start,completed_utc=time.time());save('result.json',out);print(json.dumps({k:v for k,v in out.items()if k not in ['calls','traceback']}),flush=True)
sys.exit(0 if out['passed']else 2)
