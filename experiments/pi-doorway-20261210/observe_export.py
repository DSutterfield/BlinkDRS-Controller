"""Bounded preparation alongside an existing validator; no new model worker."""
from pathlib import Path
from urllib.request import urlopen
import subprocess,json,time,traceback
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-doorway-20261210');unit='blink-claim-export-probe-20261210';samples=[];started=False;reason=None;bad=0
def api(ep):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
 return dict(seconds=time.monotonic()-t,status=v.get('status'),active=v.get('active'),state=v.get('state'))
def validators():
 out=[]
 for p in Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:
   argv=(p/'cmdline').read_bytes().split(b'\0')
   if not any(a.endswith(b'/pc_helper_bridge.py')or a==b'pc_helper_bridge.py'for a in argv[:4]):continue
   env=dict(s.split(b'=',1)for s in(p/'environ').read_bytes().split(b'\0')if b'='in s)
   if env.get(b'BLINK_ROUTE_SOURCE_IO_SECONDS')!=b'120':continue
   group=(p/'cgroup').read_text().split('0::',1)[1].strip();cg=Path('/sys/fs/cgroup')/group.lstrip('/');out.append(dict(pid=int(p.name),threads={k.decode():env.get(k,b'').decode()for k in(b'BLINK_AI_THREADS',b'BLINK_AI_CV_THREADS',b'BLINK_PROPOSAL_THREADS')},limits={n:(cg/n).read_text().strip()for n in('memory.current','memory.peak','memory.events','memory.max','memory.swap.max','cpu.max')}))
  except(OSError,ValueError):pass
 return out
try:
 deadline=time.monotonic()+900;first=None
 while time.monotonic()<deadline:
  row=dict(utc=time.time(),api={ep:api(ep)for ep in('health','clips?limit=20','liveview/status','liveview/recording')},validators=validators());row['available_bytes']=int(next(l for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:')).split()[1])*1024
  slow=any(a['seconds']>1.5 for a in row['api'].values());bad=bad+1 if slow else 0
  priority=row['api']['liveview/status']['active']or row['api']['liveview/recording']['state']not in('idle','saved')
  if row['available_bytes']<512*1048576 or bad>=3 or row['api']['health']['status']!='ok':raise RuntimeError('Controller health/latency/memory guard')
  if priority:
   if started:raise RuntimeError('Controller activity priority: stop only private export')
  elif not started and row['validators']:
   subprocess.run(['sudo','-n','systemd-run','--quiet','--unit='+unit,'--uid=dan','-p','CPUQuota=50%','-p','MemoryMax=512M','-p','MemorySwapMax=0','-p','Nice=19','-p','IOWeight=1','-p','RuntimeMaxSec=8min','/usr/bin/env','OPENBLAS_NUM_THREADS=1','OMP_NUM_THREADS=1','/home/dan/BlinkDRS-Controller/.venv-ai/bin/python','-B',str(P/'export_probe.py')],check=True);started=True;first=time.monotonic()
  if started:
   fields=dict(l.split('=',1)for l in subprocess.check_output(['systemctl','show',unit,'-p','ControlGroup','-p','ActiveState','-p','Result'],text=True).splitlines());row['export_unit']=fields
   cg=Path('/sys/fs/cgroup')/fields['ControlGroup'].lstrip('/')
   if(cg/'memory.peak').exists():row['export_limits']={n:(cg/n).read_text().strip()for n in('memory.current','memory.peak','memory.events','memory.max','memory.swap.max','cpu.max')}
  samples.append(row)
  with(P/'samples.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
  if started and row['export_unit']['ActiveState']not in('active','activating','deactivating'):break
  time.sleep(3)
 if not started:reason='No active validator was available within15minutes; overlap not measured'
 elif not(P/'export-result.json').exists():raise RuntimeError('Private export did not finish successfully')
except BaseException as e:
 reason=type(e).__name__+': '+str(e)
 if started:subprocess.run(['sudo','-n','systemctl','stop',unit],capture_output=True)
finally:
 (P/'probe-summary.json').write_text(json.dumps(dict(utc=time.time(),started=started,error=reason,samples=len(samples),overlap_samples=sum(bool(r.get('validators'))and r.get('export_unit',{}).get('ActiveState')=='active'for r in samples),production_not_stopped=True,no_extra_model_worker=True),indent=2))
