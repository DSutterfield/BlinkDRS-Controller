"""BlinkDRS Dell analyzer wrapper1.1.9,2026-12-13: separate Dell and Pi proposal budgets."""
import sys,json,multiprocessing,subprocess,os,time,hashlib,ctypes
from contextlib import contextmanager
from pathlib import Path
from worker_budgets import dell_proposal_threads,check_worker_budgets
VERSION='1.1.9'
UPDATED='2026-12-13'
ROOT=Path(__file__).resolve().parent
INSTALL=json.loads((ROOT/'pilot-install.json').read_text())
sys.path.insert(0,str(Path(INSTALL['runtime'])/'source'))
import pc_helper_background as helper
from json_atomic import atomic_json as retry_metadata_json
from controller_wait import completed_command,controller_idle,handoff_remaining
from claim_priority import refresh_ticket,claims_waiting
original_atomic_json=helper.atomic_json
def status_metadata_json(path,data):
 if Path(path).resolve()==(ROOT/'data/status.json').resolve():return retry_metadata_json(path,data)
 return original_atomic_json(path,data)
helper.atomic_json=status_metadata_json
original_environment=helper.route_environment
def worker_environment(config):
 env=original_environment(config)
 env.update(BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS=str(dell_proposal_threads(config)))
 return env
helper.route_environment=worker_environment
BaseTransport=helper.Transport
def claim_preparation_overlap(config):
 value=config.get('overlap_claim_preparation',False)
 if type(value)is not bool:raise ValueError('overlap_claim_preparation must be a boolean')
 return value

def prepare_rpc_script(args):
 if len(args)!=1:return None
 path=Path(args[0]).resolve()
 expected=(ROOT/'data/requests').resolve()
 if path.parent!=expected or path.suffix!='.sh':raise ValueError('Unexpected helper RPC request path')
 text=path.read_text();body=text.rsplit('\nREQUEST',1)[0].rsplit('\n',1)[1];request=json.loads(body)
 assert request['action']in('claim','heartbeat','commit','release','cancel')
 assert text.count('-p CPUQuota=150% ')==1 and text.count('OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 ')==1
 overlap=claim_preparation_overlap(json.loads((ROOT/'config.json').read_text()));request['_operator_claim_overlap']=overlap
 # The generated environment is also used by local workers. Bind every Pi
 # RPC back to one proposal thread, including claim/heartbeat/release paths.
 header,separator,tail=text.partition(" <<'REQUEST'\n");assert separator
 local_threads=dell_proposal_threads(json.loads((ROOT/'config.json').read_text()))
 original='BLINK_PROPOSAL_THREADS='+str(local_threads)+' '
 assert header.count(original)==1,'Unexpected generated proposal budget'
 text=header.replace(original,'BLINK_PROPOSAL_THREADS=1 ',1)+separator+tail
 claim=overlap and request['action']=='claim'
 text=text.replace('-p CPUQuota=150% ','-p CPUQuota='+('50%'if claim else'100%')+' ',1)
 if claim:
  assert text.count('-p MemoryMax=1536M ')==1
  text=text.replace('-p MemoryMax=1536M ','-p MemoryMax=512M ',1)
 cache='BLINK_ROUTE_FRAME_CACHE_MB=64 BLINK_ROUTE_FRAME_SPOOL_DIR=/home/dan/BlinkDVR/.analyzer-frame-spool/dell '
 if request['action']=='commit':cache+='BLINK_ROUTE_MOTION_CACHE_MB=512 BLINK_ROUTE_LAZY_MOTION_SPILL=1 BLINK_ROUTE_SOURCE_IO_SECONDS=120 '
 text=text.replace('OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 ','OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 '+cache,1)
 path.write_text(text,newline='\n');return request
@contextmanager
def validation_gate(request):
 if request is None or request['action']not in('claim','commit'):
  yield 0.;return
 overlap=request.get('_operator_claim_overlap')
 if overlap is None:overlap=claim_preparation_overlap(json.loads((ROOT/'config.json').read_text()))
 if type(overlap)is not bool:raise ValueError('Invalid bound claim-overlap mode')
 connection=json.loads((ROOT/'transport/connection.json').read_text())
 name='Local\\BlinkDRS-Pi-Validation-'+hashlib.sha256((connection['host']+'|'+connection['username']).encode()).hexdigest()[:16]
 if overlap and request['action']=='claim':name+='-claim-preparation'
 kernel=ctypes.WinDLL('kernel32',use_last_error=True)
 kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p];kernel.CreateMutexW.restype=ctypes.c_void_p
 kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_ulong];kernel.ReleaseMutex.argtypes=[ctypes.c_void_p];kernel.CloseHandle.argtypes=[ctypes.c_void_p]
 handle=kernel.CreateMutexW(None,False,name)
 if not handle:raise ctypes.WinError(ctypes.get_last_error())
 acquired=False;started=time.monotonic();priority_until=None;ticket=ROOT/'data/claim-tickets'/(str(os.getpid())+'.json')
 try:
  while True:
   if not json.loads((ROOT/'config.json').read_text()).get('enabled'):
    from pc_helper_client import LostLease
    raise LostLease('Dell analyzer stopped while waiting for Pi validation')
   if request['action']=='claim'and not overlap:refresh_ticket(ticket)
   result=kernel.WaitForSingleObject(handle,1000)
   if result in(0,0x80):
    acquired=True
    if request['action']=='commit'and not overlap:
     try:remaining=handoff_remaining(json.loads((ROOT/'data/claim-handoff.json').read_text()),time.time())
     except(OSError,ValueError):remaining=0
     queued=claims_waiting(ticket.parent)
     if queued and priority_until is None:priority_until=time.monotonic()+90
     if remaining or(queued and time.monotonic()<priority_until):
      kernel.ReleaseMutex(handle);acquired=False;time.sleep(.1);continue
    break
   if result!=0x102:raise ctypes.WinError(ctypes.get_last_error())
  yield time.monotonic()-started
 finally:
  if acquired:kernel.ReleaseMutex(handle)
  kernel.CloseHandle(handle)
  if request['action']=='claim'and not overlap:
   try:ticket.unlink()
   except OSError:pass
class PilotTransport(BaseTransport):
 def command(self,*args,timeout=None):
  budget=timeout if timeout is not None else(360 if self.config.get('route_review_pilot')is True else 180)
  request=prepare_rpc_script(args);started=time.monotonic();start_utc=time.time();wait=0.;result=None;error=None;paused_count=0;paused_seconds=0.;service_seconds=0.;scoring_retries=0;verification_wait_count=0;verification_wait_seconds=0.;verification_wait_started=None
  def checkpoint():
   if request and request['action']=='commit':
    from pc_helper_client import LostLease
    if not json.loads((ROOT/'config.json').read_text()).get('enabled'):raise LostLease('Dell analyzer stopped while retaining completed packet')
    failed=getattr(self,'_failed_heartbeat',None)
    if failed and failed[0]==request['token']:raise LostLease('Heartbeat failed while retaining completed packet: '+failed[1])
  def progress(phase):
   nonlocal scoring_retries,verification_wait_count,verification_wait_seconds,verification_wait_started
   if phase=='retrying_fresh_scoring':scoring_retries+=1
   if phase=='waiting_for_verifier':verification_wait_count+=1;verification_wait_started=time.monotonic()
   if phase=='retrying_saved_verification'and verification_wait_started is not None:verification_wait_seconds+=time.monotonic()-verification_wait_started;verification_wait_started=None
   helper.logging.info('Completed analysis %s: %s; saved packet and lease retained',request['token'],phase)
   try:retry_metadata_json(ROOT/('data/transport-wait-'+str(os.getpid())+'.json'),dict(version=VERSION,utc=time.time(),token=request['token'],phase=phase))
   except OSError:pass  # Observation must never invalidate a valid result.
  def invoke():
   nonlocal wait,service_seconds,result
   with validation_gate(request)as waited:
    wait+=waited;t=time.monotonic()
    result=subprocess.run([str(Path(INSTALL['runtime'])/'python/python.exe'),'-B',str(ROOT/'transport/ssh_transport.py'),*map(str,args)],capture_output=True,text=True,timeout=budget,creationflags=0x08000000 if os.name=='nt'else 0)
    service_seconds+=time.monotonic()-t
    if result.returncode:raise ConnectionError((result.stderr or'Pi connection failed')[-1000:])
    if request and request['action']=='commit':
     try:
      response=json.loads(result.stdout);accepted=response.get('ok')is True and response.get('result',{}).get('status')=='accepted'
     except(ValueError,AttributeError):accepted=False
     if accepted:
      # Give the newly free worker time to request its next clip before another
      # completed packet takes the single Pi gate. No concurrent Pi RPCs added.
      try:retry_metadata_json(ROOT/'data/claim-handoff.json',dict(until_utc=time.time()+2,token=request['token']))
      except OSError:pass
   return result
  try:
   host=json.loads((ROOT/'transport/connection.json').read_text())['host']
   result,paused_count,paused_seconds=completed_command(request,invoke,lambda:controller_idle(host),checkpoint,progress,can_retry_scoring=lambda:service_seconds<1800)
   return result.stdout
  except subprocess.TimeoutExpired as exc:
   error='TimeoutError';raise TimeoutError('Pi transport timed out after '+str(budget)+' seconds')from exc
  except Exception as exc:error=type(exc).__name__+': '+str(exc)[:500];raise
  finally:
   if request:
    event=dict(version=VERSION,utc=time.time(),started_utc=start_utc,action=request['action'],token=request.get('token'),owner=request.get('owner'),gate_wait_seconds=wait,pi_service_seconds=service_seconds,scoring_retries=scoring_retries,verification_wait_count=verification_wait_count,verification_wait_seconds=verification_wait_seconds,controller_pause_count=paused_count,controller_pause_seconds=paused_seconds,total_seconds=time.monotonic()-started,error=error,request_reason=request.get('reason'))
    if result is not None:
     try:
      response=json.loads(result.stdout);event['server_ok']=response.get('ok');event['server_error']=response.get('error');payload=response.get('result')
      if isinstance(payload,dict):event.update(token=payload.get('token',event['token']),catalog_id=payload.get('catalog_id'),server_status=payload.get('status'))
     except(ValueError,TypeError):pass
    if request['action']=='heartbeat':
     if error or event.get('server_ok')is False:self._failed_heartbeat=(request.get('token'),error or event.get('server_error','Lease rejected'))
     elif getattr(self,'_failed_heartbeat',None)and self._failed_heartbeat[0]==request.get('token'):self._failed_heartbeat=None
    try:
     with(ROOT/'data/rpc-events.jsonl').open('a')as f:f.write(json.dumps(event)+'\n')
    except OSError:pass
helper.Transport=PilotTransport
def probe(queue,config):
 assert config.get('route_review_pilot')is True
 budgets=check_worker_budgets(config)
 actual=helper.route_environment(config);base=original_environment(config)
 unchanged={k:v for k,v in actual.items()if k not in('BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS')}
 assert unchanged=={k:v for k,v in base.items()if k not in('BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS')}
 values={k:actual[k]for k in('BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS')}
 assert values==dict(BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS=str(budgets['proposal']))
 queue.put(dict(passed=True,threads=values,pi_proposal_threads=1,other_recognition_environment_unchanged=True))
if __name__=='__main__':
 if sys.argv[1:] == ['--thread-selftest']:
  cfg=json.loads((ROOT/'config.json').read_text());ctx=multiprocessing.get_context('spawn');q=ctx.Queue();child=ctx.Process(target=probe,args=(q,cfg));child.start();child.join(30)
  if child.is_alive():child.terminate();child.join();raise RuntimeError('Spawned thread-settings test timed out')
  if child.exitcode:raise RuntimeError('Spawned thread-settings test failed')
  print(json.dumps(q.get(timeout=3)))
 elif sys.argv[1:] == ['--qualify']:
  # No claims: each stock slot loads and fingerprints its models, then exits
  # because this separate qualification config is disabled.
  cfg=json.loads((ROOT/'config.json').read_text());assert cfg['enabled']is False
  cfg['data']=str(ROOT/'qualification-data');Path(cfg['data']).mkdir(exist_ok=True)
  qpath=ROOT/'qualification-config.json';helper.atomic_json(qpath,cfg)
  ctx=multiprocessing.get_context('spawn');jobs=helper.WindowsJobs();children=[]
  try:
   for number in range(1,4):
    child=ctx.Process(target=helper.slot,args=(str(qpath),number));child.start();jobs.add(child.pid);children.append(child)
   deadline=time.monotonic()+420
   for child in children:
    child.join(max(0,deadline-time.monotonic()))
    if child.is_alive()or child.exitcode!=0:raise RuntimeError('Noninteractive model qualification failed')
   for number in range(1,4):
    log=(Path(cfg['data'])/('logs/slot-'+str(number)+'.log')).read_text()
    assert 'Torch 1 / OpenCV 1 threads'in log
   print(json.dumps(dict(passed=True,slots=3,threads=[1,1,1],torch_threads=[1,1,1],opencv_threads=[1,1,1],proposal_threads=[dell_proposal_threads(cfg)]*3,pi_proposal_threads=1,claims_made=0)))
  finally:
   jobs.close()
   for child in children:child.join(10)
 else:
  retry_metadata_json(ROOT/'wrapper-status.json',dict(version=VERSION,date_updated=UPDATED,pid=os.getpid(),started_utc=time.time()))
  helper.main()
