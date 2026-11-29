from pathlib import Path
import json,hashlib,shutil,zipfile
P=Path(__file__).resolve().parent;O=P.parent/'deploy-renderer-20261129';Q=P.parent/'packaged-lola-20261129'
H=Path('C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper');V=H/'versions/1.0.0';R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert json.loads((Q/'FINAL.json').read_text())['passed']
m=json.loads((Q/'manifest.json').read_text());c=json.loads((H/'config.json').read_text());assert len(m)==170 and c['enabled']and c['version']=='1.0.56'and c['max_slots']==3 and not c['motion_presence_discovery']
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
  src=V/'source'/n;old['helper/source/'+n]=sha(src)if src.exists()else None
  if src.exists():
   dst=B/'helper/source'/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst);assert sha(dst)==old['helper/source/'+n]
shutil.copy2(H/'config.json',B/'helper-config.json')
(B/'files.json').write_text(json.dumps(old,indent=2));(P/'source-manifest.json').write_text(json.dumps(m,indent=2));(P/'payload-manifest.json').write_text(json.dumps(payload,indent=2))
(P/'helper-config-disabled.json').write_text(json.dumps(dict(c,enabled=False,version='1.0.57',date_updated='2026-11-29',source_sha256=m,contract='animal-route-replay-v5',route_oriented_locations=True),indent=2));(P/'evidence').mkdir()
with zipfile.ZipFile(P/'release.zip','w',zipfile.ZIP_DEFLATED)as z:
 for n in m:z.write(S/n,'controller/'+n)
 z.write(P/'source-manifest.json','source-manifest.json')
names=['preflight-pi.sh','stage-backup-pi.sh','deploy-common.py','deploy-pi.py','pause-pi.sh','drain.sh','enable-pi.sh','unpause-pi.sh','check-standby.sh','postflight.sh','stop-helpers.ps1','start-helpers.ps1','install-windows.ps1','rollback-windows.ps1','rollback-pi.sh','local-postflight.py','run-deploy-pi.sh','new-recording.sh','cutover-guard.sh']
for n in names:
 s=(O/n).read_text(encoding='utf-8').replace('deploy-renderer-20261129','deploy-lola-20261129')
 s=s.replace('1.0.56','NEW_HELPER').replace('1.0.53','1.0.56').replace('NEW_HELPER','1.0.57')
 s=s.replace('1.2.128','NEW_CONTROLLER').replace('1.2.125','1.2.128').replace('NEW_CONTROLLER','1.2.129').replace('c128','c129').replace('C128/H56','C129/H57').replace('animal-route-replay-v4','animal-route-replay-v5').replace('pins=162','pins=170').replace('len(m)==162','len(m)==170').replace('source_pins=162','source_pins=170')
 s=s.replace('cat_presence_paths=True,motion_presence_discovery=False','cat_presence_paths=True,motion_presence_discovery=False,route_oriented_locations=True')
 if n=='deploy-pi.py':s=s.replace("newenv='[Service]\\n", "newenv='[Service]\\nEnvironment=\"BLINK_ROUTE_ORIENTED_LOCATIONS=1\"\\n")
 if n=='check-standby.sh':s=s.replace("env['BLINK_CAT_PRESENCE_PATHS']=='1'", "env['BLINK_ROUTE_ORIENTED_LOCATIONS']=='1'and env['BLINK_CAT_PRESENCE_PATHS']=='1'").replace('source_policy_v4_compatible','source_policy_v5_compatible')
 if n=='local-postflight.py':s=s.replace("env['BLINK_POSSIBLE_ID_ZOOM']==", "env['BLINK_ROUTE_ORIENTED_LOCATIONS']=='1'and env['BLINK_POSSIBLE_ID_ZOOM']==")
 if n=='rollback-pi.sh':
  s=s.replace("assert h and sha(B/'source'/n)==h,n", "assert h is None or sha(B/'source'/n)==h,n")
  s=s.replace("for n in old:replace(B/'source'/n,R/n)", "for n,h in old.items():\n if h:replace(B/'source'/n,R/n)\n else:\n  target=(R/n).resolve();assert target.parent==R.resolve();target.unlink(missing_ok=True)")
 if n=='cutover-guard.sh':s=s.replace('bf3ce056cfb4ac45f3e6aa797fcfbdcd4278e79a2c7b45f1bce0a2c7bd7afde5',sha(P/'release.zip'))
 (P/n).write_text(s,encoding='utf-8',newline='\n')
out=dict(passed=True,pins=170,changed_files=len(old),added_files=sum(v is None for v in old.values()),changed=list(old),helper='1.0.57',controller='1.2.129',windows_app_unchanged='1.1.77',rollback_files_verified=True,release_sha256=sha(P/'release.zip'),three_slots=3,route_oriented_locations=True,excluded_features_off=True)
(P/'evidence/bundle-verified.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
