set -eu
python3 - <<'PY'
from pathlib import Path
import json,time,subprocess,hashlib
P=Path('/home/dan/BlinkDVR/.deployment-checks/frame-cache-pilot-20261209');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller');c=json.loads((H/'config.json').read_text());assert c.get('validation_frame_cache_mb',0)==0 and not(H/'claims-paused').exists();assert c['max_slots']==3
assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in c['source_sha256'].items())
start=time.time()+2;cfg=dict(db='/home/dan/BlinkDVR/blink_catalog.db',window_start_utc=start,window_end_utc=start+1800,stop_utc=start+1803,sampling_seconds=10,pi_threads=1,dell_workers=3,cache_mb=0)
(P/'control/config.json').write_text(json.dumps(cfg,indent=2));(P/'control/setup.json').write_text(json.dumps(dict(utc=time.time(),config=cfg,source_sha256=c['source_sha256'],observer_sha256=hashlib.sha256((P/'observer.py').read_bytes()).hexdigest()),indent=2))
subprocess.run(['sudo','-n','systemd-run','--quiet','--unit=blink-frame-cache-control-20261209','--uid=dan','-p','CPUQuota=50%','-p','MemoryMax=192M','-p','MemorySwapMax=0','-p','Nice=19','-p','RuntimeMaxSec=32min','/usr/bin/python3','-B',str(P/'observer.py'),'--config',str(P/'control/config.json')],check=True)
print(json.dumps(dict(start_utc=start,end_utc=start+1800,control_minutes=30,cache_mb=0,production_unchanged=True)))
PY
