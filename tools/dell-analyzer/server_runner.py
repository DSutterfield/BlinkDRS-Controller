"""Unattended Dell analyzer supervisor1.1.3,2026-12-10: qualified local budgets."""
from pathlib import Path
import os,sys,json,time,subprocess,ctypes,shutil,traceback,hashlib
ROOT=Path(__file__).resolve().parent
BOOTLOG=(ROOT/'startup-console.log').open('a',buffering=1)
sys.stdout=BOOTLOG;sys.stderr=BOOTLOG
INSTALL=json.loads((ROOT/'pilot-install.json').read_text())
RUNTIME=Path(INSTALL['runtime']);PY=RUNTIME/'python/python.exe'
sys.path.insert(0,str(RUNTIME/'source'))
from pc_helper_background import WindowsJobs
from json_atomic import atomic_json,read_helper_status
from worker_budgets import check_worker_budgets
NO_WINDOW=0x08000000

def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8-sig'))
def write(name,value):atomic_json(ROOT/name,value)
def status(state,**values):write('server-status.json',dict(version='1.1.3',utc=time.time(),pid=os.getpid(),state=state,**values))
_metadata_warnings={}
def metadata_warning(operation,error):
 kind=error.get('kind')if isinstance(error,dict)else type(error).__name__
 key=(operation,kind);now=time.monotonic()
 if now-_metadata_warnings.get(key,-1e30)>=60:
  _metadata_warnings[key]=now
  print(time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'WARNING metadata',operation,kind,'; process control continues',flush=True)

def telemetry_status(**values):
 try:status(**values)
 except OSError as exc:metadata_warning('server-status write',exc)

def invoke(args,timeout):
 jobs=WindowsJobs();child=None
 try:
  child=subprocess.Popen(list(map(str,args)),stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=NO_WINDOW);jobs.add(child.pid)
  stdout,stderr=child.communicate(timeout=timeout)
  if child.returncode:raise RuntimeError('Startup qualification: '+stderr.decode(errors='replace')[-2000:]+stdout.decode(errors='replace')[-1000:])
  return json.loads(stdout)
 finally:
  jobs.close()
  if child is not None:child.wait(timeout=15)
class Memory(ctypes.Structure):
 _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong)for n in('total','available','total_page','available_page','total_virtual','available_virtual','extended')]
def main():
 assert os.environ.get('COMPUTERNAME','').upper()=='DRS01_SVR'
 principal=subprocess.check_output([str(Path(os.environ['SystemRoot'])/'System32/whoami.exe'),'/user','/fo','csv','/nh'],creationflags=NO_WINDOW,text=True)
 assert 'S-1-5-19'in principal,'Expected LOCAL SERVICE account'
 session=ctypes.c_ulong();assert ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(),ctypes.byref(session));assert session.value==0
 ctypes.windll.kernel32.GetTickCount64.restype=ctypes.c_ulonglong
 boot_utc=time.time()-ctypes.windll.kernel32.GetTickCount64()/1000
 manifest=read('package-hashes.json')
 for name,digest in manifest['files'].items():
  assert Path(name).name==name
  if name.endswith(('.py','.ps1','.cmd')):assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name
 cfg=read('config.json');check_worker_budgets(cfg)
 assert json.loads((ROOT/'transport/connection.json').read_text())['fingerprint_sha256']=='SHA256:V7P5LKdCGX9csfw/3Gme6ldcy5wbRBaTtrYF6xQs7hE'
 status('qualifying',boot_utc=boot_utc,session_id=session.value)
 thread_check=invoke([PY,'-B',ROOT/'analyzer_wrapper.py','--thread-selftest'],120)
 connection_check=invoke([PY,'-B',ROOT/'transport/ssh_transport.py','test'],60)
 # This qualification cannot claim live work, even on later enabled boots.
 active=cfg['enabled']
 if not active:models=invoke([PY,'-B',ROOT/'analyzer_wrapper.py','--qualify'],480)
 else:models={'state':'verified by stock model loading before each slot claims'}
 write('startup-check.json',dict(version='1.1.3',passed=True,utc=time.time(),boot_utc=boot_utc,session_id=0,principal='LOCAL SERVICE',thread_check=thread_check,connection_check=connection_check,models=models,claims_during_qualification=0))
 jobs=WindowsJobs();child=None;last_start=0;out=None;last_helper=None;last_helper_success=None
 try:
  while True:
   cfg=read('config.json');memory=Memory();memory.length=ctypes.sizeof(memory);assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory))
   free=shutil.disk_usage(ROOT).free
   if cfg['enabled']and(memory.available<2*1024**3 or free<15*1024**3):
    cfg['enabled']=False;write('config.json',cfg);write('safety-stop.json',dict(utc=time.time(),reason='Memory below2GiB or free disk below15GiB'))
   if child is not None and child.poll()is not None:
    exited=dict(utc=time.time(),returncode=child.returncode);child=None;last_helper=None;last_helper_success=None
    if out:out.close();out=None
    try:write('last-helper-exit.json',exited)
    except OSError as exc:metadata_warning('last-helper-exit write',exc)
   if cfg['enabled']and child is None and time.monotonic()-last_start>30:
    log=ROOT/'runner-console.log'
    if log.exists()and log.stat().st_size>8*1024**2:log.replace(ROOT/'runner-console.previous.log')
    out=log.open('ab');child=subprocess.Popen([str(PY),'-B',str(ROOT/'analyzer_wrapper.py'),'--config',str(ROOT/'config.json')],stdout=out,stderr=subprocess.STDOUT,creationflags=NO_WINDOW,cwd=ROOT);jobs.add(child.pid);last_start=time.monotonic()
   helper,error=read_helper_status(ROOT/'data/status.json')
   if error is None and ((child is not None and helper.get('pid')!=child.pid)or(child is None and helper.get('state')=='running')):
    error=dict(kind='HelperStatusOwnerMismatch',errno=None)
   if error is None:last_helper=helper;last_helper_success=time.time()
   else:metadata_warning('helper-status read',error)
   telemetry_status(state='enabled'if cfg['enabled']else'waiting_for_handover',boot_utc=boot_utc,session_id=0,helper_pid=child.pid if child else None,helper=last_helper,helper_status_read=dict(stale=error is not None,error=error,last_success_utc=last_helper_success),available_bytes=memory.available,free_disk_bytes=free)
   time.sleep(5)
 finally:
  jobs.close()
  if out:out.close()
if __name__=='__main__':
 while True:
  try:main()
  except Exception:
   error=traceback.format_exc();print(error,flush=True)
   try:status('error',error=error)
   except OSError:pass
   time.sleep(30)
