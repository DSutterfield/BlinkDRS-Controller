set -eu
P=/home/dan/BlinkDVR/.deployment-checks/scoring-overnight-20261209
python3 -B "$P/observer.py" --config "$P/observer-config.json" --once
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,time,hashlib,shutil,os,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/scoring-overnight-20261209');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller');cfg=json.loads((P/'observer-config.json').read_text());c=json.loads((H/'config.json').read_text());v=json.loads((P/'preflight-sample.json').read_text());assert time.time()<cfg['window_start_utc']
assert c['prepared_identity_scoring']is True and c['max_slots']==3 and c['validation_frame_cache_mb']==128 and not(H/'claims-paused').exists();assert c.get('validation_cache_audit_directory','')==''
assert len(c['source_sha256'])==172 and all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in c['source_sha256'].items());assert v['api']['health']['ok']and v['api']['health']['payload']['status']=='ok'and v['database']['index_definition']
for p in v['processes']:
 if p['environment'].get('BLINK_ROUTE_SOURCE_IO_SECONDS')=='120':
  assert all(p['environment'].get(k)=='1'for k in('BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS'));assert p['limits']['memory.max']=='1610612736'and p['limits']['memory.swap.max']=='0'and p['limits']['cpu.max']=='100000 100000'
with urlopen('http://127.0.0.1:8000/api/v1/about',timeout=3)as r:about=json.load(r)
assert about['version']=='1.2.139'
backup=P/'helper-config-before-audit.json';assert not backup.exists();shutil.copyfile(H/'config.json',backup);os.chmod(backup,0o600);(P/'cache-audit').mkdir(mode=0o700)
c['validation_cache_audit_directory']=cfg['audit_directory'];t=H/'config.overnight-start.json';t.write_text(json.dumps(c,indent=2));os.chmod(t,0o600);os.replace(t,H/'config.json')
out=dict(utc=time.time(),config=cfg,controller=about['version'],date_updated=about['date_updated'],source_pins=172,source_hashes_exact=True,prepared_scoring=True,frame_cache_mb=128,production_services={},observer_sha256=hashlib.sha256((P/'observer.py').read_bytes()).hexdigest(),service_sha256=hashlib.sha256((P/'blink-scoring-overnight-20261209.service').read_bytes()).hexdigest(),audit_only_config_change=True,claims_paused=False)
for u in('blink-dvr','blink-identity','blink-pi-standby','smbd'):out['production_services'][u]=subprocess.check_output(['systemctl','show',u,'-p','MainPID','-p','NRestarts','-p','ActiveState'],text=True);assert 'ActiveState=active'in out['production_services'][u]
(P/'setup.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items()if k!='production_services'}))
PY
sudo -n systemd-analyze verify "$P/blink-scoring-overnight-20261209.service"
sudo -n install -o root -g root -m 0644 "$P/blink-scoring-overnight-20261209.service" /etc/systemd/system/blink-scoring-overnight-20261209.service
sudo -n systemctl daemon-reload
sudo -n systemctl enable --now blink-scoring-overnight-20261209.service
systemctl show blink-scoring-overnight-20261209.service -p MainPID -p ActiveState -p NRestarts -p MemoryMax -p CPUQuotaPerSecUSec
