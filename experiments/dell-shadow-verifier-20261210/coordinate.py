"""Broader shadow coordinator1.1.0. Grants only a separate private verifier; never writes production configuration."""
from pathlib import Path
import json,time,os,subprocess,ctypes,msvcrt,traceback,shutil
from ctypes import wintypes as w
from shadow_comparison import differences
from pair_results import compare_pair
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\shadow-verifier-20261210');REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';RP='/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210/';OWNER='Dell broader shadow20261210';started=time.time();granted=False;pi_collected=False;last=None;failures=0;completed=set()
k=ctypes.WinDLL('kernel32',use_last_error=True);k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.c_void_p,w.DWORD,w.DWORD,w.HANDLE];k.CreateFileW.restype=w.HANDLE;k.CloseHandle.argtypes=[w.HANDLE]
def read(path):
 h=k.CreateFileW(str(path),0x80000000,7,None,3,0x80,None)
 if h==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
 try:fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
 except BaseException:k.CloseHandle(h);raise
 with os.fdopen(fd,'rb')as f:return json.loads(f.read().decode('utf-8-sig'))
def save(path,v):
 path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.name+'.sage.partial');tmp.write_text(json.dumps(v,indent=2));until=time.monotonic()+5
 while True:
  try:tmp.replace(path);return
  except PermissionError:
   if time.monotonic()>until:raise
   time.sleep(.1)
def pi():
 result=subprocess.run(['dotnet',REMOTE,str(P/'control-state.sh')],capture_output=True,text=True,timeout=30)
 if result.returncode:raise RuntimeError('Pi control read failed')
 return json.loads(result.stdout)
def collect_pi():
 names=['pi-result.json','pi-observer-result.json','observer-samples.jsonl','state.json']
 for row in read(P/'cases.json'):
  for name in('result.json','prepared-values.json','publication-values.json','publication-capture-proof.json','recovered-values.json'):names.append('runs/pi-shadow-'+str(row['catalog_id'])+'/'+name)
 for n in names:
  dest=P/'collected/pi'/n;dest.parent.mkdir(parents=True,exist_ok=True);subprocess.run(['dotnet',REMOTE,'download',RP+n,str(dest)],check=True)
def compare(cid):
 out=compare_pair(P/'collected/pi/runs'/('pi-shadow-'+str(cid)),P/'collected/dell'/('dell-shadow-'+str(cid)),cid)
 save(P/'comparisons'/(str(cid)+'.json'),out);return out

try:
 while time.time()-started<7200:
  try:s=pi();status=read(D/'status.json')if(D/'status.json').exists()else dict(state='not_launched');failures=0
  except(OSError,ValueError,RuntimeError):
   failures+=1
   if failures>=3:raise
   time.sleep(3);continue
  if s['pi_result']and not s['pi_result']['passed']:raise RuntimeError('Pi private reference failed; live claims resume independently')
  if s['observer']and not s['observer']['passed']:raise RuntimeError('Native response guard stopped private reference')
  if status['state']=='stopped':raise RuntimeError('Dell private verifier stopped: '+status.get('error','unknown'))
  if s['pi_result']and s['pi_result']['passed']and s['observer']and s['observer']['passed']and not s['paused_any']and s.get('publication_capture_ready'):
   if not pi_collected:collect_pi();pi_collected=True
   if status['state']in('waiting_for_sage','running')and len(s['active'])>=3 and s.get('live_heavy_active'):granted=True
  if granted:save(D/'RUN.json',dict(owner=OWNER,expires_utc=time.time()+180))
  if pi_collected and(D/'progress.json').exists():
   for row in read(D/'progress.json')['completed']:
    cid=row['catalog_id']
    if cid in completed:continue
    run=row['run'];dest=P/'collected/dell'/run;dest.mkdir(parents=True,exist_ok=True)
    for n in('result.json','prepared-values.json','recovered-values.json'):shutil.copyfile(D/'runs'/run/n,dest/n)
    compare(cid);completed.add(cid)
  save(P/'coordinator-state.json',dict(utc=time.time(),pi=s,dell=status,granted=granted,pi_collected=pi_collected,compared=sorted(completed)))
  key=(s['state'].get('phase'),s['state'].get('catalog_id'),status['state'],status.get('run'),len(completed))
  if key!=last:print(json.dumps(dict(pi_phase=key[0],pi_clip=key[1],dell_state=key[2],dell_run=key[3],compared=key[4])),flush=True);last=key
  if status['state']=='complete':
   assert len(completed)==12;save(P/'completed.json',dict(test_completed=True,cases=12,utc=time.time(),pi_final_acceptance_unchanged=True));break
  time.sleep(5)
 else:raise TimeoutError('Bounded private shadow session expired')
except BaseException as e:
 save(P/'coordinator-error.json',dict(error=repr(e),traceback=traceback.format_exc(),utc=time.time()))
 if granted:save(D/'STOP',dict(owner=OWNER,reason='Private coordinator stopped; production untouched'))
 raise
finally:
 if granted:save(D/'RUN.json',dict(owner=OWNER,expires_utc=0))
