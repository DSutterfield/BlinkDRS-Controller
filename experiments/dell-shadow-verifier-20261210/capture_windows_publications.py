"""Capture recorded Dell publications on Windows laptop; never a Dell timing trial."""
from pathlib import Path
import subprocess,json,time
from pair_results import compare_pair
P=Path(__file__).resolve().parent;PY='C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper/versions/1.0.0/python/python.exe';cases=json.loads((P/'cases.json').read_text());done=[];start=time.time()
while time.time()-start<7200:
 if(P/'coordinator-error.json').exists():raise RuntimeError('Native comparison coordination stopped')
 ready=json.loads((P/'coordinator-state.json').read_text()).get('compared',[])
 for row in cases:
  cid=row['catalog_id']
  if cid not in ready or cid in done:continue
  right=P/'collected/dell'/('dell-shadow-'+str(cid));proof=right/'publication-capture-proof.json'
  if not proof.exists()or not json.loads(proof.read_text())['passed']:
   subprocess.run([PY,'-B',str(P/'recover_publication.py'),'dell',str(cid),str(P/'fixture'),str(right)],check=True,creationflags=0x08004000)
  assert json.loads(proof.read_text())['original_native_publication_hash_matched'];v=compare_pair(P/'collected/pi/runs'/('pi-shadow-'+str(cid)),right,cid);assert not v['publication_semantics_pending'];(P/'comparisons'/(str(cid)+'.json')).write_text(json.dumps(v,indent=2));done.append(cid);(P/'publication-capture-progress.json').write_text(json.dumps(dict(cases=done,timings_not_used=True)))
 if len(done)==12:break
 time.sleep(3)
else:raise TimeoutError('Publication capture session deadline')
(P/'publication-captures-complete.json').write_text(json.dumps(dict(passed=True,cases=done,timings_not_used=True),indent=2));print('All24publication captures match their original native hashes exactly',flush=True)
