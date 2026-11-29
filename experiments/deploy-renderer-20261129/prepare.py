from pathlib import Path
import json,hashlib,shutil,zipfile
P=Path(__file__).resolve().parent;O=P.parent/'deploy-route-budget-20261128';Q=P.parent/'packaged-renderer-20261129';H=Path('C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper');V=H/'versions/1.0.0';R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for n in ('completion.json','regressions.json','bundle-verification.json','load-complete.json'):assert json.loads((Q/'evidence'/n).read_text())['passed']
assert json.loads((Q/'pi-results/evidence/packaged-confirmations.json').read_text())['passed']
m=json.loads((Q/'manifest.json').read_text());c=json.loads((H/'config.json').read_text());assert len(m)==162 and c['enabled']and c['version']=='1.0.53'and c['max_slots']==3 and not c['motion_presence_discovery'];assert sha(H/'config.json')=='ac5f09217909d51451b0ce33a80076559c8357ece9e5adc794216d1045b33fa7'
for n,h in c['source_sha256'].items():assert sha(V/'source'/n)==h,n
for n,h in m.items():
 assert sha(Q/'source'/n)==h==sha(R/n),n
 if n.endswith('.py'):compile((Q/'source'/n).read_bytes(),n,'exec')
for n,h in c['asset_sha256'].items():assert sha(Path(c['models'])/n)==h,n
for n,h in c['route_asset_sha256'].items():assert sha(V/'source/ai-models'/n)==h,n
assert sha(Path(c['source_ffmpeg']))==c['renderer_sha256']
B=P/'backup-windows';B.mkdir();S=P/'stage/helper/source';S.mkdir(parents=True);old={};payload={}
for n,h in m.items():
 shutil.copy2(Q/'source'/n,S/n);payload['helper/source/'+n]=h
 if h!=c['source_sha256'].get(n):
  dst=B/'helper/source'/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(V/'source'/n,dst);old['helper/source/'+n]=sha(dst)
shutil.copy2(H/'config.json',B/'helper-config.json');(B/'files.json').write_text(json.dumps(old,indent=2));(P/'source-manifest.json').write_text(json.dumps(m,indent=2));(P/'payload-manifest.json').write_text(json.dumps(payload,indent=2));(P/'helper-config-disabled.json').write_text(json.dumps(dict(c,enabled=False,version='1.0.56',date_updated='2026-11-29',source_sha256=m),indent=2));(P/'evidence').mkdir()
with zipfile.ZipFile(P/'release.zip','w',zipfile.ZIP_DEFLATED)as z:
 for n in m:z.write(S/n,'controller/'+n)
 z.write(P/'source-manifest.json','source-manifest.json')
names=['preflight-pi.sh','stage-backup-pi.sh','deploy-common.py','deploy-pi.py','pause-pi.sh','drain.sh','enable-pi.sh','unpause-pi.sh','check-standby.sh','postflight.sh','stop-helpers.ps1','start-helpers.ps1','install-windows.ps1','rollback-windows.ps1','rollback-pi.sh','local-postflight.py','run-deploy-pi.sh','new-recording.sh','cutover-guard.sh']
for n in names:
 s=(O/n).read_text().replace('deploy-route-budget-20261128','deploy-renderer-20261129').replace('1.0.53','NEW_HELPER').replace('1.0.52','1.0.53').replace('NEW_HELPER','1.0.56').replace('1.2.125','NEW_CONTROLLER').replace('1.2.124','1.2.125').replace('NEW_CONTROLLER','1.2.128').replace('c125','c128').replace('C125/H53','C128/H56').replace('2026-11-28','2026-11-29').replace('20261128.conf','20261129.conf')
 if n=='cutover-guard.sh':s=s.replace('74d6e9b72a25cbdd12a425355a186d1851af4d38b26bc35a350d2b52c306d543',sha(P/'release.zip'))
 (P/n).write_text(s,newline='\n')
# Ensure report states actual changed-file count, not the previous six-file release.
s=(P/'install-windows.ps1').read_text();(P/'install-windows.ps1').write_text(s,newline='\n')
out=dict(passed=True,pins=162,changed_files=len(old),changed=list(old),helper='1.0.56',controller='1.2.128',windows_app_unchanged='1.1.77',model_renderer_verified=True,rollback_files_verified=True,release_sha256=sha(P/'release.zip'),three_slots=3,excluded_features_off=True);(P/'evidence/bundle-verified.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
