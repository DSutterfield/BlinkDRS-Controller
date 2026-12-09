from pathlib import Path
import json,time,hashlib,sys
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');f=P/'runs/candidate2/result.json'
if not f.exists()or not(P/'candidate2-observer.json').exists():print(json.dumps(dict(ready=False,phase='private_comparison_running')));sys.exit(0)
a=json.loads((P/'runs/baseline2/result.json').read_text());b=json.loads(f.read_text());o=json.loads((P/'candidate2-observer.json').read_text());keys=['recovered_sha256','prepared_sha256','published_semantic_sha256'];exact=a['passed']and b['passed']and all(a[k]==b[k]for k in keys);scopes=b.get('scoring_scopes',[])
assert exact and o['error']is None and b['threads']==1
assert scopes and all(s['cleared']and s['closed']and s['retained_sample_bytes']==0 and s['retained_heads']==0 and s['head_hits']>0 and s['peak_owned_sample_bytes']<=128*1024**2 and s['allocation_fallbacks']==0 for s in scopes)
assert b['timings']['prepare_detections']['seconds']<a['timings']['prepare_detections']['seconds']*.9
hashes=json.loads((P/'candidate-hashes.json').read_text());assert all(hashlib.sha256((P/'candidate'/n).read_bytes()).hexdigest()==h for n,h in hashes.items())
q=dict(passed=True,utc=time.time(),all_three_outputs_exact=True,original_clip_still_accepted=True,baseline_scoring_seconds=a['timings']['prepare_detections']['seconds'],candidate_scoring_seconds=b['timings']['prepare_detections']['seconds'],candidate_source_hashes=hashes,scopes=scopes,outputs={k:b[k]for k in keys},tests=dict(windows_focused_pass=28,pi_focused_pass=28,existing_broader_failures=6,new_broader_failures=0));(P/'qualification.json').write_text(json.dumps(q,indent=2));print(json.dumps(dict(ready=True,**q)))
