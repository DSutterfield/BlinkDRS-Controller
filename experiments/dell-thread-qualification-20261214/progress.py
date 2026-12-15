from pathlib import Path
import json,time
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\thread-qualification-20261214-attempt1')
def read(p):
 try:return json.loads(p.read_text())
 except(OSError,ValueError):return None
s=read(D/'status.json')or{};mode=s.get('mode');out=dict(utc=time.time(),coordinator=read(P/'coordinator-status.json'),state=s.get('state'),mode=mode,finished_trials=[r['mode']for r in s.get('trial_results',[])],models_ready=[],cases=[],errors=[])
if mode:
 out['models_ready']=[read(p)for p in(D/mode).glob('slot-*/ready.json')]
 for p in(D/mode).glob('slot-*/result.json'):
  v=read(p)
  if v:out['cases'].append({k:v[k]for k in('catalog_id','seconds','accepted_packet_exact','tensor_input_stats','compiled_ssd_stats')})
 out['errors']=[dict(slot=p.parent.name,error=(read(p)or{}).get('error','Unreadable private error')[-800:])for p in(D/mode).glob('slot-*/error.json')]
f=D/'resources.jsonl'
if f.exists():
 try:out['resources']=json.loads(f.read_text().splitlines()[-1])
 except(OSError,ValueError,IndexError):pass
if s.get('error'):out['parent_error']=s['error'][-800:]
(P/'progress.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
