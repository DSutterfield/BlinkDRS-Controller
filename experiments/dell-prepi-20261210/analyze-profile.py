"""Aggregate completed private results, retaining no footage/catalog/packet bytes."""
from pathlib import Path
import json,statistics,time,sys,shutil
P=Path(__file__).resolve().parent;ROOT=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\prepi-20261210-attempt3')
sys.path.insert(0,str(P));from json_atomic import read_helper_status
def read(p):
 v,e=read_helper_status(p,retry_seconds=5)
 if e:raise OSError(str(e))
 return v
def stats(x):
 v=sorted(x);return dict(count=len(v),median=statistics.median(v),p95=v[min(len(v)-1,int(len(v)*.95))],maximum=max(v))if v else None
s=read(ROOT/'status.json');assert s['state']=='complete'and len(s['trial_results'])==2
trials={t['cache_mb']:{r['catalog_id']:r for r in t['results']}for t in s['trial_results']};assert set(trials)=={8,64}
out=dict(passed=True,cases=[],cache8={},cache64={},live_claims=0,live_catalog_writes=0,model_threads=1,workers=3,pi_model_threads=1,packet_equality_all_cases=True,configuration_deployed=False)
for cid in(42820,42791,42795):
 a=trials[8][cid];b=trials[64][cid];assert a['passed']and b['passed']and a['packet_sha256']==b['packet_sha256']and a['input_hashes']==b['input_hashes']
 c=dict(catalog_id=cid,cache8_seconds=a['seconds'],cache64_seconds=b['seconds'],improvement_percent=100*(a['seconds']-b['seconds'])/a['seconds'],identical_full_packet_sha256=a['packet_sha256'],identical_input_hashes=a['input_hashes'],cache8_pet_stats=a['pet_feature_stats'],cache64_pet_stats=b['pet_feature_stats'])
 for size,r in((8,a),(64,b)):
  c['cache'+str(size)+'_timings']=r['timings'];c['cache'+str(size)+'_detail_duplicate_calls']=len(r['detail_duplicate_calls']);c['cache'+str(size)+'_duplicate_forward_seconds']=sum(d['seconds']for d in r['detail_duplicate_calls'])
 out['cases'].append(c)
for size in(8,64):
 values=list(trials[size].values());out['cache'+str(size)]=dict(sum_clip_seconds=sum(v['seconds']for v in values),maximum_clip_seconds=max(v['seconds']for v in values),note='Three concurrent fixed clips; no Pi validation or live queues in these timings.')
out['sum_latency_improvement_percent']=100*(out['cache8']['sum_clip_seconds']-out['cache64']['sum_clip_seconds'])/out['cache8']['sum_clip_seconds']
resources=[json.loads(l)for l in(ROOT/'resources.jsonl').read_text().splitlines()];controller=[json.loads(l)for l in(ROOT/'controller.jsonl').read_text().splitlines()]
out['dell_minimum_available_gib']=min(r['available_physical']for r in resources)/1024**3
out['controller_api_ms']={ep:stats(r['seconds']*1000 for r in controller if r['endpoint']==ep)for ep in sorted({r['endpoint']for r in controller})}
out['controller_failed_probes']=sum(not r['ok']for r in controller)
for size,label in((64,'attempt2'),(8,'paired')):
 n='pi-cache64-attempt2-result.json'if size==64 else'pi-cache8-paired-result.json'
 r=read(P/n);assert r['passed']and r['exact_recovered_observations'];out['pi_cache'+str(size)]=r
assert out['pi_cache8']['recovered_sha256']==out['pi_cache64']['recovered_sha256']
out['pi_cache64_vs_fresh8_replay_percent']=100*(out['pi_cache8']['replay_seconds']-out['pi_cache64']['replay_seconds'])/out['pi_cache8']['replay_seconds']
out['limitations']=['One private paired run per clip,8then64; not a randomized repeated trial.','Main model startup excluded; first detail-model use remains included.','Do not sum nested inclusive timing fields. Exclusive wall fields partition instrumented spans.','Full live claim-to-accept also includes preparation, transfer, gate and authoritative Pi validation.','Pi8was repeated after64in the same session; older8baseline is retained separately.']
(P/'profile-analysis.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items()if k!='cases'},indent=2))
for c in out['cases']:print(json.dumps({k:v for k,v in c.items()if'timings'not in k and'input_hashes'not in k}))
