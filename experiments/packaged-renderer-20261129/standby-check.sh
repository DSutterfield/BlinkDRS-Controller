set -eu
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B - <<'PY'
from pathlib import Path
import json,hashlib,sys,importlib.util,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/packaged-renderer-20261129').resolve();R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');m=json.loads((P/'manifest.json').read_text());cfg=json.loads((H/'config.json').read_text());policy=json.loads((R/'.pi-standby-policy.json').read_text());policy.update(version='1.0.56',date_updated='2026-11-29',source_sha256=m);cfg.update(policy);cfg['enabled']=True
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();sys.path.insert(0,str(P/'source'));spec=importlib.util.spec_from_file_location('isolated_fallback_pin_check',R/'pi_fallback_worker.py');worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker);worker.verify(P/'source',cfg,sha(R/'pi_fallback_worker.py'))
T=P/'standby-check';T.mkdir(exist_ok=True);cfg['enabled']=False;(T/'config.json').write_text(json.dumps(cfg));f=T/'policy.json';f.write_text(json.dumps(policy));result=json.loads(subprocess.check_output([sys.executable,'-B',str(R/'pi_standby_supervisor.py'),'--root',str(T),'--source',str(P/'source'),'--worker',str(R/'pi_fallback_worker.py'),'--policy',str(f),'--self-sha',sha(R/'pi_standby_supervisor.py'),'--worker-sha',sha(R/'pi_fallback_worker.py'),'--policy-sha',sha(f),'--check'],text=True));assert not result['eligible']and not result['model_process_started']
out=dict(passed=True,pins=162,assets_and_renderer_verified=True,model_process_started=False,live_standby_unchanged=True);(P/'evidence/standby-check.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
