from pathlib import Path
import json,sys,os,subprocess,time,ctypes as C
from ctypes import wintypes as W
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P/'source'));from pc_helper_background import WindowsJobs
class Accounting(C.Structure):_fields_=[('user',C.c_longlong),('kernel',C.c_longlong),('pu',C.c_longlong),('pk',C.c_longlong),('fault',W.DWORD),('count',W.DWORD),('active',W.DWORD),('ended',W.DWORD)]
def cpu(j):
 a=Accounting();fn=C.windll.kernel32.QueryInformationJobObject;fn.argtypes=[W.HANDLE,C.c_int,C.c_void_p,W.DWORD,C.c_void_p];assert fn(j.handle,1,C.byref(a),C.sizeof(a),None);return(a.user+a.kernel)/1e7
remote='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll'
# First exercise the actual normal three-slot supervisor with claims paused.
c=json.loads((P/'candidate-1-config.json').read_text());c.update(enabled=True,data=str(P/'startup-data'));(P/'startup-data').mkdir();f=P/'startup-config.json';f.write_text(json.dumps(c));j=WindowsJobs();p=None;t=time.time()
try:
 p=subprocess.Popen([sys.executable,'-B',str(P/'source/pc_helper_background.py'),'--config',str(f)],env=dict(os.environ,TEMP=str(P/'runtime-temp'),TMP=str(P/'runtime-temp')),stdout=(P/'startup.out').open('w'),stderr=(P/'startup.err').open('w'),creationflags=0x08000000);j.add(p.pid)
 while True:
  assert p.poll()is None
  if all((P/'startup-data/logs'/f'slot-{i}.log').exists()and'Ready: slot 'in(P/'startup-data/logs'/f'slot-{i}.log').read_text()for i in(1,2,3)):break
  if time.time()-t>300:raise TimeoutError('Normal supervisor startup')
  time.sleep(1)
 state=json.loads((P/'startup-data/status.json').read_text());assert state['version']=='1.0.56'and len(state['slots'])==3 and all(x['alive']for x in state['slots'].values());(P/'evidence/startup.json').write_text(json.dumps(dict(passed=True,seconds=time.time()-t,models=3,claims_paused=True,status=state),indent=2))
finally:
 c['enabled']=False;f.write_text(json.dumps(c))
 if p:
  try:p.wait(timeout=45)
  except subprocess.TimeoutExpired:pass
 j.close()
print('Normal three-slot H56 startup passed',flush=True)
results=[]
for role in('baseline','candidate'):
 D=P/('helper-'+role);configs=[P/f'{role}-{i}-config.json'for i in(1,2,3)];j=WindowsJobs();children=[];timeline={};files=[];setup=time.time()
 try:
  for i,f in enumerate(configs,1):
   c=json.loads(f.read_text());c['enabled']=True;f.write_text(json.dumps(c));out=(P/f'{role}-{i}.out').open('w');files.append(out);p=subprocess.Popen([sys.executable,'-B',str(P/'worker.py'),role,str(i)],stdout=out,stderr=subprocess.STDOUT,env=dict(os.environ,TEMP=str(P/'runtime-temp'),TMP=str(P/'runtime-temp')),creationflags=0x08000000);j.add(p.pid);children.append(p)
  (P/'load-owned.json').write_text(json.dumps(dict(parent=os.getpid(),role=role,pids=[p.pid for p in children])))
  while not all((D/'logs'/f'slot-{i}.log').exists()and'Ready: slot 'in(D/'logs'/f'slot-{i}.log').read_text()for i in(1,2,3)):
   assert all(p.poll()is None for p in children),'Private slot startup failed'
   if time.time()-setup>300:raise TimeoutError('Load slot startup')
   time.sleep(1)
  start=time.time();c0=cpu(j);subprocess.run(['dotnet',remote,str(P/f'unpause-{role}.sh')],check=True,capture_output=True,timeout=120);print('Started packaged transport load '+role,flush=True)
  while True:
   assert all(p.poll()is None for p in children),'Private slot exited during load'
   for slot in(1,2,3):
    for folder in(D/f'slot-{slot}').glob('[0-9a-f]'*32):
     rec=timeline.setdefault(folder.name,dict(slot=slot))
     for name in('manifest.json','video.mp4','references.sqlite','pending-result.json','receipt.json'):
      f=folder/name
      if f.exists()and name not in rec:rec[name]=dict(seen=time.time(),mtime=f.stat().st_mtime,size=f.stat().st_size)
   (P/'evidence'/f'{role}-timeline.json').write_text(json.dumps(timeline,indent=2))
   if all((D/f'slot-{i}-last.json').exists()for i in(1,2,3)):break
   if time.time()-start>2400:raise TimeoutError('Packaged load exceeded40minutes')
   time.sleep(2)
  last=[json.loads((D/f'slot-{i}-last.json').read_text())for i in(1,2,3)];assert {r['catalog_id']for r in last}=={40019,39291,39336}and all(r['receipt']['status']=='accepted'for r in last)
  row=dict(passed=True,role=role,seconds=time.time()-start,total_pc_cpu_seconds=cpu(j)-c0,ready_seconds=start-setup,accepted=last,timeline=timeline);results.append(row);(P/'evidence/load-results.json').write_text(json.dumps(results,indent=2));print(json.dumps({k:v for k,v in row.items()if k not in('timeline','accepted')}),flush=True)
 finally:
  for f in configs:
   c=json.loads(f.read_text());c['enabled']=False;f.write_text(json.dumps(c))
  for p in children:
   try:p.wait(timeout=30)
   except subprocess.TimeoutExpired:pass
  j.close()
  for f in files:f.close()
(P/'evidence/load-complete.json').write_text(json.dumps(dict(passed=True,jobs=6,live_jobs_claimed=0)))
