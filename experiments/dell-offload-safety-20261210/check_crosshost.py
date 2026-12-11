"""After native four-case completion, transport pinned private outputs to Pi.

Only isolated rollback scoring; no source deployment, live claims or acceptance.
"""
from pathlib import Path
import json, hashlib, shutil, subprocess, time
P=Path(__file__).resolve().parent
REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll'
RP='/home/dan/BlinkDVR/.deployment-checks/dell-offload-safety-20261210'
assert json.loads((P/'native-completed.json').read_text())['passed']
def remote(name):
    r=subprocess.run(['dotnet',REMOTE,str(P/name)],text=True,capture_output=True,timeout=30)
    if r.returncode:raise RuntimeError(r.stderr[:200])
    return r.stdout
results=[]
for case in json.loads((P/'cases.json').read_text()):
    cid=case['catalog_id'];dest=P/'incoming'/str(cid);dest.mkdir(parents=True,exist_ok=False)
    for src,target in [('result.json','native-result.json'),('recovered-values.json','recovered-values.json'),('capabilities.json','capabilities.json')]:shutil.copyfile(P/'collected'/str(cid)/src,dest/target)
    shutil.copyfile(P.parent/'dell-shadow-verifier-20261210/collected/pi/runs'/('pi-shadow-'+str(cid))/'result.json',dest/'golden-pi-result.json')
    pins={f.name:hashlib.sha256(f.read_bytes()).hexdigest()for f in dest.iterdir()};(dest/'input-hashes.json').write_text(json.dumps(pins,indent=2))
    script=P/('restore-'+str(cid)+'.sh');script.write_text('set -eu\nmkdir -p '+RP+'/incoming/'+str(cid)+'\n',newline='\n');remote(script.name)
    for f in dest.iterdir():subprocess.run(['dotnet',REMOTE,'upload',str(f),RP+'/incoming/'+str(cid)+'/'+f.name],check=True)
    script.write_text('set -eu\nsudo -n systemd-run --unit=blink-offload-restore-'+str(cid)+'-20261210 --property=User=dan --property=CPUQuota=20% --property=MemoryMax=512M --property=MemorySwapMax=0 --property=Nice=19 --property=IOWeight=1 --property=RuntimeMaxSec=600 /home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B '+RP+'/pi_restore_check.py '+str(cid)+'\n',newline='\n');remote(script.name)
    try:
        started=time.time()
        while time.time()-started<620:
            check=P/('restore-state-'+str(cid)+'.sh');check.write_text('set -eu\npython3 - <<\'PY\'\nfrom pathlib import Path\nimport json,subprocess\np=Path('+repr(RP+'/incoming/'+str(cid)+'/pi-restoration-result.json')+')\nv=json.loads(p.read_text()) if p.exists() else dict(state=subprocess.check_output(["systemctl","show","blink-offload-restore-'+str(cid)+'-20261210","-p","ActiveState","--value"],text=True).strip())\nprint(json.dumps(v))\nPY\n',newline='\n')
            state=json.loads(remote(check.name))
            if state.get('passed'):
                results.append(state);print(json.dumps(state),flush=True);break
            if state.get('state')not in ('active','activating'):raise RuntimeError('Private restored scoring failed; inspect private unit '+str(cid))
            health=json.loads(remote('health.sh'));assert all(v['seconds']<1.5 for v in health['api'].values());assert not health['api']['liveview/status'].get('active') and health['api']['liveview/recording'].get('state') in ('idle','saved')
            with(P/'restoration-health.jsonl').open('a')as f:f.write(json.dumps(health)+'\n')
            time.sleep(5)
        else:raise TimeoutError('Private restored scoring deadline')
    except BaseException:
        stop=P/('stop-private-restore-'+str(cid)+'.sh');stop.write_text('set -eu\nsudo -n systemctl stop blink-offload-restore-'+str(cid)+'-20261210\n',newline='\n');remote(stop.name)
        raise
(P/'crosshost-results.json').write_text(json.dumps(dict(passed=True,cases=results,pi_final_acceptance_unchanged=True),indent=2))
