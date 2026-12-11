"""Private reference-copy equivalence; one bounded preparation, no NN models."""
from pathlib import Path
from urllib.request import urlopen
import os,sys,time,json,sqlite3,hashlib,traceback,importlib.util,types,contextlib
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');F=Path('/home/dan/BlinkDVR/.deployment-checks/pi-validation-queue-20261210');R=Path('/home/dan/BlinkDRS-Controller');sys.path.insert(0,str(R));started=time.time();last=0;samples=[];out={'passed':False,'started_utc':started};fatal=None
def probe():
 global last,fatal
 now=time.time()
 if now-started>240:fatal='Private reference deadline';return 1
 if now-last<3:return 0
 last=now;row={'utc':now,'api':{}}
 try:
  for ep in('health','liveview/status','liveview/recording','clips?limit=20'):
   t=time.monotonic()
   with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=2)as r:v=json.load(r)
   elapsed=time.monotonic()-t;row['api'][ep]=elapsed
   if elapsed>1.5 or(ep=='health'and v.get('status')!='ok'):raise RuntimeError('Controller latency guard')
   if(ep=='liveview/status'and v.get('active'))or(ep=='liveview/recording'and v.get('state')not in('idle','saved')):raise RuntimeError('Live View/recording priority')
  samples.append(row);(P/'progress.json').write_text(json.dumps(row));return 0
 except BaseException as e:fatal=repr(e);return 1
native_connect=sqlite3.connect
def guarded_connect(*args,**kwargs):
 text=str(args[0]);assert 'blink_catalog.db'not in text,'Live catalog is not an experiment target'
 c=native_connect(*args,**kwargs);c.set_progress_handler(probe,20000);return c
sqlite3.connect=guarded_connect
def rows_sha(rows):
 h=hashlib.sha256()
 for r in rows:h.update(json.dumps(dict(r),sort_keys=True,separators=(',',':')).encode())
 return h.hexdigest()
try:
 assert not probe();spec=importlib.util.spec_from_file_location('private_bounded_snapshot',P/'snapshot_candidate.py');candidate=importlib.util.module_from_spec(spec);spec.loader.exec_module(candidate)
 from pc_helper_snapshot import export_references as original
 from pc_helper_inputs import reference_context,clip_context,validate_reference_guard
 from subject_type_learning import load_references
 from subject_type_check import prepare_references
 from cat_type_variants import load_variants
 import cv2,numpy as np
 cv2.setNumThreads(1)
 trials=[]
 for cid in(43027,43028):
  m=json.loads((F/str(cid)/'manifest.json').read_text());packet=json.loads((F/str(cid)/'pending-result.json').read_text());model=packet['route_evidence']['model'];results={}
  for mode,fn in(('baseline',original),('bounded',candidate.export_references)):
   path=P/(mode+'-'+str(cid)+'.sqlite');assert not path.exists();os.environ['BLINK_BOUNDED_TYPE_EXPORT']='1'if mode=='bounded'else'0';t=time.monotonic();fn(str(F/'scoring.sqlite'),path,cid,m['context_sha256'],expected_clip_context=m['clip_context_sha256']);seconds=time.monotonic()-t
   with contextlib.closing(sqlite3.connect(path))as c:
    c.row_factory=sqlite3.Row;assert clip_context(c,cid)==m['clip_context_sha256']and reference_context(c,cid)==m['reference_context_sha256']and validate_reference_guard(c,cid,m['reference_guard']);count=c.execute('SELECT count(*)FROM subject_type_samples').fetchone()[0]
   pool=load_references(path,model,cid,read_only=True);base_hash=rows_sha(pool);support_hash=rows_sha(pool.support_rows);calls=[]
   def embed(image):
    digest=hashlib.sha256(image.tobytes()).digest();calls.append((tuple(image.shape),digest.hex()));return [float(digest[i%32]+1)for i in range(384)],model,.9
   models=types.SimpleNamespace(cv2=cv2,pet_version=model,animal_type_embedding=embed);variants=load_variants(path,models,pool,checkpoint=lambda:(_ for _ in()).throw(RuntimeError(fatal))if probe()else None,cache_path=P/(mode+'-'+str(cid)+'-variants.sqlite'),teaching_clip=cid)
   results[mode]={'export_seconds':seconds,'bytes':path.stat().st_size,'type_rows':count,'type_inputs_sha256':base_hash,'support_inputs_sha256':support_hash,'variants_sha256':rows_sha(variants),'model_image_calls_sha256':hashlib.sha256(json.dumps(calls).encode()).hexdigest(),'model_image_calls':len(calls),'original_guard_exact':True,'clip_context_exact':True}
  fields=('type_inputs_sha256','support_inputs_sha256','variants_sha256','model_image_calls_sha256');assert all(results['baseline'][k]==results['bounded'][k]for k in fields),'Reference input dependency mismatch';trials.append({'catalog_id':cid,'all_inputs_exact':True,**results});(P/'trial-progress.json').write_text(json.dumps(trials,indent=2))
 assert not fatal;out.update(passed=True,trials=trials,live_catalog_not_opened=True)
except BaseException as e:out.update(error=repr(e),traceback=traceback.format_exc(),guard_error=fatal)
finally:out.update(finished_utc=time.time(),samples=samples);(P/'result.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items()if k not in('samples','traceback')}),flush=True)
