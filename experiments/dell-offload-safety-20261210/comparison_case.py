"""Private capability roundtrip qualification1.0.1,2026-12-10; no live claims/publication."""
from pathlib import Path
import os,sys,json,time,sqlite3,hashlib,traceback,contextlib
if os.environ.get('BLINK_PRIVATE_JOB_GATE'):
 gate=Path(os.environ['BLINK_PRIVATE_JOB_GATE']);deadline=time.time()+30
 while not gate.exists():
  if time.time()>deadline:raise TimeoutError('Private job admission deadline')
  time.sleep(.05)
 admission=json.loads(gate.read_text());assert admission['pid']==os.getpid()and admission['expires']>time.time()and admission['job_assigned']is True
P=Path(__file__).resolve().parent
if os.name=='nt':
 R=Path(os.environ['LOCALAPPDATA'])/'BlinkDRS/DellBenchmark/runtime/source';sys.path[:0]=[str(R.parent/'lib'),str(R.parent/'http')]
else:R=Path('/home/dan/BlinkDRS-Controller')
mode=sys.argv[1];assert mode=='baseline';sys.path[:0]=([str(P/'candidate')]if mode!='baseline'else[])+[str(R)]
flags=json.loads((P/'route-flags.json').read_text());flags.update(BLINK_ROUTE_VALIDATION_CACHE_ENCODING='zlib1'if mode=='candidate'else'raw',BLINK_PREPARED_TYPE_REFERENCES='1'if mode=='candidate'else'0',BLINK_ROUTE_VALIDATION_CACHE_AUDIT_DIR='')
if os.name=='nt':flags.update(BLINK_SOURCE_FFMPEG=str(R.parent/'ffmpeg/ffmpeg.exe'),BLINK_ROUTE_FRAME_SPOOL_DIR=str(P/'frame-spool'))
else:flags['BLINK_ROUTE_FRAME_SPOOL_DIR']=str(P/'frame-spool')
os.environ.update(flags)
import cv2,zlib
cv2.setNumThreads(1)
from pc_helper_route_transfer import replay
from identity_analysis import prepare_detections,publish_prepared
from pc_helper_wire import decode,canonical,encode_rows,sha
from pc_helper_inputs import publication_context,clip_context,reference_context,validate_reference_guard
if '--selftest'in sys.argv:
 assert cv2.getNumThreads()==1;print(json.dumps({'passed':True,'mode':mode,'opencv_threads':1,'zlib':zlib.ZLIB_VERSION}),flush=True);sys.exit(0)
cid=int(sys.argv[2]);runid=sys.argv[3];F=Path(os.environ['BLINK_PRIVATE_FIXTURE_ROOT']);C=F/str(cid);run=P/'runs'/runid;run.mkdir(parents=True,exist_ok=False);db=P/'scoring.sqlite';out={'mode':mode,'catalog_id':cid,'passed':False,'started_utc':time.time(),'harness_sha256':sha(Path(__file__).read_bytes())};start=time.monotonic()
def ro():
 c=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True,timeout=2);c.row_factory=sqlite3.Row;return contextlib.closing(c)
def rows_hash(c,dids):
 import re
 result={}
 def value(v):return {'bytes_sha256':sha(v),'bytes':len(v)}if isinstance(v,bytes)else v
 for table, in c.execute("SELECT name FROM sqlite_master WHERE type='table'AND name NOT LIKE 'sqlite_%'ORDER BY name"):
  assert re.fullmatch('[A-Za-z_][A-Za-z0-9_]*',table);cols=[r[1]for r in c.execute('PRAGMA table_info('+table+')')]
  if 'detection_id'in cols:where='detection_id IN('+','.join('?'for _ in dids)+')';args=dids
  elif 'catalog_id'in cols:where='catalog_id=?';args=(cid,)
  else:continue
  rows=[{k:value(r[k])for k in r.keys()if k not in('created_at','updated_at')}for r in c.execute('SELECT *FROM '+table+' WHERE '+where,args)]
  result[table]=sorted(rows,key=lambda r:canonical(r))
 (run/'publication-values.json').write_bytes(canonical(result))
 return sha(canonical(result))
native_connect=sqlite3.connect
def private_connect(*args,**kwargs):
 assert 'blink_catalog.db'not in str(args[0]),'Live catalog cannot be a shadow target'
 return native_connect(*args,**kwargs)
sqlite3.connect=private_connect
try:
 m=json.loads((C/'manifest.json').read_text());raw=(C/'pending-result.json').read_bytes();packet,observations=decode(raw);assert packet['manifest_sha256']==sha(canonical(m));assert sha((C/'video.mp4').read_bytes())==m['video_sha256'];out['packet_sha256']=sha(raw)
 with ro()as c:
  before=publication_context(c);assert clip_context(c,cid)==m['clip_context_sha256']and reference_context(c,cid)==m['reference_context_sha256']and validate_reference_guard(c,cid,m['reference_guard']);assert c.execute('SELECT count(*)FROM clip_detections WHERE catalog_id=?',(cid,)).fetchone()[0]==0
 private=dict(m,references_sha256=sha((C/'references.sqlite').read_bytes()));out['fixture_verification_seconds']=time.monotonic()-start
 # Read and charge the cache exactly as the production replay does; no profiler.
 import portable_video as pv
 scopes=[];native_scope=pv.validation_frames
 @contextlib.contextmanager
 def measured_cache(*args,**kwargs):
  with native_scope(*args,**kwargs)as scope:
   if scope is not None:scopes.append(scope)
   yield scope
 pv.validation_frames=measured_cache
 def analyze():
  t=time.monotonic();recovered=replay(packet,observations,private,C/'video.mp4',C/'references.sqlite',identity_db=db);out['replay_seconds']=time.monotonic()-t
  from handoff_boundary import capture_capabilities,restore,issue,seal,open_response
  caps=capture_capabilities(recovered,m['video_sha256']);(run/'capabilities.json').write_bytes(canonical(caps))
  with ro()as c:
   binding=dict(packet=sha(raw),manifest=sha(canonical(m)),publication_context=publication_context(c),source=m['video_sha256'])
   challenge=issue(binding,time.time());key=os.urandom(32)
   body=open_response(seal(challenge,encode_rows(recovered,True),caps,key),challenge,binding,key,time.time())
   restored=restore(body,packet,c,m['video_sha256'])
   assert canonical(encode_rows(restored,True))==canonical(encode_rows(recovered,True))
  out['capability_groups']=len(caps['groups']);out['capability_decisions']=len(caps['decisions'])
  with ro()as c:
   t=time.monotonic();prepared=prepare_detections(c,cid,recovered,fingerprint=m['video_sha256']);out['prepare_seconds']=time.monotonic()-t;assert publication_context(c)==before
  with ro()as c:
   restored_prepared=prepare_detections(c,cid,restored,fingerprint=m['video_sha256'])
  def packed(values):return canonical([dict(item=encode_rows([item],True)[0],identity_id=iid,similarity=similarity,ranks=ranks,cat_review=item.get('_cat_review'),dog_review=item.get('_dog_review'))for item,iid,similarity,ranks in values])
  out['restored_preparation_exact']=packed(restored_prepared)==packed(prepared)
  assert out['restored_preparation_exact'],'Private capability transport changed native preparation'
  (run/'recovered-values.json').write_bytes(canonical(encode_rows(recovered,True)));out['recovered_sha256']=sha(canonical(encode_rows(recovered,True)));out['prepared_sha256']=sha(canonical([dict(item=encode_rows([item],True)[0],identity_id=iid,similarity=similarity,ranks=ranks,cat_review=item.get('_cat_review'),dog_review=item.get('_dog_review'))for item,iid,similarity,ranks in prepared]));out['recovered_count']=len(recovered);out['prepared_count']=len(prepared);(run/'prepared-values.json').write_bytes(canonical([dict(item=encode_rows([item],True)[0],identity_id=iid,similarity=similarity,ranks=ranks,cat_review=item.get('_cat_review'),dog_review=item.get('_dog_review'))for item,iid,similarity,ranks in prepared]))
  with contextlib.closing(sqlite3.connect(db,timeout=2))as c:
   c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');c.execute('SAVEPOINT private_publication');publish_prepared(c,cid,m['video_sha256'],recovered,prepared);dids=[r[0]for r in c.execute('SELECT detection_id FROM clip_detections WHERE catalog_id=?',(cid,))];out['publication_sha256']=rows_hash(c,dids);c.execute('ROLLBACK TO private_publication');c.execute('RELEASE private_publication')
  with contextlib.closing(sqlite3.connect(db,timeout=2))as c:
   c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');c.execute('SAVEPOINT restored_publication');publish_prepared(c,cid,m['video_sha256'],restored,restored_prepared);dids=[r[0]for r in c.execute('SELECT detection_id FROM clip_detections WHERE catalog_id=?',(cid,))];digest=rows_hash(c,dids);c.execute('ROLLBACK TO restored_publication');c.execute('RELEASE restored_publication')
  out['restored_publication_exact']=digest==out['publication_sha256'];assert out['restored_publication_exact'],'Private capability transport changed native publication'
 if mode=='candidate':
  from type_reference_preparation import scoped_type_references
  scoped_type_references(analyze)()
  import type_reference_preparation as tp
  out['reference_cache_stats']=tp.last_stats
 else:analyze()
 with ro()as c:
  assert publication_context(c)==before and clip_context(c,cid)==m['clip_context_sha256']and validate_reference_guard(c,cid,m['reference_guard']);assert c.execute('SELECT count(*)FROM clip_detections WHERE catalog_id=?',(cid,)).fetchone()[0]==0
 out.update(passed=True,opencv_threads=cv2.getNumThreads(),publication_context_sha256=before,cache_stats=[s.stats for s in scopes],live_catalog_not_opened=True)
except BaseException as e:out.update(error=repr(e),traceback=traceback.format_exc())
finally:
 if os.name!='nt':
  import resource
  out['process_rss_peak_mib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
 out.update(total_seconds=time.monotonic()-start,finished_utc=time.time());(run/'result.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items()if k!='traceback'}),flush=True)
sys.exit(0 if out['passed']else 2)
