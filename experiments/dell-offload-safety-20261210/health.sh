set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,time,subprocess,hashlib
R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');cfg=json.loads((H/'config.json').read_text());expected=json.loads(Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210/expected-pi-runtime.json').read_text());assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==v['sha256']for n,v in expected['files'].items())
out=dict(utc=time.time(),api={},claims_paused=(H/'claims-paused').exists(),runtime_files=len(expected['files']),max_slots=cfg['max_slots'])
assert not out['claims_paused']and cfg['max_slots']==3
for ep in ('health','about','liveview/status','liveview/recording','clips?limit=20'):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as f:v=json.load(f)
 out['api'][ep]=dict(seconds=time.monotonic()-t,**{k:v[k]for k in('status','version','active','state')if k in v})
assert out['api']['health']['status']=='ok'and out['api']['about']['version']=='1.2.140'
out['services']={n:subprocess.check_output(['systemctl','is-active',n],text=True).strip()for n in('blink-dvr','blink-identity','blink-pi-standby','smbd')}
out['available_bytes']=int(next(l for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:')).split()[1])*1024
out['heavy']=[]
for p in Path('/proc').glob('[0-9]*'):
 try:
  argv=(p/'cmdline').read_bytes().split(b'\0')
  if not any(a.endswith(b'pc_helper_bridge.py')for a in argv[:4]):continue
  env=dict(x.split('=',1)for x in(p/'environ').read_text().split('\0')if'='in x);keys=('BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS');threads={k:env.get(k)for k in keys};assert set(threads.values())=={'1'};cg=Path('/sys/fs/cgroup')/(p/'cgroup').read_text().split('0::',1)[1].strip().lstrip('/');limits={n:(cg/n).read_text().strip()for n in('cpu.max','memory.max','memory.swap.max','memory.events')};rss=int(next(l for l in(p/'status').read_text().splitlines()if l.startswith('VmRSS:')).split()[1])*1024;out['heavy'].append(dict(pid=int(p.name),threads=threads,limits=limits,rss_bytes=rss))
 except(FileNotFoundError,PermissionError,ProcessLookupError):pass
print(json.dumps(out))
PY
