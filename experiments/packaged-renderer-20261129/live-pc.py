from pathlib import Path
import json,hashlib
P=Path(__file__).resolve().parent;H=Path('C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper');c=json.loads((H/'config.json').read_text());assert c==json.loads((P/'live-config-before.json').read_text());s=json.loads((H/'status.json').read_text())if(H/'status.json').exists()else json.loads((Path(c['data'])/'status.json').read_text());assert s['version']=='1.0.53'and s['pid']==12480 and {v['pid']for v in s['slots'].values()}=={12648,11468,1204}and all(v['alive']for v in s['slots'].values());assert c['max_slots']==3
for n,h in c['source_sha256'].items():assert hashlib.sha256((H/'versions/1.0.0/source'/n).read_bytes()).hexdigest()==h
out=dict(passed=True,live_config_sha256=hashlib.sha256((H/'config.json').read_bytes()).hexdigest(),unchanged_since_prior_test=True,supervisor=s['pid'],slots=sorted(v['pid']for v in s['slots'].values()),source_pins=len(c['source_sha256']));(P/'evidence/live-pc-before.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))

