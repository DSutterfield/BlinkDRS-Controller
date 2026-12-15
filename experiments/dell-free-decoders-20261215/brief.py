from pathlib import Path
import json,time
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\free-decoders-20261215-attempt1')
def read(p):
 try:return json.loads(p.read_text())
 except(OSError,ValueError):return {}
s=read(D/'status.json');mode=s.get('mode');out={'utc':time.time(),'coordinator':read(P/'coordinator-status.json'),'state':s.get('state'),'mode':mode,'rounds_done':[r['mode']for r in s.get('trial_results',[])],'current_done':[],'errors':[]}
if mode:
 for p in(D/mode).glob('slot-*/result.json'):
  r=read(p);out['current_done'].append({k:r.get(k)for k in('catalog_id','seconds','proposal_call_count','accepted_packet_exact')})
 out['models_ready']=[{'slot':r.get('affinity',{}).get('slot'),'actual_mask':r.get('affinity',{}).get('actual',{}).get('process_mask'),'torch_threads':r.get('torch_threads'),'proposal_threads':r.get('proposal_threads'),'model_load_seconds':r.get('model_load_seconds')}for f in(D/mode).glob('slot-*/ready.json')if(r:=read(f))]
 out['errors']=[read(p)for p in(D/mode).glob('slot-*/error.json')]
for name in('resources.jsonl','controller.jsonl'):
 try:
  rows=[json.loads(l)for l in(D/name).read_text().splitlines()]
  if name=='resources.jsonl':out['dell_available_gib']=rows[-1]['available_physical']/1024**3
  else:out['api_samples']=len(rows);out['recent_api_max_ms']=max(r['seconds']for r in rows[-20:])*1000
 except(OSError,ValueError,IndexError):pass
print(json.dumps(out))
