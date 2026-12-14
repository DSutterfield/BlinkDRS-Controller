"""Bounded live verifier provider1.3.1,2026-12-14. Pi owns final acceptance.

Only the operator's bounded pilot or healthy rolling continuous grant enables this seam. All faults keep
original evidence and return None for Pi native replay. Never trust client caps.
"""
from pathlib import Path
import json,time,os,shutil,sqlite3
from verifier_wire import canonical,decode,sha,new_job,atomic,Rejected
from verifier_inputs import file_sha,fresh
from gallery_cache import GalleryCache
from verifier_receipt import read_receipt,validate_current
from handoff_boundary import restore,Fallback
from continuous_mode import continuous,enabled,preparing,event_file

class Provider:
 def __init__(self,db,cfg,ready):
  self.db=Path(db);self.cfg=dict(cfg);cfg=self.cfg;self.ready=ready
  if continuous(cfg):cfg['until']=int(time.time())+3600
  if type(cfg.get('async_wait',False))is not bool:raise ValueError('Explicit async capability required')
  self.root=Path('/var/lib/blinkdrs-verifier');self.state=Path(cfg['state_directory'])
  if not self.state.resolve().is_relative_to(Path('/home/dan/BlinkDVR/.deployment-checks')):raise ValueError('Private pilot state required')
  if type(cfg['maximum_clips'])is not int or not 1<=cfg['maximum_clips']<=8:raise ValueError('Bounded clip grant required')
  if type(cfg['wait_seconds'])is not int or not 0<=cfg['wait_seconds']<=900:raise ValueError('Bounded wait required')
 def event(self,state,**values):
  self.state.mkdir(parents=True,exist_ok=True)
  with event_file(self.state,self.cfg).open('a')as f:f.write(json.dumps(dict(utc=time.time(),state=state,**values))+'\n')
 def blob(self,p):
  size=p.stat().st_size
  if not 0<size<=192*1024**2:raise Rejected('Input size bound')
  h=file_sha(p);target=self.root/'inputs/blobs'/h
  if target.exists():
   if target.stat().st_size!=size or file_sha(target)!=h:raise Rejected('Existing object changed')
  else:
   used=sum(x.stat().st_size for x in (self.root/'inputs/blobs').iterdir()if x.is_file())
   if used+size>2*1024**3:raise Rejected('Object cache full; native fallback retains all work')
   temp=target.with_name(h+'.'+os.urandom(8).hex()+'.partial');shutil.copyfile(p,temp);os.chmod(temp,0o640)
   if file_sha(temp)!=h:raise Rejected('Input changed while staging')
   os.replace(temp,target)
  return dict(sha256=h,bytes=size)
 def supported(self,c,packet):
  if not self.cfg.get('async_wait'):return True
  row=c.execute('SELECT owner FROM pc_helper_leases WHERE token=?',(packet['token'],)).fetchone()
  return row is not None and row[0]in{'DRS01_SVR-slot-'+str(i)for i in range(1,4)}
 def __call__(self,c,packet,data,observations,manifest,video,refs):
  cid=manifest['catalog_id'];started=time.monotonic()
  try:
   if not self.supported(c,packet):return None
   if time.time()+60>=self.cfg['until']or(self.state/'quality-stop.json').exists():return None
   if continuous(self.cfg)and not enabled(self.root,self.cfg):
    jf=self.state/sha(data)/'job.json'
    if not jf.exists()or not(self.root/'results'/(decode(jf.read_bytes())['job_id']+'.json')).exists():
     self.event('native_fallback',catalog_id=cid,error_kind='ContinuousGuardUnavailable',seconds=time.monotonic()-started);return None
   answer=self.run(c,packet,data,manifest,Path(video),Path(refs))
   self.event('verification_returned',catalog_id=cid,protected=answer is not None,seconds=time.monotonic()-started)
   return answer
  except Exception as e:
   from pc_helper_queue import Paused
   from pc_helper_queue import VerificationPending
   if isinstance(e,(Paused,VerificationPending)):raise
   self.event('native_fallback',catalog_id=cid,error_kind=type(e).__name__,seconds=time.monotonic()-started)
   return None
 def pending(self,c,packet,data,m):
  from pc_helper_queue import VerificationPending,Paused
  try:return self._pending(c,packet,data,m)
  except(VerificationPending,Paused):raise
  except Exception:return # An advisory probe may never invalidate saved work.
 def before_native(self,c,packet,data,m,pending_grace=True):
  from ready_priority import defer_to_ready
  if not enabled(self.root,self.cfg):return
  return defer_to_ready(c,packet,data,m,self,allow_pending=pending_grace)
 def _pending(self,c,packet,data,m):
  from pc_helper_queue import VerificationPending,Paused
  if not self.cfg.get('async_wait')or time.time()>=self.cfg['until']or not self.supported(c,packet):return
  folder=self.state/sha(data);jp=folder/'job.json'
  # Own ready receipt must proceed, so two ready workers cannot yield to
  # each other. New or still-pending work yields before expensive guards.
  if not jp.exists():return self.before_native(c,packet,data,m,pending_grace=False)
  j=decode(jp.read_bytes())
  if j['binding']['packet_sha256']!=sha(data)or j['binding']['pilot_id']!=self.cfg['pilot_id']:return
  if canonical(decode((folder/'manifest.json').read_bytes()))!=canonical(m):return
  if(self.root/'results'/(j['job_id']+'.json')).exists():return
  if not enabled(self.root,self.cfg):return
  self.before_native(c,packet,data,m,pending_grace=False)
  if time.time()>=min(j['issued']+self.cfg['wait_seconds'],self.cfg['until']):return
  if not self.ready():raise Paused('Controller priority; pending packet retained')
  raise VerificationPending('Protected verification pending; no source checks or scoring yet')
 def run(self,c,packet,data,m,video,refs):
  from pc_helper_queue import Paused
  from pc_helper_revisions import identity_revision
  cid=m['catalog_id'];digest=sha(data)
  if not all(os.path.ismount(self.root/n)for n in('inputs/blobs','results')):raise Rejected('Archive stores unavailable')
  self.state.mkdir(parents=True,exist_ok=True);folder=self.state/digest
  if not folder.exists():
   with preparing(self.root)if continuous(self.cfg)else __import__('contextlib').nullcontext():
    if len(list(self.state.glob('*/job.json')))>=self.cfg['maximum_clips']:return None
    compare=self.cfg.get('compare_clips',1)>0 and not(self.state/'quality-passed.json').exists()
    folder.mkdir();os.chmod(folder,0o750);atomic(folder/'quality-policy.json',dict(compare=compare))
    (folder/'original-packet.json').write_bytes(data);(folder/'manifest.json').write_bytes(canonical(m))
    if file_sha(video)!=m['video_sha256']or file_sha(refs)!=m['references_sha256']:raise Rejected('Original source mismatch')
    gallery=GalleryCache(self.db,self.state/'gallery-cache').get(c,cid)
    shutil.copyfile(gallery.pop('path'),folder/'gallery.sqlite');atomic(folder/'gallery-private.json',gallery)
    validate_current_binding=gallery['binding']
    if not fresh(c,validate_current_binding):raise Rejected('Gallery changed during packaging')
    files={k:self.blob(p)for k,p in dict(video=video,references=refs,gallery=folder/'gallery.sqlite',packet=folder/'original-packet.json',manifest=folder/'manifest.json').items()}
    runtime=decode((self.state/'runtime-pins.json').read_bytes())
    binding=dict(catalog_id=cid,packet_sha256=digest,manifest_sha256=files['manifest']['sha256'],gallery_binding_sha256=sha(canonical(gallery['binding'])),runtime=runtime,retrospective_reference_rebind=False,pilot_id=self.cfg['pilot_id'])
    job=new_job(binding,files,kind='live-pilot');job['expires']=min(job['issued']+self.cfg['wait_seconds']+60,int(self.cfg['until']))
    # Atomic publication is last, after all blobs and durable local inputs exist.
    atomic(folder/'job.json',job);os.umask(0o027);atomic(self.root/'inputs/jobs'/(job['job_id']+'.json'),job)
    self.event('issued',catalog_id=cid,gallery_bytes=gallery['bytes'],export_seconds=gallery['seconds'],gallery_reused=gallery.get('reused',False))
  job=decode((folder/'job.json').read_bytes());gallery=decode((folder/'gallery-private.json').read_bytes())
  if job['binding']['packet_sha256']!=digest or job['binding']['pilot_id']!=self.cfg['pilot_id']:raise Rejected('Different saved packet grant')
  until=min(job['issued']+self.cfg['wait_seconds'],self.cfg['until']);path=self.root/'results'/(job['job_id']+'.json')
  if not path.exists():
   if not self.ready():raise Paused('Controller priority; verifier and original evidence retained')
   if time.time()>=until:raise TimeoutError('Verifier unavailable before bounded deadline')
   from pc_helper_queue import VerificationPending
   if self.cfg.get('async_wait'):raise VerificationPending('Protected verification pending; release Pi slot, retain exact evidence')
   while not path.exists():
    if not self.ready():raise Paused('Controller priority; retained packet')
    if time.time()>=until:raise TimeoutError('Verifier unavailable before deadline')
    time.sleep(1)
  j,result=read_receipt(self.root,job['job_id'],self.cfg['receipt_uid'])
  if canonical(j)!=canonical(job)or j['kind']!='live-pilot':raise Rejected('Different issued job')
  validate_current(c,j,m,gallery['binding']);revision=identity_revision(c)
  rows=restore(result,packet,c,m['video_sha256'])
  if identity_revision(c)!=revision:raise Rejected('Identity changed during restoration')
  if self.cfg.get('compare_clips',1)>0 and not(self.state/'quality-passed.json').exists():
   # One safety-control clip deliberately pays native Pi verification too.
   # Its timings are marked separately from the offload-only throughput sample.
   from pc_helper_route_transfer import replay
   from pc_helper_wire import decode as original_decode,encode_rows
   from identity_analysis import prepare_detections
   from pc_helper_inputs import publication_context
   from handoff_boundary import capture_capabilities
   before=publication_context(c)
   native=replay(packet,original_decode(data)[1],m,video,refs,identity_db=folder/'gallery.sqlite')
   def scored(obs):
    return [dict(item=encode_rows([t],True)[0],identity_id=iid,similarity=score,ranks=ranks,cat_review=t.get('_cat_review'),dog_review=t.get('_dog_review'))for t,iid,score,ranks in prepare_detections(c,cid,obs,fingerprint=m['video_sha256'])]
   source_exact=canonical(encode_rows(native,True))==canonical(encode_rows(rows,True))
   capabilities_exact=canonical(capture_capabilities(native,m['video_sha256']))==canonical(result['capabilities'])
   prepared_exact=canonical(scored(native))==canonical(scored(rows))
   validate_current(c,j,m,gallery['binding'])
   if publication_context(c)!=before or identity_revision(c)!=revision:raise Rejected('Inputs changed during consistency control')
   proof=dict(source_exact=source_exact,capabilities_exact=capabilities_exact,prepared_exact=prepared_exact,comparison_control=True)
   atomic(folder/'quality-comparison.json',proof);self.event('quality_comparison',catalog_id=cid,**proof)
   if not all((source_exact,capabilities_exact,prepared_exact)):
    atomic(self.state/'quality-stop.json',proof);self.event('quality_native_selected',catalog_id=cid);return native
   if not continuous(self.cfg)or result['capabilities'].get('groups')or result['capabilities'].get('decisions'):atomic(self.state/'quality-passed.json',proof)
  self.event('protected_result_used',catalog_id=cid,rows=len(rows),received_utc=path.stat().st_mtime)
  return rows
