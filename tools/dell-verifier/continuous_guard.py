"""Root-owned continuous verifier custodian1.1.0,2026-12-14. No model/acceptance."""
from pathlib import Path
import sys,os,time,json,hashlib,subprocess,sqlite3,shutil,threading
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verifier_wire import atomic,decode
from continuous_store import Store,protected
from urllib.request import urlopen

def cycle(root,helper=None,repository=None,archive_status=None):
 root=Path(root);protected(root/'continuous-policy.json');p=decode((root/'continuous-policy.json').read_bytes());g=decode((root/'gateway.json').read_bytes());now=time.time();status=dict(version='1.1.0',generation=p['generation'],utc=now,valid_until=now+90,ready=False,reason='disabled')
 if not p['enabled']:return status
 if not all(os.path.ismount(root/n)for n in('inputs/blobs','results')):raise RuntimeError('Required archive mounts unavailable')
 if shutil.disk_usage(p['archive']).free<20*1024**3:raise RuntimeError('Archive reserve guard')
 h=Path(helper or '/home/dan/.local/share/BlinkDRS/pc-helper');cfg=decode((h/'config.json').read_bytes());R=Path(repository or '/home/dan/BlinkDRS-Controller');sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
 if cfg['max_slots']!=3 or not all(sha(R/n)==v for n,v in cfg['source_sha256'].items())or not all(sha(R/'tools/dell-verifier'/n)==v for n,v in cfg['verifier_app_sha256'].items()):raise RuntimeError('Source pin guard')
 state=Path(p['state_directory'])
 if(state/'quality-stop.json').exists():raise RuntimeError('Recognition disagreement guard')
 for ep in('health','clips?limit=20'):
  t=time.monotonic()
  with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=2)as f:v=json.load(f)
  if time.monotonic()-t>1.5 or(ep=='health'and v.get('status')!='ok'):raise RuntimeError('Controller responsiveness guard')
 if archive_status is None: # Synchronous seam for isolated component qualification.
  store=Store(root,state,p['archive'],p['catalog'],p['generation'],gid=p['archive_gid'],budget=p.get('budget_bytes',128*1024**3));status.update(store.cycle())
 else:
  if archive_status.get('state')not in('running','ready')or archive_status.get('error')or not 0<=time.time()-archive_status.get('heartbeat',0)<90:raise RuntimeError('Evidence archiver unavailable or stalled')
  status.update(archive_status.get('result',{}));status['archiver_state']=archive_status['state']

 for jf in(root/'inputs/jobs').glob('*.json'):
  try:j=decode(jf.read_bytes())
  except FileNotFoundError:continue # Accepted reclamation may remove admission.
  if j['binding'].get('pilot_id')!=p['generation']:continue
  sf=root/'state'/(j['job_id']+'.json')
  if sf.exists():
   try:q=decode(sf.read_bytes())
   except FileNotFoundError:continue
   if q.get('state')=='leased'and now-q.get('last_activity',j['issued'])>120:raise RuntimeError('Verifier job heartbeat unavailable')
 pulse=root/'state/role-pulse.json'
 if pulse.exists():
  protected(pulse,g['uid']);v=decode(pulse.read_bytes())
  if 0<=time.time()-v['utc']<90:
   active=[]
   for jf in(root/'inputs/jobs').glob('*.json'):
    try:j=decode(jf.read_bytes())
    except FileNotFoundError:continue
    if j['binding'].get('pilot_id')==p['generation']:active.append(j)
   busy=False
   for j in active:
    try:busy=busy or decode((root/'state'/(j['job_id']+'.json')).read_bytes()).get('state')=='leased'
    except FileNotFoundError:continue
   if active and not busy and now-v.get('last_claim_utc',0)>90:raise RuntimeError('Verifier is not claiming queued work')
   status.update(ready=True,reason='ready')
 if not status['ready']:status['reason']='verifier_heartbeat_unavailable'
 status['utc']=time.time();status['valid_until']=status['utc']+90;return status

class ArchiveWorker:
 """Non-model I/O worker; health checks never wait behind compression."""
 def __init__(self,root):
  self.root=Path(root);self.lock=threading.Lock();self.data=dict(state='starting',heartbeat=time.time(),result={},error=None)
 def update(self,**values):
  with self.lock:self.data.update(values)
 def pulse(self):self.update(heartbeat=time.time())
 def sample(self):
  with self.lock:return dict(self.data)
 def step(self):
  try:
   protected(self.root/'continuous-policy.json');p=decode((self.root/'continuous-policy.json').read_bytes());self.pulse()
   if not p['enabled']:self.update(state='disabled',error=None);return
   store=Store(self.root,p['state_directory'],p['archive'],p['catalog'],p['generation'],gid=p['archive_gid'],budget=p.get('budget_bytes',128*1024**3),progress=self.pulse)
   self.update(state='running',error=None);result=store.cycle();self.update(state='ready',result=result,error=None,heartbeat=time.time())
  except Exception as e:self.update(state='failed',error=type(e).__name__,heartbeat=time.time())
 def run(self):
  while True:self.step();time.sleep(20)
 def start(self):threading.Thread(target=self.run,name='accepted-evidence-io',daemon=True).start()

def main():
 if os.geteuid()!=0:raise SystemExit('Root custodian required')
 root=Path(sys.argv[1]);g=decode((root/'gateway.json').read_bytes());code=Path(__file__).resolve().parent
 if not all(hashlib.sha256((code/n).read_bytes()).hexdigest()==v for n,v in g['code_sha256'].items()):raise SystemExit('Custodian source pin mismatch')
 worker=ArchiveWorker(root);worker.start()
 while True:
  try:status=cycle(root,archive_status=worker.sample())
  except Exception as e:
   p=decode((root/'continuous-policy.json').read_bytes());status=dict(version='1.1.0',generation=p['generation'],utc=time.time(),valid_until=time.time()+90,ready=False,reason=type(e).__name__+': '+str(e)[:160]);print(status['reason'],flush=True)
  f=root/'continuous-health.json';atomic(f,status);f.chmod(0o644);time.sleep(20)
if __name__=='__main__':main()
