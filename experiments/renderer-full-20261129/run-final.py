from pathlib import Path
import json,hashlib,ctypes as C,subprocess,sys,time,os
from ctypes import wintypes as W
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P/'candidate'));from pc_helper_background import WindowsJobs
for role in ('baseline','candidate'):
 m={n:hashlib.sha256((P/role/n).read_bytes()).hexdigest()for n in json.loads((P/'manifest-before.json').read_text())};(P/(role+'-manifest.json')).write_text(json.dumps(m,indent=2))
class Accounting(C.Structure):_fields_=[('user',C.c_longlong),('kernel',C.c_longlong),('period_user',C.c_longlong),('period_kernel',C.c_longlong),('faults',W.DWORD),('processes',W.DWORD),('active',W.DWORD),('terminated',W.DWORD)]
def cpu(job):
 a=Accounting();fn=C.windll.kernel32.QueryInformationJobObject;fn.argtypes=[W.HANDLE,C.c_int,C.c_void_p,W.DWORD,C.c_void_p];assert fn(job.handle,1,C.byref(a),C.sizeof(a),None);return(a.user+a.kernel)/1e7
rows=[r for r in json.loads((P/'evidence/pre-capability-rounds.json').read_text())if r['role']=='baseline']
for i,role in ((2,'candidate'),(3,'baseline'),(4,'candidate')):
 D=P/'rounds'/f'{i}-{role}';D.mkdir();j=WindowsJobs();ps=[];logs=[];launched=time.time()
 try:
  for slot,cid in ((1,40019),(2,39291),(3,39336)):
   log=(D/f'slot-{slot}.log').open('w');logs.append(log);p=subprocess.Popen([sys.executable,'-B',str(P/'helper.py'),D.name,role,str(slot),str(cid)],stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,TEMP=str(P/'run-temp'),TMP=str(P/'run-temp')),creationflags=0x08000000);j.add(p.pid);ps.append(p)
  (P/'owned-round.json').write_text(json.dumps(dict(round=D.name,pids=[p.pid for p in ps])))
  deadline=time.monotonic()+300
  while not all((D/str(s)/'ready.json').exists()for s in(1,2,3)):
   assert all(p.poll()is None for p in ps),'Private startup failed'
   if time.monotonic()>deadline:raise TimeoutError('Three-slot startup')
   time.sleep(.5)
  t=time.time();c0=cpu(j);(D/'go.json').write_text(json.dumps(dict(utc=t)));print('Started '+D.name,flush=True)
  while any(p.poll()is None for p in ps):
   assert all(p.poll()in(None,0)for p in ps),'Private full analysis failed; inspect logs'
   if time.time()-t>1800:raise TimeoutError('Offline three-job round exceeded30minutes')
   time.sleep(2)
  assert all(p.returncode==0 for p in ps)
  rr=[json.loads((D/str(s)/'finished.json').read_text())for s in(1,2,3)];dec=[json.loads((D/str(s)/'decoder-cpu.json').read_text())for s in(1,2,3)];row=dict(round=D.name,role=role,jobs=3,seconds=time.time()-t,total_cpu_seconds=cpu(j)-c0,parent_cpu_seconds=sum(r['cpu_seconds']for r in rr),pixel_renderer_cpu_seconds=sum(r['cpu_seconds']for r in dec),pixel_pipe_bytes=sum(r['bytes_read']for r in dec),planned_starts=sum(r['planned_starts']for r in dec),linear_starts=sum(r['linear_starts']for r in dec),unplanned_fallbacks=sum(r['unplanned_fallbacks']for r in dec),startup_seconds=t-launched,slots=rr);rows.append(row);(P/'evidence/round-results.json').write_text(json.dumps(rows,indent=2));print(json.dumps({k:v for k,v in row.items()if k!='slots'}),flush=True)
 finally:
  for p in ps:
   if p.poll()is None:p.terminate()
  for p in ps:p.wait(timeout=15)
  j.close()
  for f in logs:f.close()
(P/'evidence/backlog-complete.json').write_text(json.dumps(dict(passed=True,jobs=12,rounds=4,live_jobs_claimed=0)))
