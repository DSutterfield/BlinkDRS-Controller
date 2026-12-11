from pathlib import Path
import json,zipfile,statistics,hashlib
P=Path(__file__).resolve().parent;Z=zipfile.ZipFile(P/'private-results.zip');DV=P.parent/'dell-private-verifier-20261210'
read=lambda n:json.loads(Z.read(n))
out={'ordinary_zlib':read('pi-exact-preparation-20261210/result.json'),'delta_rle':read('pi-exact-fastcache-20261210/result.json'),'compact_references':read('pi-compact-references-20261210/result.json'),'qualification':read('pi-compact-references-20261210/qualification.json'),'dell_cases':[],'cross_platform_scores':json.loads((DV/'score-difference-analysis.json').read_text())}
# Exclude individual scores and any raw observations. Digests, counts and timing
# evidence are sufficient to reproduce the published comparison.
for d in sorted((DV/'collected').iterdir()):
 v=json.loads((d/'result.json').read_text());out['dell_cases'].append(dict(case=d.name,**{k:v[k]for k in('catalog_id','passed','replay_seconds','prepare_seconds','recovered_sha256','prepared_sha256','publication_sha256','publication_context_sha256','recovered_count','prepared_count','live_catalog_not_opened')}))
def dist(vals):
 vals=sorted(vals);return dict(count=len(vals),median=statistics.median(vals),p95=vals[min(len(vals)-1,int(.95*len(vals)))],maximum=max(vals))if vals else{}
for dirname in('pi-exact-preparation-20261210','pi-exact-fastcache-20261210'):
 samples=[json.loads(l)for l in Z.read(dirname+'/observer-samples.jsonl').splitlines()];out[dirname+'_resources']=dict(observer_passed=read(dirname+'/observer-result.json')['passed'],samples=len(samples))
 out[dirname+'_resources'].update(minimum_host_available_mib=min(s['available_bytes']for s in samples)/1048576,peak_unit_mib=max(int(s.get('resources',{}).get('memory.peak',0))for s in samples)/1048576,oom_kills=max([int(l.split()[1])for s in samples for l in s.get('resources',{}).get('memory.events','').splitlines()if l.startswith('oom_kill ')]+[0]))
 # The native observer's public numerical fields are summarized separately from
 # its private process/claim observations.
 if samples and 'api'in samples[0]:out[dirname+'_resources']['api_seconds']={ep:dist(s['api'][ep]for s in samples if isinstance(s['api'].get(ep),(int,float)))for ep in samples[0]['api']}
native=[json.loads(l)for l in(DV/'native-samples.jsonl').read_text().splitlines()];jobs=[s['job']for s in native if 'job'in s]
assert all(j['memory_limit']==1536*1048576 and j['cpu_rate']==1666 and j['kill_on_close']and j['below_normal']for j in jobs)
out['dell_private_resources']=dict(samples=len(native),minimum_available_mib=min(s['available_bytes']for s in native)/1048576,maximum_job_peak_mib=max(j['peak_memory']for j in jobs)/1048576,aggregate_cpu_equivalent=1,job_limit_mib=1536,kill_on_close=True,below_normal=True,api_seconds={ep:dist(s['api'][ep]for s in native)for ep in native[0]['api']})
out['compact_references'].pop('samples',None);out['evidence_zip_sha256']=hashlib.sha256((P/'private-results.zip').read_bytes()).hexdigest()
(P/'experiments-analysis.json').write_text(json.dumps(out,indent=2));print('Curated exact hashes and measured timings; raw media, scores and fixture data excluded')
