"""Private Dell free-decoder affinity comparison1.0.0,2026-12-15; no claims/publication."""
from pathlib import Path
import os,sys,json,time,hashlib,subprocess,threading,functools,traceback,shutil,sqlite3
import benchmark_base as b
PACKAGE=Path(__file__).resolve().parent;ROOT=Path(os.environ.get('LOCALAPPDATA',''))/'BlinkDRS/DellBenchmark/free-decoders-20261215-attempt1';b.PACKAGE=PACKAGE;b.ROOT=ROOT
def save(p,v):b.save(p,v)
from safe_lease import Lease
from json_atomic import atomic_json
b.save=atomic_json
LEASE=Lease(PACKAGE/'RUN.json','Dell free decoders20261215')
def lease():return LEASE.check()
def worker(specpath):
 spec=json.loads(Path(specpath).read_text());from cpu_pairs import apply,masks;affinity=apply(spec['mode'],spec['slot']);decoder_affinity_checks=0;decoder_affinity_records=[];os.environ.update(BLINK_SSD_BATCH_FOUR='0');b.setup_paths();cfg=b.settings();from experiment_plan import configure;requested_torch,requested_proposal=configure(spec['mode'],os.environ);assert requested_proposal==spec['proposal_threads'];run=Path(spec['run']);os.environ['BLINK_PET_FEATURE_CACHE_MB']='8';os.environ['BLINK_PROPOSAL_THREADS']=str(spec['proposal_threads']);start=time.monotonic();times={};stack=[];fingerprints={};duplicates=[];phase='models'
 def checkpoint():
  if(ROOT/'STOP').exists():raise RuntimeError('Owned private profiler stopped')
  lease();assert masks()['process_mask']==affinity['requested_mask'],'Private affinity changed during analysis'
 def timed(label,fn):
  @functools.wraps(fn)
  def call(*args,**kwargs):
   nonlocal phase
   prev=phase;phase=label;t=time.perf_counter();cpu=time.process_time();frame=[0.,label];stack.append(frame)
   try:return fn(*args,**kwargs)
   finally:
    elapsed=time.perf_counter()-t;used=time.process_time()-cpu;stack.pop()
    if stack:stack[-1][0]+=elapsed
    v=times.setdefault(label,dict(calls=0,wall_seconds=0.,exclusive_wall_seconds=0.,cpu_seconds=0.));v['calls']+=1;v['wall_seconds']+=elapsed;v['exclusive_wall_seconds']+=max(0,elapsed-frame[0]);v['cpu_seconds']+=used;phase=prev
  return call
 try:
  checkpoint();import importlib
  for mod,names in [('subject_type_learning',['load_references','diverse_cat_references']),('subject_type_check',['prepare_references','ranking_inputs','rank_types']),('cat_type_variants',['load_variants']),('identity_worker',['analyze_video']),('cat_path_runtime',['collect']),('animal_review_routes',['recover']),('animal_route_runtime',['run','collect','collect_native_bridge','collect_occlusion_bridge']),('route_oriented_locations',['collect'])]:
   m=importlib.import_module(mod)
   for n in names:setattr(m,n,timed(mod+'.'+n,getattr(m,n)))
  from identity_models import LocalModels
  for n in ['detect','_pet_features','animal_type_embedding']:setattr(LocalModels,n,timed('models.'+n,getattr(LocalModels,n)))
  from portable_video import Reader
  for n in ['__init__','_start','_read_source']:setattr(Reader,n,timed('renderer.'+n,getattr(Reader,n)))
  from decoder_affinity import decoder_mask,ReaderSubprocess
  import portable_video
  requested_decoder_mask=decoder_mask(spec['mode'],spec['slot'],affinity['layout']);portable_video.subprocess=ReaderSubprocess(str(b.RUNTIME/'ffmpeg/ffmpeg.exe'),requested_decoder_mask,decoder_affinity_records)
  native_start=Reader._start
  def verified_start(owner):
   nonlocal decoder_affinity_checks
   result=native_start(owner)
   if owner.process is not None:
    actual=masks(owner.process.pid);assert actual['process_mask']==requested_decoder_mask,'Decoder affinity differs from private test plan';decoder_affinity_checks+=1
   return result
  Reader._start=verified_start
  from animal_detail_models import DetailAnimalDetector
  original=DetailAnimalDetector.__init__
  def detail_init(self,*a,**k):
   original(self,*a,**k);native=self.detector.forward
   self.detector.forward=timed('detail.forward',native)
  DetailAnimalDetector.__init__=timed('detail.model_load',detail_init);DetailAnimalDetector.detect=timed('detail.detect',DetailAnimalDetector.detect)
  from cat_proposals import CatProposalDetector,MODEL_FILE
  CatProposalDetector.detect=timed('proposal.detect',CatProposalDetector.detect)
  from ort_proposals import CpuNet
  native_proposal=timed('proposal.native_forward',CpuNet.forward);proposal_calls=[]
  def proposal_forward(owner):
   value=owner.value;input_sha=hashlib.sha256(value.tobytes()).hexdigest();stamp=time.time();wall=time.perf_counter();cpu=time.process_time()
   output=native_proposal(owner);seconds=time.perf_counter()-wall;cpu_seconds=time.process_time()-cpu
   proposal_calls.append(dict(utc=stamp,seconds=seconds,cpu_seconds=cpu_seconds,input_sha256=input_sha,output_sha256=hashlib.sha256(output.tobytes()).hexdigest(),shape=list(value.shape)))
   return output
  CpuNet.forward=proposal_forward
  import ssd_compiled,ssd_views
  ssd_compiled.ModelFence.valid=timed('ssd.fence',ssd_compiled.ModelFence.valid)
  input_oracle=hashlib.sha256();batch_stats=dict(images=0,batches={})
  original_prepare=ssd_views.prepare_image
  def prepare_image(owner,view):
   result=original_prepare(owner,view);input_oracle.update(repr(tuple(result.shape)).encode());input_oracle.update(hashlib.sha256(result.numpy().tobytes()).digest());return result
  ssd_views.prepare_image=timed('ssd.pixel_prepare',prepare_image)
  models=LocalModels(b.RUNTIME/'models');assert models.torch.get_num_threads()==requested_torch and models.torch.get_num_interop_threads()==1 and models.cv2.getNumThreads()==1;models.cat_proposal_detector=CatProposalDetector(models.cv2,b.RUNTIME/'source/ai-models'/MODEL_FILE);opts=models.cat_proposal_detector.net.session.get_session_options();assert opts.intra_op_num_threads==spec['proposal_threads']and opts.inter_op_num_threads==1;save(run/'ready.json',dict(affinity=affinity,effective_wait=dict(OMP_WAIT_POLICY=os.environ.get('OMP_WAIT_POLICY'),KMP_BLOCKTIME=os.environ.get('KMP_BLOCKTIME')),pid=os.getpid(),model_load_seconds=time.monotonic()-start,torch_threads=models.torch.get_num_threads(),opencv_threads=models.cv2.getNumThreads(),proposal_threads=spec['proposal_threads']))
  models.ssd_batch_size=2
  raw=models.detector.forward
  for name,cell in zip(raw.__code__.co_freevars,raw.__closure__):
   if name=='compiled':cell.cell_contents=timed('ssd.neural_core',cell.cell_contents)
  def measured_forward(images,*args,**kwargs):
   batch_stats['images']+=len(images);key=str(len(images));batch_stats['batches'][key]=batch_stats['batches'].get(key,0)+1
   return raw(images,*args,**kwargs)
  models.detector.forward=timed('ssd.forward',measured_forward)
  for n in('forward','normalize','resize','batch_images','postprocess'):
   setattr(models.detector.transform,n,timed('ssd.transform.'+n,getattr(models.detector.transform,n)))
  models.detector.anchor_generator.forward=timed('ssd.anchors',models.detector.anchor_generator.forward)
  models.detector.postprocess_detections=timed('ssd.nms',models.detector.postprocess_detections)
  models.detector_transform.forward=timed('ssd.convert_pixels',models.detector_transform.forward)
  cid=spec['catalog_id'];case=ROOT/'corpus'/str(cid);manifest=json.loads((case/'manifest.json').read_text());cache=run/'variants.sqlite';shutil.copyfile(ROOT/'warm-cache'/('slot-'+str(spec['slot'])+'.sqlite'),cache);refs=run/'references.sqlite';shutil.copyfile(case/'references.sqlite',refs);before={n:b.sha(case/n)for n in ['manifest.json','video.mp4','references.sqlite']};assert b.sha(refs)==before['references.sqlite'];times.clear();fingerprints.clear();duplicates.clear();checkpoint()
  import pc_helper_client
  pc_helper_client.sha=timed('input_integrity.sha',pc_helper_client.sha)
  from pc_helper_client import analyze
  phase='analyze';sample_stop=threading.Event();samples=[]
  def sample_phases():
   while not sample_stop.wait(1):samples.append(dict(utc=time.time(),phase=phase,cpu_seconds=time.process_time()))
  sampler=threading.Thread(target=sample_phases,daemon=True);sampler.start();started=time.monotonic();data=timed('analyze',analyze)(manifest,case/'video.mp4',refs,models,cache,checkpoint);elapsed=time.monotonic()-started;sample_stop.set();sampler.join(timeout=2);save(run/'phase-samples.json',samples);save(run/'proposal-calls.json',proposal_calls);(run/'packet.json').write_bytes(data)
  from pc_helper_inputs import reference_context,clip_context,validate_reference_guard
  with __import__('contextlib').closing(sqlite3.connect(refs.resolve().as_uri()+'?mode=ro',uri=True))as conn:
   conn.row_factory=sqlite3.Row;assert reference_context(conn,cid)==manifest['reference_context_sha256']and clip_context(conn,cid)==manifest['clip_context_sha256']and validate_reference_guard(conn,cid,manifest['reference_guard'])
  assert before=={n:b.sha(case/n)for n in before};expected=next(x['accepted_packet_sha256']for x in json.loads((ROOT/'corpus/corpus.json').read_text())['clips']if x['catalog_id']==cid);packet_exact=hashlib.sha256(data).hexdigest()==expected;control=ROOT/'baseline-before'/('slot-'+str(spec['slot']))/'packet.json';from semantic_check import compare;structure=compare(json.loads(control.read_bytes()if spec['mode']in('candidate','pinned-control','torch2-control')else data),json.loads(data));assert structure['nonfloating_values_and_order_exact'],'Private candidate changed nonnumeric packet fields; not qualified';assert packet_exact or spec['mode']in('candidate','pinned-control','torch2-control'),'Baseline differs from original accepted packet';prior_controls=json.loads((PACKAGE/'thread-control-hashes.json').read_text());assert spec['mode']!='torch2-control'or hashlib.sha256(data).hexdigest()==prior_controls[str(cid)],'Torch2 control differs from earlier packet';assert masks()['process_mask']==affinity['requested_mask']and decoder_affinity_checks>0,'Affinity/decoder verification missing';assert spec['mode']not in('candidate','pinned-control')or hashlib.sha256(data).hexdigest()==prior_controls[str(cid)],'Pinned candidate changed prior Torch2 packet';assert len(decoder_affinity_records)==decoder_affinity_checks and all(row['actual']['process_mask']==requested_decoder_mask and row['configured_before_resume']and row['worker_mask_unchanged']for row in decoder_affinity_records);result=dict(decoder_requested_mask=requested_decoder_mask,decoder_affinity_records=decoder_affinity_records,affinity=affinity,decoder_affinity_checks=decoder_affinity_checks,effective_wait=dict(OMP_WAIT_POLICY=os.environ.get('OMP_WAIT_POLICY'),KMP_BLOCKTIME=os.environ.get('KMP_BLOCKTIME')),proposal_call_count=len(proposal_calls),torch_threads=models.torch.get_num_threads(),packet_structure_matches_control=structure['nonfloating_values_and_order_exact'],raw_packet_comparison=structure,recognition_qualified=False,passed=True,accepted_packet_exact=packet_exact,mode=spec['mode'],tensor_input_stats=dict(input_sha256=input_oracle.hexdigest(),batch_size=models.ssd_batch_size,**batch_stats),compiled_ssd_stats=models.detector.__dict__.get('_compiled_ssd_stats',{}),catalog_id=cid,proposal_threads=spec['proposal_threads'],seconds=elapsed,timings=times,pet_feature_stats=models.__dict__.get('_exact_pet_stats'),detail_duplicate_calls=duplicates,packet_sha256=hashlib.sha256(data).hexdigest(),input_hashes=before,model_load_excluded=True,live_claims=0,live_catalog_writes=0);save(run/'result.json',result);print(json.dumps(result),flush=True)
 except BaseException:save(run/'error.json',dict(error=traceback.format_exc(),phase=phase,timings=times));raise
def run_preflight():
 b.setup_paths();from pc_helper_background import WindowsJobs
 jobs=WindowsJobs();child=None
 try:
  child=subprocess.Popen([str(b.RUNTIME/'python/python.exe'),'-B',str(__file__),'--import-selftest'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=0x08004000);jobs.add(child.pid)
  stdout,stderr=child.communicate(timeout=300)
  return subprocess.CompletedProcess(child.args,child.returncode,stdout.decode(),stderr.decode())
 finally:
  if child is not None and child.poll()is None:child.terminate();child.wait(timeout=5)
  jobs.close()

def main():
 assert os.environ.get('COMPUTERNAME','').upper()=='DRS01_SVR';assert not ROOT.exists(),'One-shot private run already exists';print('Checking private decoder startup and exact pixels before any live drain. This may take a few minutes.',flush=True);check=run_preflight();assert check.returncode==0,check.stdout+'\n'+check.stderr;ROOT.mkdir();save(ROOT/'import-selftest.json',json.loads(check.stdout));save(ROOT/'status.json',dict(state='waiting_for_sage',utc=time.time(),live_claims=0));print('Private unrestricted-decoder test ready. Waiting for Sage.',flush=True)
 until=time.time()+3600
 while True:
  try:lease();break
  except(OSError,AssertionError):
   if time.time()>until:raise TimeoutError('No owned start lease; production was not changed')
   time.sleep(2)
 b.setup_paths();cfg=b.settings();seeds=json.loads((PACKAGE/'warm-cache-hashes.json').read_text());assert all(b.sha(PACKAGE/'warm-cache'/n)==h for n,h in seeds.items());from experiment_plan import configure,ARMS;effective={mode:configure(mode,dict(os.environ))for mode in ARMS};assert list(effective.values())==[(1,2),(2,2),(2,2),(2,2),(1,2)];corpus=PACKAGE/'corpus';assert b.sha(corpus/'corpus.json')==json.loads((PACKAGE/'corpus-receipt.json').read_text())['manifest_sha256'];manifest=json.loads((corpus/'corpus.json').read_text())
 for n,h in manifest['files'].items():assert b.sha(corpus/n)==h,n
 for n,h in cfg['source_sha256'].items():assert b.sha(b.RUNTIME/'source'/n)==h,n
 for field,folder in [('asset_sha256','models'),('route_asset_sha256','source/ai-models')]:
  for n,h in cfg[field].items():assert b.sha(b.RUNTIME/folder/n)==h,n
 assert b.sha(b.RUNTIME/'ffmpeg/ffmpeg.exe')==cfg['renderer_sha256'];shutil.copytree(corpus,ROOT/'corpus');(ROOT/'warm-cache').mkdir();D=Path(os.environ['LOCALAPPDATA'])/'BlinkDRS/DellAnalyzer/data'
 seeds=json.loads((PACKAGE/'warm-cache-hashes.json').read_text())
 for name,digest in seeds.items():
  assert b.sha(PACKAGE/'warm-cache'/name)==digest;shutil.copyfile(PACKAGE/'warm-cache'/name,ROOT/'warm-cache'/name)
 state=dict(version='1.0.0',state='running',workers=3,pet_cache_mb=8,trial_results=[],live_claims=0,live_catalog_writes=0);children=[];logs=[];stop=threading.Event();jobs=None
 def monitor():
  from urllib.request import urlopen
  bad=0
  while not stop.is_set():
   try:
    lease();m=b.metrics(children)
    if m['available_physical']<3*1024**3:raise RuntimeError('Memory reserve below3GiB')
    for ep in ['health','clips?limit=20','liveview/status','liveview/recording']:
     t=time.monotonic()
     with urlopen(b.URL+ep,timeout=3)as r:v=json.load(r)
     elapsed=time.monotonic()-t;bad=bad+1 if elapsed>1.5 else 0
     if bad>=3 or(ep=='liveview/status'and v.get('active'))or(ep=='liveview/recording'and v.get('state')not in('idle','saved')):raise RuntimeError('Controller priority/responsiveness guard')
     with(ROOT/'controller.jsonl').open('a')as f:f.write(json.dumps(dict(utc=time.time(),endpoint=ep,seconds=elapsed,ok=True))+'\n')
    with(ROOT/'resources.jsonl').open('a')as f:f.write(json.dumps(dict(utc=time.time(),**m))+'\n')
   except BaseException as e:(ROOT/'STOP').write_text(str(e));return
   stop.wait(5)
 thread=threading.Thread(target=monitor,daemon=True);thread.start()
 try:
  from pc_helper_background import WindowsJobs
  baseline={}
  from experiment_plan import ARMS
  for mode,(torch_threads,proposal_threads)in ARMS.items():
   trial=ROOT/mode;trial.mkdir();state['mode']=mode;state['proposal_threads']=proposal_threads;save(ROOT/'status.json',state);jobs=WindowsJobs();children=[];logs=[]
   for slot,cid in enumerate((44055,44053,44058),1):
    run=trial/('slot-'+str(slot));run.mkdir();spec=run/'spec.json';save(spec,dict(run=str(run),slot=slot,catalog_id=cid,proposal_threads=proposal_threads,mode=mode));log=(run/'console.log').open('w');logs.append(log);child=subprocess.Popen([str(b.RUNTIME/'python/python.exe'),'-B',str(__file__),'--worker',str(spec)],stdout=log,stderr=subprocess.STDOUT,creationflags=0x08004000);jobs.add(child.pid);children.append(child)
   while any(c.poll()is None for c in children):
    if(ROOT/'STOP').exists():raise RuntimeError((ROOT/'STOP').read_text())
    if any(c.poll()not in(None,0)for c in children):raise RuntimeError('Owned private worker failed; evidence retained')
    time.sleep(2)
   assert all(c.returncode==0 for c in children),'Private child failed; inspect per-slot error.json';result=[json.loads(p.read_text())for p in trial.glob('slot-*/result.json')];assert len(result)==3
   assert all(r['packet_structure_matches_control']and(r['accepted_packet_exact']or mode in('candidate','pinned-control','torch2-control'))for r in result),'Private packet structure gate failed'
   state['trial_results'].append(dict(mode=mode,proposal_threads=proposal_threads,results=result));save(ROOT/'status.json',state);jobs.close();jobs=None
   for log in logs:log.close()
  state['state']='complete'
 except BaseException:state.update(state='stopped',error=traceback.format_exc());raise
 finally:
  stop.set()
  if jobs is not None:jobs.close()
  thread.join(timeout=10);state['ended_utc']=time.time();save(ROOT/'status.json',state)
  print('Private profiling finished; Sage will resume claims and inspect results.',flush=True)
if __name__=='__main__':
 if sys.argv[1:]==['--import-selftest']:
  b.setup_paths();pins=json.loads((PACKAGE/'overlay-hashes.json').read_text());assert set(pins)=={'ssd_views.py','ssd_compiled.py'}and all(b.sha(PACKAGE/'overlay'/n)==h for n,h in pins.items());import cProfile;from torchvision.models.detection import ssdlite320_mobilenet_v3_large;import torch,unittest
  import test_safe_lease
  result=unittest.TextTestRunner(stream=sys.stderr).run(unittest.defaultTestLoader.loadTestsFromModule(test_safe_lease));assert result.wasSuccessful(),'Metadata lease selftest failed'
  import native_decoder_probe
  decoder_probe=native_decoder_probe.run();assert decoder_probe['passed']and decoder_probe['outer_parent_unchanged']
  import test_decoder_affinity
  decoder_tests=unittest.TextTestRunner(stream=sys.stderr).run(unittest.defaultTestLoader.loadTestsFromModule(test_decoder_affinity));assert decoder_tests.wasSuccessful()
  import native_affinity_probe
  affinity_probe=native_affinity_probe.run();assert affinity_probe['passed']and affinity_probe['parent_unchanged']
  import test_cpu_pairs
  affinity_tests=unittest.TextTestRunner(stream=sys.stderr).run(unittest.defaultTestLoader.loadTestsFromModule(test_cpu_pairs));assert affinity_tests.wasSuccessful()
  import native_thread_gate
  import test_plan
  plan_result=unittest.TextTestRunner(stream=sys.stderr).run(unittest.defaultTestLoader.loadTestsFromModule(test_plan));assert plan_result.wasSuccessful()
  import test_semantics
  result=unittest.TextTestRunner(stream=sys.stderr).run(unittest.defaultTestLoader.loadTestsFromModule(test_semantics));assert result.wasSuccessful(),'Semantic qualification gates failed'

  cfg=b.settings();seeds=json.loads((PACKAGE/'warm-cache-hashes.json').read_text());assert all(b.sha(PACKAGE/'warm-cache'/n)==h for n,h in seeds.items());from experiment_plan import configure,ARMS;effective={mode:configure(mode,dict(os.environ))for mode in ARMS};assert list(effective.values())==[(1,2),(2,2),(2,2),(2,2),(1,2)];corpus=PACKAGE/'corpus';receipt=json.loads((PACKAGE/'corpus-receipt.json').read_text());assert b.sha(corpus/'corpus.json')==receipt['manifest_sha256']
  for n,h in json.loads((corpus/'corpus.json').read_text())['files'].items():assert b.sha(corpus/n)==h,n
  for n,h in cfg['source_sha256'].items():assert b.sha(b.RUNTIME/'source'/n)==h,n
  for field,folder in [('asset_sha256','models'),('route_asset_sha256','source/ai-models')]:
   for n,h in cfg[field].items():assert b.sha(b.RUNTIME/folder/n)==h,n
  assert b.sha(b.RUNTIME/'ffmpeg/ffmpeg.exe')==cfg['renderer_sha256']
  print(json.dumps(dict(passed=True,decoder_affinity_verified=True,decoder_pixels_exact=True,affinity_layout_verified=True,affinity_layout=affinity_probe['layout'],torch_version=torch.__version__,stdlib_profile_loaded=True,frozen_inputs_verified=True,source_models_renderer_verified=True,overlay_verified=True)))
 elif len(sys.argv)==3 and sys.argv[1]=='--worker':worker(sys.argv[2])
 else:main()
