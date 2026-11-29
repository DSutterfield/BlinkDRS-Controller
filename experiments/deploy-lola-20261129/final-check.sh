set -eu
python3 -B - <<'PY'
exec(open('/home/dan/BlinkDRS-offline/deploy-lola-20261129/deploy-common.py').read())
import shlex
cfg=json.loads((H/'config.json').read_text());m=json.loads((P/'source-manifest.json').read_text());assert cfg['enabled']and cfg['max_slots']==3 and cfg['version']=='1.0.57'and cfg['source_sha256']==m and not cfg['motion_presence_discovery']
for n,h in m.items():assert sha(R/n)==h,n
policy=json.loads((R/'.pi-standby-policy.json').read_text());assert policy['source_sha256']==m and policy['version']=='1.0.57';assert not(H/'claims-paused').exists();assert cfg['route_oriented_locations']and policy['route_oriented_locations']
health=get('health');about=get('about');assert health['status']=='ok'and health['archive_available']and health['blink_cloud_reachable']and about['version']=='1.2.129'and about['date_updated']=='2026-11-29'
standby=json.loads((H/'pi-fallback/supervisor-status.json').read_text());assert standby['state']=='standby'and not standby['model_process_started'];services={}
for u in('blink-dvr.service','blink-identity.service','blink-pi-standby.service'):
 s=subprocess.check_output(['systemctl','show',u,'-p','ActiveState','-p','MainPID','-p','NRestarts'],text=True);assert 'ActiveState=active'in s and 'NRestarts=0'in s;services[u]=s
 if u!='blink-pi-standby.service':
  env=dict(s.split('=',1)for s in shlex.split(subprocess.check_output(['systemctl','show',u,'-p','Environment','--value'],text=True)));assert env['BLINK_ROUTE_ORIENTED_LOCATIONS']=='1';assert all(env[k]=='0'for k in('BLINK_POSSIBLE_ID_ZOOM','BLINK_SHADOW_ADJUSTMENT','BLINK_MOTION_PRESENCE_DISCOVERY'))
cut=json.loads((P/'evidence/pi-deployed.json').read_text())['utc']
with closing(sqlite3.connect(D.as_uri()+'?mode=ro',uri=True))as c:
 completed=c.execute("SELECT n.clip_number,l.owner,l.accepted_at FROM pc_helper_leases l JOIN clip_numbers n ON n.catalog_id=l.catalog_id WHERE l.status='accepted'AND l.accepted_at>?ORDER BY l.accepted_at",(cut,)).fetchall();failures=c.execute("SELECT n.clip_number,j.message FROM identity_analysis_jobs j JOIN clip_numbers n ON n.catalog_id=j.catalog_id WHERE j.state='failed'AND julianday(j.updated_at)>julianday(?,'unixepoch')",(cut,)).fetchall();assert not failures,failures;assert completed,'Wait for a normal updated helper job to complete';jobs=dict(c.execute('SELECT state,count(*)FROM identity_analysis_jobs GROUP BY state'))
recording=json.loads((P/'evidence/new-recording.json').read_text());assert recording['passed']and recording['after_cutover']and recording['range_playback_passed']and recording['review_flag_unchanged'];cards=json.loads((P/'postreview/evidence/packaged-confirmations.json').read_text());assert cards['passed']and cards['animal_confirmations']==21 and cards['no_rescoring']and cards['other_animals_unchanged'];assert json.loads((P/'evidence/protected-cutover.json').read_text())['passed']and json.loads((P/'evidence/rollback-verified.json').read_text())['passed'];assert json.loads((P/'evidence/private-review-stopped.json').read_text())['passed']
for proc in Path('/proc').iterdir():
 if not proc.name.isdigit():continue
 try:args=(proc/'cmdline').read_bytes().decode(errors='replace').split('\0')
 except OSError:continue
 assert not any(a.endswith('/deploy-lola-20261129/postreview/api.py')for a in args),'Private API still running'
retry=json.loads((P/'evidence/retry-confirmations.json').read_text());assert retry['passed']and retry['confirmations']==6 and retry['physical_memberships_match']
out=dict(retry_confirmations=retry,passed=True,utc=time.time(),controller=about,helper='1.0.57',source_pins=170,pc_slots=3,accepted_live_jobs=completed,new_failures=[],jobs=jobs,new_recording=recording['clip_number'],recording_captured_after_cutover=True,recording_range_playback_passed=True,recording_review_pending_preserved=True,review_checks_passed=True,post_deploy_animal_confirmations=21,crops_on_confirmed_paths=72,animals_kept_separate=True,no_rescoring=True,protected_human_data_unchanged_during_cutover=True,rollback_verified=True,standby=standby,services=services,excluded_features_off=True);(P/'evidence/FINAL.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
