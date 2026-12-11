from pathlib import Path
import json,time,subprocess,os,traceback
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\shadow-verifier-20261210');REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';started=time.time();observing=False
def remote(name):return subprocess.check_output(['dotnet',REMOTE,str(P/name)],text=True,timeout=30)
def save(path,value):
 t=path.with_name(path.name+'.guard.partial');t.write_text(json.dumps(value,indent=2));os.replace(t,path)
try:
 while time.time()-started<7200:
  if(P/'completed.json').exists()or(P/'coordinator-error.json').exists():break
  try:state=json.loads((P/'coordinator-state.json').read_text())
  except(OSError,ValueError):time.sleep(3);continue
  if state.get('granted')and not observing:
   cfg=json.loads(remote('start-loaded-observer.sh'));save(P/'loaded-window-start.json',cfg);observing=True;print('Read-only Pi loaded-phase observer started',flush=True)
  if observing:
   v=json.loads(remote('loaded-state.sh'));save(P/'loaded-observer-state.json',v)
   if v['stop_requested']:
    save(D/'STOP',dict(owner='Dell broader shadow20261210',reason='Pi responsiveness guard requested private-only stop'));raise RuntimeError('Private shadow response guard stopped this comparison')
  time.sleep(5)
finally:
 if observing:remote('finish-observer.sh')
 print('Loaded observer coordination ended; no production configuration changes',flush=True)
