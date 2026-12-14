"""Protected Dell verifier service1.3.1,2026-12-14. Explicit bounded live pilot support."""
from pathlib import Path
import sys,os,json,time,subprocess,hashlib,base64,threading,ctypes,msvcrt
ROOT=Path(sys.argv[1]).resolve();APP=ROOT/'app';R=ROOT/'runtime';sys.path[:0]=[str(APP),str(R/'lib'),str(R/'http')]
from verifier_wire import *
from verifier_client import Connection,file_sha,reuse_local,cleanup_accepted,cleanup_retained_inputs,cache_usage,publish_public
from private_job import Job,available_memory
from urllib.request import urlopen
SERVICE_VERSION='1.3.1'
cfg=decode((APP/'service.json').read_bytes());NO_WINDOW=0x08004000
def status(state,**values):publish_public(ROOT,'status.json',dict(version=SERVICE_VERSION,state=state,utc=time.time(),mode='pilot-capable',production_workers=3,**values))
def native_health():
 if available_memory()<3*1024**3:return False
 prod=Path(cfg['analyzer_root'])
 # Allow atomic writers to replace these files while the verifier reads them.
 def meta(p):
  from ctypes import wintypes as w
  k=ctypes.WinDLL('kernel32',use_last_error=True);k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.c_void_p,w.DWORD,w.DWORD,w.HANDLE];k.CreateFileW.restype=w.HANDLE;k.CloseHandle.argtypes=[w.HANDLE]
  h=k.CreateFileW(str(p),0x80000000,7,None,3,0x80,None)
  if h==ctypes.c_void_p(-1).value:raise OSError('Monitor file unavailable')
  try:fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
  except BaseException:k.CloseHandle(h);raise
  with os.fdopen(fd,'rb')as f:return json.loads(f.read(1024*1024))
 c=meta(prod/'config.json');s=meta(prod/'data/status.json')
 if not c['enabled']or c['max_slots']!=3 or s['state']!='running'or len(s['slots'])!=3 or not all(v['alive']for v in s['slots'].values())or time.time()-s['updated_at']>30:return False
 for ep in('health','liveview/status','liveview/recording','clips?limit=20'):
  t=time.monotonic()
  with urlopen('http://'+cfg['host']+':8000/api/v1/'+ep,timeout=2)as f:v=json.load(f)
  if time.monotonic()-t>1.5:return False
  if ep=='health'and v.get('status')!='ok':return False
  if ep=='liveview/status'and v.get('active'):return False
  if ep=='liveview/recording'and v.get('state')not in('idle','saved'):return False
 return True
def qualify_identity():
 output=subprocess.check_output([str(Path(os.environ['SystemRoot'])/'System32/whoami.exe'),'/user','/fo','csv','/nh'],creationflags=NO_WINDOW,text=True)
 if cfg['service_sid']not in output:raise RuntimeError('Expected dedicated virtual service identity')
 session=ctypes.c_ulong();assert ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(),ctypes.byref(session))and session.value==0
 return dict(service_sid=cfg['service_sid'],session_id=0)
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
proof=qualify_identity();status('qualifying_protected_runtime',**proof)
protected_files=decode((APP/'protected-files.json').read_bytes());checked_bytes=0;last_progress=0
for checked,(n,h)in enumerate(protected_files.items(),1):
 p=(ROOT/n).resolve();assert p.is_relative_to(ROOT)and file_sha(p)==h,'Protected runtime fingerprint mismatch';checked_bytes+=p.stat().st_size
 if time.monotonic()-last_progress>3:
  status('qualifying_protected_runtime',files_checked=checked,total_files=len(protected_files),bytes_checked=checked_bytes,**proof);last_progress=time.monotonic()
key=ROOT/'keys/id_ed25519'
if not key.exists():
 r=subprocess.run([str(R/'ssh/ssh-keygen.exe'),'-q','-t','ed25519','-N','','-C','BlinkDRS-protected-verifier-v1','-f',str(key)],creationflags=NO_WINDOW,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
 if r.returncode:raise RuntimeError('Protected role identity generation failed')
pub=Path(str(key)+'.pub').read_text().strip();parts=pub.split();assert parts[0]=='ssh-ed25519'
fingerprint='SHA256:'+base64.b64encode(hashlib.sha256(base64.b64decode(parts[1])).digest()).decode().rstrip('=')
atomic(ROOT/'public/role-public-key.json',dict(version=SERVICE_VERSION,public_key=pub,fingerprint=fingerprint,**proof))
connection=None
while True:
 try:
  if connection is None:
   status('connecting_protected_role',fingerprint=fingerprint,**proof);connection=Connection(ROOT,cfg);health=connection.rpc('health');assert health['mode']=='pilot-capable'and health['role']==cfg['role']
   status('ready',fingerprint=fingerprint,gateway=health,**proof)
  if not native_health():status('waiting_controller_priority',**proof);time.sleep(10);continue
  try:
   gc=cleanup_accepted(ROOT,connection);gc.update(cleanup_retained_inputs(ROOT,connection));gc.update(cache_usage(ROOT))
  except OSError as e:gc=dict(cleanup_error=type(e).__name__)
  publish_public(ROOT,'cache-status.json',dict(version=SERVICE_VERSION,utc=time.time(),**gc))
  answer=connection.rpc('claim');job=answer['job']
  if job is None:status('ready',fingerprint=fingerprint,**proof);time.sleep(10);continue
  valid_job(job,time.time());lease=answer['lease'];jid=job['job_id'];J=ROOT/'data/jobs'/jid;J.mkdir(exist_ok=True);atomic(J/'job.json',job)
  manifest_meta=job['files']['manifest'];manifest_path=ROOT/'data/blobs'/manifest_meta['sha256']
  connection.download(job,lease,manifest_meta,manifest_path)
  reused=reuse_local(ROOT,cfg['analyzer_root'],job,decode(manifest_path.read_bytes()))
  cached=[name for name,meta in job['files'].items()if(ROOT/'data/blobs'/meta['sha256']).exists()]
  for name,meta in job['files'].items():connection.download(job,lease,meta,ROOT/'data/blobs'/meta['sha256'])
  atomic(J/'input-reuse.json',dict(local_reused=reused,already_present=cached,input_bytes={n:m['bytes']for n,m in job['files'].items()}))
  result_file=J/'result.json'
  if not result_file.exists():
   if not native_health():raise RuntimeError('Controller priority; original inputs retained')
   gate=J/('admission-'+secrets.token_hex(8)+'.json');budget=Job();child=None;start=time.time()
   try:
    with(J/'native.log').open('ab')as log:
     child=subprocess.Popen([sys.executable,'-I','-B',str(APP/'verifier_native.py'),str(ROOT),str(J)],env=dict(os.environ,BLINK_PRIVATE_JOB_GATE=str(gate)),stdout=log,stderr=subprocess.STDOUT,creationflags=NO_WINDOW);budget.assign(child);atomic(gate,dict(pid=child.pid,job_assigned=True,expires=time.time()+25));heartbeat=0
     while child.poll()is None:
      if time.time()-start>900:raise TimeoutError('Private native deadline')
      # A finished output is retained/submitted even if priority changes next.
      if not result_file.exists()and not native_health():raise RuntimeError('Controller priority; private replay deferred')
      if time.time()-heartbeat>20:connection.rpc('heartbeat',job_id=jid,lease=lease);heartbeat=time.time()
      status('verifying_private_inputs',job_id=jid,limits=budget.info(),**proof);time.sleep(3)
     if child.returncode:raise RuntimeError('Private native verification failed; inputs retained')
   finally:
    budget.close()
    if child is not None and child.poll()is None:child.wait(timeout=10)
  result=bound_result(decode(result_file.read_bytes()),job)
  receipt=connection.rpc('submit',job_id=jid,lease=lease,result=result);assert receipt['state']=='retained'and receipt['sha256']==sha(canonical(result));atomic(J/'receipt.json',receipt)
  status('ready',last_retained_job=jid,fingerprint=fingerprint,**proof)
 except Exception as e:
  if connection:
   connection.close();connection=None
  status('waiting_protected_connection_or_inputs',error_kind=type(e).__name__,error_detail=str(e)[:160],fingerprint=fingerprint,**proof);time.sleep(15)
