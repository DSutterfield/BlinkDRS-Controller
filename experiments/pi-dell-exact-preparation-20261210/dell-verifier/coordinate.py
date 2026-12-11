"""Renew only the owned private Dell test grant; never touches production config."""
from pathlib import Path
import os,sys,time,json,subprocess,ctypes,msvcrt,traceback
from ctypes import wintypes as w
P=Path(__file__).resolve().parent;Q=P.parent/'pi-exact-preparation-20261210';D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\verifier-20261210');REMOTE=Path('C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll');OWNER='Dell private verifier20261210';PIROOT='/home/dan/BlinkDVR/.deployment-checks/pi-exact-preparation-20261210';began=time.time();last=None;phases=None;phase=None
k=ctypes.WinDLL('kernel32',use_last_error=True);k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.c_void_p,w.DWORD,w.DWORD,w.HANDLE];k.CreateFileW.restype=w.HANDLE;k.CloseHandle.argtypes=[w.HANDLE]
def read(path):
 h=k.CreateFileW(str(path),0x80000000,7,None,3,0x80,None)
 if h==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
 try:fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
 except BaseException:k.CloseHandle(h);raise
 with os.fdopen(fd,'rb')as stream:data=stream.read(1024*1024)
 return json.loads(data.decode('utf-8-sig'))
def save(path,v):
 tmp=path.with_name(path.name+'.sage.partial');tmp.write_text(json.dumps(v,indent=2));until=time.monotonic()+5
 while True:
  try:tmp.replace(path);return
  except PermissionError:
   if time.monotonic()>until:raise
   time.sleep(.1)
def pi():
 r=subprocess.run(['dotnet',str(REMOTE),str(Q/'control-state.sh')],capture_output=True,text=True,timeout=30)
 if r.returncode:raise RuntimeError('Pi private-control read failed: '+r.stderr[:300])
 return json.loads(r.stdout)
def collect_pi():
 files=['result.json','state.json','observer-result.json']+['runs/pi-'+mode+'-'+str(cid)+'/result.json'for mode in('baseline','candidate')for cid in(43027,43028)]
 for n in files:
  local=Q/'collected'/n;local.parent.mkdir(parents=True,exist_ok=True);r=subprocess.run(['dotnet',str(REMOTE),'download',PIROOT+'/'+n,str(local)],capture_output=True,text=True,timeout=45);assert r.returncode==0,'Pi result collection failed'
collected=False;granted=False;failures=0
try:
 while time.time()-began<5400:
  try:s=pi();v=read(D/'status.json');failures=0
  except (OSError,ValueError,RuntimeError):
   failures+=1
   if failures>=3:raise
   time.sleep(3);continue
  if v['state']=='stopped':raise RuntimeError('Dell private parent stopped: '+v.get('error','unknown'))
  if s['result']and not s['result']['passed']:raise RuntimeError('Pi comparison failed; production remains unchanged')
  if phases is None and v['state']=='waiting_for_sage':
   if s['paused_owned']and not s['active_catalog_ids']and s['state']['phase'].startswith('comparing_'):phases=['idle','loaded'];phase='idle'
   elif s['result']and s['result']['passed']and not s['paused_any']and len(s['active_catalog_ids'])>=3:phases=['loaded'];phase='loaded'
  if phases:
   if s['result']and s['result']['passed']and not s['paused_any']and len(s['active_catalog_ids'])>=3:
    if phase=='idle'and v['state']=='waiting_for_phase'and v.get('phase')=='loaded':phase='loaded'
    if not collected:collect_pi();collected=True
   save(D/'RUN.json',{'owner':OWNER,'expires_utc':time.time()+180,'phases':phases,'phase':phase});granted=True
  for mode in('baseline','candidate'):
   for cid in(43027,43028):
    for load in('idle','loaded'):
     runid='dell-'+load+'-'+mode+'-'+str(cid);src=D/'runs'/runid/'result.json';dst=P/'collected'/runid/'result.json'
     if src.exists()and not dst.exists():result=read(src);dst.parent.mkdir(parents=True,exist_ok=True);save(dst,result)
  out={'utc':time.time(),'pi':s,'dell':v,'phases':phases,'granted_phase':phase,'pi_results_collected':collected};save(P/'coordinator-state.json',out)
  key=(s['state']['phase'],v['state'],v.get('run'),phase)
  if key!=last:print(json.dumps({'pi_phase':key[0],'dell_state':key[1],'dell_run':key[2],'grant_phase':phase}),flush=True);last=key
  if v['state']=='complete':
   assert collected;save(P/'completed.json',{'passed':True,'utc':time.time(),'phases':phases,'production_unchanged':True});break
  time.sleep(5)
 else:raise TimeoutError('Private Dell coordination deadline')
except BaseException as e:
 save(P/'coordinator-error.json',{'error':repr(e),'traceback':traceback.format_exc(),'utc':time.time()})
 if granted:save(D/'STOP',{'owner':OWNER,'reason':'Private coordinator stopped; production unchanged'})
 raise
finally:
 if granted:save(D/'RUN.json',{'owner':OWNER,'expires_utc':0,'phases':phases,'phase':phase})
