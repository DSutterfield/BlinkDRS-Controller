"""Prepare the reviewed bounded pilot grant; no new claims are paused."""
from pathlib import Path
import json,time,secrets,os,shutil,pwd,hashlib
from urllib.request import urlopen
P=Path(__file__).resolve().parent;H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller')
assert not(P/'pilot-config-private.json').exists()
assert json.loads((P/'safety-results.json').read_text())['passed']
for ep,k,allowed in [('health','status',['ok']),('liveview/status','active',[False]),('liveview/recording','state',['idle','saved'])]:
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=2)as f:assert json.load(f)[k]in allowed
cfg=json.loads((H/'config.json').read_text());assert cfg['dell_verifier_pilot']is None and cfg['max_slots']==3 and not(H/'claims-paused').exists()
assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in cfg['source_sha256'].items())
assert all(hashlib.sha256((R/'tools/dell-verifier'/n).read_bytes()).hexdigest()==h for n,h in cfg['verifier_app_sha256'].items())
start=time.time();spec=dict(pilot_id=secrets.token_hex(16),started=start,until=int(start)+3600,state_directory=str(P/'live'),maximum_clips=4,wait_seconds=240,receipt_uid=pwd.getpwnam('blink-verifier').pw_uid,compare_clips=1)
(P/'live').mkdir(mode=0o750);shutil.copyfile(P/'runtime-pins.json',P/'live/runtime-pins.json')
(P/'pilot-config-private.json').write_text(json.dumps(spec,indent=2));os.chmod(P/'pilot-config-private.json',0o600)
print('Bounded grant prepared: four original packets, one consistency control, maximum one-hour window.')
