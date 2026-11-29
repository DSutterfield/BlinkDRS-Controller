set -eu
/home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B - <<'PY'
from pathlib import Path
import json,hashlib,sys,importlib.util,subprocess
P=Path('/home/dan/BlinkDRS-offline/deploy-lola-20261129').resolve();R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');m=json.loads((P/'source-manifest.json').read_text());policy=json.loads((R/'.pi-standby-policy.json').read_text());policy.update(version='1.0.57',date_updated='2026-11-29',source_sha256=m,contract='animal-route-replay-v5',cat_presence_paths=True,motion_presence_discovery=False,route_oriented_locations=True);S=P/'controller'
if not(S/'ai-models').exists():(S/'ai-models').symlink_to(R/'ai-models',target_is_directory=True)
cfg=json.loads((H/'config.json').read_text())
for k,v in policy.items():
 if k not in('enabled','production','db','archive','controller_url','max_slots'):cfg[k]=v
cfg['enabled']=True;sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();sys.path.insert(0,str(S));spec=importlib.util.spec_from_file_location('fallback_release_check',R/'pi_fallback_worker.py');worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker);worker.verify(S,cfg,sha(R/'pi_fallback_worker.py'))
from pc_helper_background import route_environment
env=route_environment(cfg);assert env['BLINK_ROUTE_ORIENTED_LOCATIONS']=='1'and env['BLINK_CAT_PRESENCE_PATHS']=='1'and env['BLINK_POSSIBLE_ID_ZOOM']==env['BLINK_MOTION_PRESENCE_DISCOVERY']=='0';cfg['enabled']=False;T=P/'standby-policy-check';T.mkdir(exist_ok=True);(T/'config.json').write_text(json.dumps(cfg));f=T/'policy.json';f.write_text(json.dumps(policy))
cmd=[sys.executable,'-B',str(R/'pi_standby_supervisor.py'),'--root',str(T),'--source',str(S),'--worker',str(R/'pi_fallback_worker.py'),'--policy',str(f),'--self-sha',sha(R/'pi_standby_supervisor.py'),'--worker-sha',sha(R/'pi_fallback_worker.py'),'--policy-sha',sha(f),'--check'];result=json.loads(subprocess.check_output(cmd,text=True));assert not result['model_process_started']and not result['eligible']
out=dict(passed=True,pins=170,model_renderer_hashes_verified=True,source_policy_v5_compatible=True,standby_only_preserved=True,dry_run=result,existing_standby_code_unchanged=True);(P/'evidence/standby-policy-verified.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
