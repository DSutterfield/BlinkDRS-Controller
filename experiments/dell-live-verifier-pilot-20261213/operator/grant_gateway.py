from pathlib import Path
import json,os,time
P=Path(__file__).resolve().parent;ROOT=Path('/var/lib/blinkdrs-verifier');assert os.geteuid()==0
spec=json.loads((P/'pilot-config-private.json').read_text());cfg=json.loads((ROOT/'gateway.json').read_text())
assert cfg['version']=='1.1.0'and cfg['mode']=='pilot-capable'and cfg.get('pilot_until',0)<time.time()
assert time.time()<spec['until']<=time.time()+3600 and spec['maximum_clips']==4
assert all(os.path.ismount(ROOT/n)for n in('inputs/blobs','results'))
cfg.update(pilot_id=spec['pilot_id'],pilot_until=spec['until']);t=ROOT/'gateway.json.live-grant';t.write_text(json.dumps(cfg,indent=2));os.chmod(t,0o644);os.replace(t,ROOT/'gateway.json')
print('Matching root gateway grant enabled; no catalog acceptance privileges granted.')
