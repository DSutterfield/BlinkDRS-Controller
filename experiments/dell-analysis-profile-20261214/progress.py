from pathlib import Path
import json,time
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\analysis-20261214-attempt1')
def read(p):
 try:return json.loads(p.read_text())
 except(OSError,ValueError):return None
out=dict(utc=time.time(),coordinator=read(P/'coordinator-status.json'),private=read(D/'status.json'))
out['models_ready']=[read(p)for p in D.glob('proposal-2/slot-*/ready.json')];out['finished_cases']=[]
for p in D.glob('proposal-2/slot-*/result.json'):
 v=read(p)
 if v:out['finished_cases'].append({k:v[k]for k in('catalog_id','seconds','accepted_packet_exact')})
out['errors']=[dict(slot=p.parent.name,detail=(read(p)or{}).get('error','Unreadable private error')[-800:])for p in D.glob('proposal-2/slot-*/error.json')]
f=D/'resources.jsonl'
if f.exists():
 try:out['resources']=json.loads(f.read_text().splitlines()[-1])
 except(OSError,ValueError,IndexError):pass
(P/'progress.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
