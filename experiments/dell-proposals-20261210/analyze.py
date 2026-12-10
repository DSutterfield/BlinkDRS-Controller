"""Compare completed private proposal-thread trials; never alter configuration."""
from pathlib import Path
import json,statistics
from json_atomic import read_helper_status
P=Path(__file__).resolve().parent;ROOT=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\proposal-20261210-attempt1')
def read(p):
 v,e=read_helper_status(p,retry_seconds=5)
 if e:raise OSError(str(e))
 return v
def stats(v):
 v=sorted(v);return dict(count=len(v),median=statistics.median(v),p95=v[min(len(v)-1,int(len(v)*.95))],maximum=max(v))if v else None
s=read(ROOT/'status.json');assert s['state']in('complete','stopped')
old={r['catalog_id']:r for r in read(P.parent/'dell-prepi-20261210/profile-analysis.json')['cases']};cases=[]
for cid,slot in((42820,1),(42791,2),(42795,3)):
 a=read(ROOT/f'proposal-1/slot-{slot}/result.json');b=read(ROOT/f'proposal-2/slot-{slot}/result.json');r1=read(ROOT/f'proposal-1/slot-{slot}/ready.json');r2=read(ROOT/f'proposal-2/slot-{slot}/ready.json')
 assert a['passed']and b['passed']and a['input_hashes']==b['input_hashes'];assert r1['proposal_threads']==1 and r2['proposal_threads']==2 and r1['torch_threads']==r2['torch_threads']==r1['opencv_threads']==r2['opencv_threads']==1
 assert a['packet_sha256']==old[cid]['identical_full_packet_sha256'],'Independent baseline changed; inspect before deployment'
 c=dict(catalog_id=cid,one_seconds=a['seconds'],two_seconds=b['seconds'],improvement_percent=100*(a['seconds']-b['seconds'])/a['seconds'],full_packet_equal=a['packet_sha256']==b['packet_sha256'],one_packet_sha256=a['packet_sha256'],two_packet_sha256=b['packet_sha256'],input_hashes=a['input_hashes'],one_timings=a['timings'],two_timings=b['timings'],one_ready=r1,two_ready=r2)
 cases.append(c)
resources=[json.loads(l)for l in(ROOT/'resources.jsonl').read_text().splitlines()];controller=[json.loads(l)for l in(ROOT/'controller.jsonl').read_text().splitlines()]
total1=sum(c['one_seconds']for c in cases);total2=sum(c['two_seconds']for c in cases);gain=100*(total1-total2)/total1
client=[json.loads(l)for l in(P/'client-samples.jsonl').read_text().splitlines()]
client_stats={str(n):{ep:dict(stats([r['observations'][ep]['seconds']*1000 for r in client if r['proposal_threads']==n and not r['observations'][ep]['error']])or{},errors=sum(bool(r['observations'][ep]['error'])for r in client if r['proposal_threads']==n))for ep in('dell_status_read','health','clips?limit=20')}for n in(1,2)}
quality=all(c['full_packet_equal']for c in cases);api_errors=sum(not r['ok']for r in controller);available=min(r['available_physical']for r in resources)/1024**3
winner=2 if quality and gain>=5 and all(c['improvement_percent']>=2 for c in cases)and not api_errors and available>=3 else 1
out=dict(completed=True,private_state=s['state'],quality_exact_all_cases=quality,recommended_proposal_threads=winner,sum_latency_improvement_percent=gain,cases=cases,pi_model_threads=1,dell_workers=3,torch_threads=1,opencv_threads=1,pet_cache_mb=8,live_claims=0,live_publication=0,production_configuration_changed=False,dell_available_min_gib=available,controller_failed_probes=api_errors,controller_api_ms={ep:stats(r['seconds']*1000 for r in controller if r['endpoint']==ep)for ep in sorted({r['endpoint']for r in controller})},client_ms=client_stats,limits=['One ordered pair per clip, not a randomized statistical study.','Full packet hashes include observations and route evidence; all original baseline hashes matched independently.','Client samples cover the two-thread round only; use absolute responsiveness bounds, with no matched client baseline.','Native model startup excluded. Nested inclusive timings must not be summed.','Full live latency also includes preparation, queue waits and authoritative Pi validation.'])
(P/'analysis.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items()if k!='cases'},indent=2))
for c in cases:print(json.dumps({k:v for k,v in c.items()if k not in('one_timings','two_timings','one_ready','two_ready','input_hashes')}))
