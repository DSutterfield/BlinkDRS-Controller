python3 -B - <<'PY'
from pathlib import Path
import json,hashlib,subprocess,statistics,math,collections
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-memory-20261202')
subprocess.run(['python3','-B',str(p/'memory-review-state.py')],check=True)
baseline=p/'profile-loaded-40907';comparisons=[]
for name in('released','lean','full-release','bank-replay','full-banked-reference'):
 candidate=p/('profile-'+name+'-40907')
 if not(candidate/'result.json').exists():continue
 result=json.loads((candidate/'result.json').read_text());check=dict(mode=name,passed=result['passed'])
 if result['passed']:
  for file in('replayed.json','published.json','review-state.json'):
   a=(baseline/file).read_bytes();b=(candidate/file).read_bytes();check[file]=dict(byte_identical=a==b,semantic_equal=json.loads(a)==json.loads(b),baseline_sha256=hashlib.sha256(a).hexdigest(),candidate_sha256=hashlib.sha256(b).hexdigest())
 comparisons.append(check)
rss=[json.loads(l)for l in(p/'rss-samples.jsonl').read_text().splitlines()];http=[json.loads(l)for l in(p/'http-samples.jsonl').read_text().splitlines()]
profiles=[]
for f in sorted(p.glob('profile-*/result.json')):
 result=json.loads(f.read_text());mode=result['mode'];release=next((s for s in result.get('stages',[])if s['event']=='released'),None)
 profile=dict(mode=mode,result=result,peak_worker_tree_mib=max((r['rss_bytes']/1024**2 for r in rss if r['mode']==mode),default=0))
 if release:profile['release']=release;profile['post_release_peak_worker_tree_mib']=max((r['rss_bytes']/1024**2 for r in rss if r['mode']==mode and r['utc']>=release['utc']),default=0)
 values=[r for r in http if r['mode']==mode];durations=sorted(r['seconds']for r in values)
 profile['http']=dict(n=len(values),errors=sum(bool(r['error'])for r in values),p95_seconds=durations[math.ceil(.95*len(values))-1]if values else None,max_seconds=max(durations,default=None))
 if(f.parent/'published.json').exists():profile['published_subject_types']=dict(collections.Counter(row['subject_type']for row in json.loads((f.parent/'published.json').read_text())))
 profiles.append(profile)
out=dict(comparisons=comparisons,profiles=profiles,regression=json.loads((p/'handoff-regression.json').read_text()),prepared=json.loads((p/'prepared.json').read_text()),maintenance_regression=json.loads((p/'maintenance-regression.json').read_text())if(p/'maintenance-regression.json').exists()else None,fencing_regression=json.loads((p/'regression.json').read_text()),candidate_sha256=hashlib.sha256((p/'pi_memory_worker_candidate.py').read_bytes()).hexdigest())
out['frame_store_regression']=json.loads((p/'frame-store-regression.json').read_text())
out['discarded_periodic_maintenance_regression']=out.pop('maintenance_regression')
for name in('spool-cleanup','motion-equivalence','association-scope'):
 if(p/(name+'-regression.json')).exists():out[name+'_regression']=json.loads((p/(name+'-regression.json')).read_text())
(p/'profile-comparison.json').write_text(json.dumps(out,indent=2));print(json.dumps(dict(comparisons=comparisons,profiles=[{k:v for k,v in q.items()if k!='result'}for q in profiles])))
PY

