set -eu
python3 -B - <<'PY'
from pathlib import Path
import json,hashlib,subprocess,shlex,os
from urllib.request import urlopen
P=Path('/home/dan/BlinkDRS-offline/deploy-renderer-20261129').resolve();R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');f=H/'config.json';cfg=json.loads(f.read_text());assert cfg['version']=='1.0.56'and cfg['contract']=='animal-route-replay-v4'and cfg['max_slots']==3 and cfg['cat_presence_paths']and not cfg['motion_presence_discovery']and(H/'claims-paused').exists()
for n,h in cfg['source_sha256'].items():assert hashlib.sha256((R/n).read_bytes()).hexdigest()==h
about=json.load(urlopen('http://127.0.0.1:8000/api/v1/about',timeout=20));assert about['version']=='1.2.128'
for u in('blink-dvr.service','blink-identity.service'):
 env=dict(s.split('=',1)for s in shlex.split(subprocess.check_output(['systemctl','show',u,'-p','Environment','--value'],text=True)))
 assert env['BLINK_CAT_PRESENCE_PATHS']=='1'and all(env.get(n)=='0'for n in('BLINK_POSSIBLE_ID_ZOOM','BLINK_SHADOW_ADJUSTMENT','BLINK_MOTION_PRESENCE_DISCOVERY'))
cfg['enabled']=True;t=f.with_suffix('.release.partial');t.write_text(json.dumps(cfg,indent=2));os.replace(t,f);f.chmod(0o600);print('Matching controller enabled; new claims still paused for PC startup')
PY
