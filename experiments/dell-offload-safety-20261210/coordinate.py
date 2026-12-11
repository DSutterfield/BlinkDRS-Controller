"""Private four-case capability coordinator1.0.0. No live claims/config edits."""
from pathlib import Path
import ctypes, msvcrt, os, json, time, subprocess, shutil, traceback
from ctypes import wintypes as w
P=Path(__file__).resolve().parent
D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\offload-safety-20261210')
REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll'
RP='/home/dan/BlinkDVR/.deployment-checks/dell-offload-safety-20261210'
OWNER='Dell capability qualification20261210'
k=ctypes.WinDLL('kernel32',use_last_error=True)
k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.c_void_p,w.DWORD,w.DWORD,w.HANDLE]; k.CreateFileW.restype=w.HANDLE;k.CloseHandle.argtypes=[w.HANDLE]
def read(path):
    h=k.CreateFileW(str(path),0x80000000,7,None,3,0x80,None)
    if h==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    try:fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
    except BaseException:k.CloseHandle(h);raise
    with os.fdopen(fd,'rb') as f:return json.loads(f.read().decode('utf-8-sig'))
def save(path,value):
    tmp=path.with_name(path.name+'.sage.partial');tmp.write_text(json.dumps(value,indent=2))
    for i in range(30):
        try:tmp.replace(path);return
        except PermissionError:
            if i==29:raise
            time.sleep(.1)
def remote(script):
    r=subprocess.run(['dotnet',REMOTE,str(P/script)],text=True,capture_output=True,timeout=30)
    if r.returncode:raise RuntimeError('Private Pi check failed: '+r.stderr[:200])
    return r.stdout
started=time.time();granted=False;collected=set();last=None
try:
    while time.time()-started<7200:
        status=read(D/'status.json') if (D/'status.json').exists() else dict(state='not_launched')
        if status['state']=='stopped':raise RuntimeError('Dell private capability test stopped: '+status.get('error','unknown'))
        health=json.loads(remote('health.sh'));save(P/'latest-pi-health.json',health)
        with (P/'health-samples.jsonl').open('a') as f:f.write(json.dumps(health)+'\n')
        if not all(v['seconds']<1.5 for v in health['api'].values()):raise RuntimeError('Private response guard')
        if health['api']['liveview/status'].get('active') or health['api']['liveview/recording'].get('state') not in ('idle','saved'):
            raise RuntimeError('Live View/recording priority; stop only private test')
        local=P/'safety-results-latest.json'
        subprocess.run(['dotnet',REMOTE,'download',RP+'/safety-results.json',str(local)],check=True,stdout=subprocess.DEVNULL)
        safety=json.loads(local.read_text())
        if safety.get('tests',0)>24 and safety['passed'] and status['state'] in ('waiting_for_sage','running'):
            granted=True
        if granted:save(D/'RUN.json',dict(owner=OWNER,expires_utc=time.time()+180))
        progress=read(D/'progress.json') if (D/'progress.json').exists() else dict(completed=[])
        for row in progress['completed']:
            cid=row['catalog_id']
            if cid in collected:continue
            dest=P/'collected'/str(cid);dest.mkdir(parents=True,exist_ok=False)
            for n in ('result.json','capabilities.json','recovered-values.json','prepared-values.json','publication-values.json'):
                shutil.copyfile(D/'runs'/row['run']/n,dest/n)
            collected.add(cid)
        save(P/'coordinator-state.json',dict(utc=time.time(),dell=status,granted=granted,collected=sorted(collected),pi_safety_tests=safety.get('tests'),pi_safety_passed=safety.get('passed')))
        current=(status['state'],status.get('run'),len(collected))
        if current!=last:print(json.dumps(dict(state=current[0],run=current[1],collected=current[2])),flush=True);last=current
        if status['state']=='complete':
            assert len(collected)==4
            save(P/'native-completed.json',dict(passed=True,cases=4,utc=time.time()));break
        time.sleep(5)
    else:raise TimeoutError('Private coordination deadline')
except BaseException as e:
    save(P/'coordinator-error.json',dict(error=repr(e),traceback=traceback.format_exc(),utc=time.time()))
    if granted:save(D/'STOP',dict(owner=OWNER,reason='Private coordinator stopped; production untouched'))
    raise
finally:
    if granted:save(D/'RUN.json',dict(owner=OWNER,expires_utc=0))
