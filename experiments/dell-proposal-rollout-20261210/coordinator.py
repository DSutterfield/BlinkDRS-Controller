"""Own an expiring claim drain while a hash-qualified service updater runs."""
from pathlib import Path
import json,time,subprocess,sys,hashlib,os
P=Path(__file__).resolve().parent;REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll'
def read(n):return json.loads((P/n).read_text(encoding='utf-8-sig'))
def save(n,v):
 t=P/(n+'.partial');t.write_text(json.dumps(v,indent=2));os.replace(t,P/n)
def state(phase,**kw):save('coordinator-state.json',dict(utc=time.time(),phase=phase,**kw))
def remote(n):
 r=subprocess.run(['dotnet',REMOTE,str(P/n)],capture_output=True,text=True,timeout=50)
 if r.returncode:raise RuntimeError(n+': '+r.stdout+r.stderr)
 return r.stdout
q=read('qualification.json');assert q['passed']and q['performance_winner']==2 and q['exact_packets']==3
remote('pause.sh');state('draining_existing_live_work');stable=None;child=None;until=time.time()+2400
while True:
 s=json.loads(remote('heartbeat.sh'));assert s['health']['status']=='ok';save('last-drain-state.json',s)
 idle=not s['active']and not s['liveview/status']['active']and s['liveview/recording']['state']in('idle','saved')
 stable=(stable or time.time())if idle else None
 if stable and time.time()-stable>=30:
  if(P/'stage-ready.json').exists():
   ready=read('stage-ready.json');assert ready['passed']and hashlib.sha256((P/'stage-service.py').read_bytes()).hexdigest()==ready['stage_sha256']
   log=(P/'stage-console.txt').open('w');child=subprocess.Popen([sys.executable,'-u',str(P/'stage-service.py')],stdout=log,stderr=subprocess.STDOUT);state('running_qualified_service_updater',pid=child.pid);break
  state('drained_awaiting_hash_qualified_updater')
 if time.time()>until:remote('resume.sh');raise TimeoutError('Drain/setup deadline; existing work retained')
 time.sleep(10)
while child.poll()is None:
 s=json.loads(remote('heartbeat.sh'));save('last-drain-state.json',s);time.sleep(10)
log.close()
if child.returncode:
 state('needs_inspected_recovery',returncode=child.returncode);raise RuntimeError('Service updater needs inspection; independent pause guard remains active')
remote('resume.sh');state('deployed_live_pilot',wrapper='1.1.8',monitor='1.1.3',local_proposal_threads=2,pi_threads=1,workers=3)
print('Three qualified Dell workers ready; live claims resumed; Pi1/1/1',flush=True)
