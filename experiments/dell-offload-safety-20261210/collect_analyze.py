"""Collect and summarize completed private handoff qualification1.0.0."""
from pathlib import Path
import json,subprocess,shutil,time,hashlib,statistics
P=Path(__file__).resolve().parent
D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\offload-safety-20261210')
PROD=D.parent.parent/'DellAnalyzer';S=D.parent/'runtime/source';SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Analyzer-Service')
REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';RP='/home/dan/BlinkDVR/.deployment-checks/dell-offload-safety-20261210/'
read=lambda f:json.loads(f.read_text(encoding='utf-8-sig'))
assert read(P/'native-completed.json')['passed'] and read(P/'crosshost-results.json')['passed']
health=[json.loads(l)for l in(P/'health-samples.jsonl').read_text().splitlines()]
restoration=[json.loads(l)for l in(P/'restoration-health.jsonl').read_text().splitlines()] if(P/'restoration-health.jsonl').exists()else[]
(P/'window.json').write_text(json.dumps(dict(started_utc=health[0]['utc']),indent=2))
for n in('window.json','final_check.py'):subprocess.run(['dotnet',REMOTE,'upload',str(P/n),RP+n],check=True)
(P/'postflight.sh').write_text('set -eu\npython3 -B '+RP+'final_check.py\n',newline='\n')
time.sleep(2);r=subprocess.run(['dotnet',REMOTE,str(P/'postflight.sh')],text=True,capture_output=True,check=True);(P/'postflight-console.txt').write_text(r.stdout+r.stderr)
subprocess.run(['dotnet',REMOTE,'download',RP+'postflight.json',str(P/'postflight.json')],check=True)
for n in('status.json','completed.json','progress.json','job-selftest.json','samples.jsonl','RUN.json'):shutil.copyfile(D/n,P/('dell-'+n))
assert read(P/'dell-status.json')['state']=='complete' and read(P/'dell-RUN.json')['expires_utc']==0
cfg=read(PROD/'config.json');status=read(PROD/'server-status.json');helper=read(PROD/'data/status.json');package=read(PROD/'package-hashes.json')
assert cfg['enabled'] and cfg['max_slots']==3 and cfg['route_ai_threads']==1 and cfg['proposal_ai_threads']==2 and cfg['pet_feature_cache_mb']==8
assert helper['state']=='running'and len(helper['slots'])==3 and all(v['alive']for v in helper['slots'].values())and status['helper_pid']==helper['pid']and time.time()-status['utc']<20 and not status['helper_status_read']['stale']and status['helper_status_read']['error']is None
assert len(cfg['source_sha256'])==172 and all(hashlib.sha256((S/n).read_bytes()).hexdigest()==h for n,h in cfg['source_sha256'].items())
assert len(package['files'])==13 and all(hashlib.sha256((PROD/n).read_bytes()).hexdigest()==h and hashlib.sha256((SH/n).read_bytes()).hexdigest()==h for n,h in package['files'].items())
windows=[json.loads(l)for l in(P/'dell-samples.jsonl').read_text().splitlines()];jobs=[v['job']for v in windows if'job'in v]
assert jobs and all(j['cpu_rate']==1666 and j['memory_limit']==1536*1048576 and j['kill_on_close']and j['below_normal']for j in jobs)
cases=[]
for row in read(P/'cases.json'):
 cid=row['catalog_id'];v=read(P/'collected'/str(cid)/'result.json');pi=next(x for x in read(P/'crosshost-results.json')['cases']if x['catalog_id']==cid)
 assert v['passed']and v['restored_preparation_exact']and v['restored_publication_exact']and pi['passed']and pi['prepared_exact_original_pi']and pi['publication_exact_original_pi']
 assert v['harness_sha256']==hashlib.sha256((P/'comparison_case.py').read_bytes()).hexdigest()
 assert pi['limits']['cpu.max']=='20000 100000'and pi['limits']['memory.max']==str(512*1048576)and pi['limits']['memory.swap.max']=='0'and pi['opencv_threads']==1
 assert all(not line.startswith(('oom_kill ','oom '))or line.split()[1]=='0'for line in pi['limits']['memory.events'].splitlines())
 cases.append(dict(catalog_id=cid,camera=row['camera'],groups=v['capability_groups'],native_identity_decisions=v['capability_decisions'],dell_native_and_restored_preparation_exact=True,dell_native_and_restored_publication_exact=True,pi_restored_preparation_exact_original=True,pi_restored_publication_exact_original=True,private_pi_seconds=pi['seconds'],pi_private_peak_mib=int(pi['limits']['memory.peak'])/1048576))
def dist(values):
 v=sorted(values);return dict(count=len(v),median=statistics.median(v),p95=v[min(len(v)-1,int(.95*len(v)))],maximum=max(v))
def apis(samples):return{ep:dist(v['api'][ep]['seconds']*1000 if isinstance(v['api'][ep],dict)else v['api'][ep]*1000 for v in samples)for ep in samples[0]['api']}
allhealth=health+restoration
for row in allhealth:
 for proc in row['heavy']:
  assert set(proc['threads'].values())=={'1'}
  if'limits'in proc:
   assert proc['limits']['cpu.max']in('100000 100000','50000 100000')
   assert all(not line.startswith(('oom_kill ','oom '))or line.split()[1]=='0'for line in proc['limits']['memory.events'].splitlines())
safety=read(P/'safety-results.json');assert safety['passed']and safety['tests']==103
out=dict(passed=True,diagnostic_version='1.0.1',production_version='1.2.140',production_role_changed=False,pi_final_acceptance_unchanged=True,pi_threads=1,dell_workers=3,cases=cases,safety_tests=103,new_boundary_tests=24,pi_native_window_api_ms=apis(health),pi_restoration_window_api_ms=apis(restoration)if restoration else{},dell_lan_api_ms=apis(windows),dell_private_peak_mib=max(j['peak_memory']for j in jobs)/1048576,dell_min_available_mib=min(v['available_bytes']for v in windows)/1048576,pi_min_observed_available_mib=min(v['available_bytes']for v in allhealth if'available_bytes'in v)/1048576,source_files_pi=175,source_pins_dell=172,dell_package_files=13,postflight=read(P/'postflight.json'),limitations=['Frozen private catalog; full1.8GB gallery remains a diagnostic fixture, not a viable per-clip production input.','No new production verifier endpoint, independent service identity, role credential or key ACL was provisioned. Ephemeral in-memory HMAC test is not production authentication qualification.','Synthetic mutation/fallback tests exercise real Coordinator scoring and commit guards with a mocked pixel replay seam; native timeout/disconnect fallback has not been fault-injected live.','Four native grouped/dense cases are qualification coverage, not proof of all-camera accuracy, throughput gain or sub10minute latency.','The private challenge binding is passed as a trusted immutable-by-convention mapping; production must freeze it and obtain current revision bindings independently.','Private native same-host exactness and cross-host original-Pi exactness are asserted; no numeric tolerance is introduced.'])
assert out['postflight']['passed'];(P/'analysis.json').write_text(json.dumps(out,indent=2));print(json.dumps(dict(passed=True,cases=len(cases),groups=sum(v['groups']for v in cases),native_decisions=sum(v['native_identity_decisions']for v in cases),postflight_passed=out['postflight']['passed']),indent=2))
