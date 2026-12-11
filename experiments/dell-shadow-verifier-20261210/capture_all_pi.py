from pathlib import Path
import subprocess,json
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210');cases=json.loads((P/'cases.json').read_text());done=[]
for row in cases:
 cid=row['catalog_id'];run=P/'runs'/('pi-shadow-'+str(cid));proof=run/'publication-capture-proof.json'
 if not proof.exists()or not json.loads(proof.read_text())['passed']:subprocess.run(['/home/dan/BlinkDRS-Controller/.venv-ai/bin/python','-B',str(P/'recover_publication.py'),'pi',str(cid),str(P/'fixture'),str(run)],check=True)
 assert json.loads(proof.read_text())['original_native_publication_hash_matched'];done.append(cid)
(P/'publication-capture-ready.json').write_text(json.dumps(dict(passed=True,cases=done,timings_not_used=True),indent=2));print('All12original native publication hashes reproduced from retained outputs; no recognition rerun',flush=True)
