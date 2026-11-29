set -eu
python3 -B - <<'PY'
exec(open('/home/dan/BlinkDRS-offline/deploy-renderer-20261129/deploy-common.py').read())
cfg=json.loads((H/'config.json').read_text())
assert cfg['enabled'] and cfg['max_slots']==3 and cfg['version']=='1.0.56'
for n,h in cfg['source_sha256'].items():assert sha(R/n)==h,n
health=get('health');about=get('about');assert health['status']=='ok' and health['blink_cloud_reachable'] and about['version']=='1.2.128'
with closing(sqlite3.connect(D.as_uri()+'?mode=ro',uri=True))as c:
 c.row_factory=sqlite3.Row
 jobs=dict(c.execute('SELECT state,count(*) FROM identity_analysis_jobs GROUP BY state'))
 latest=[dict(r)for r in c.execute('SELECT c.*,n.clip_number,j.state AS analysis_state,j.message AS analysis_message FROM clips c LEFT JOIN clip_numbers n ON n.catalog_id=c.id LEFT JOIN identity_analysis_jobs j ON j.catalog_id=c.id ORDER BY c.id DESC LIMIT 10')]
 leases=[dict(r)for r in c.execute("SELECT catalog_id,owner,status FROM pc_helper_leases WHERE status='leased'")]
 if leases or not jobs.get('queued',0):system('start','blink-pi-standby.service')
 confirmed=[r[0]for r in c.execute('SELECT DISTINCT d.catalog_id FROM clip_detections d JOIN clips c ON c.id=d.catalog_id WHERE d.confirmed=1 AND c.local_present=1 AND c.id<39430 ORDER BY c.id DESC LIMIT 2')]
 reviews=[]
 for cid in confirmed:
  a=get(f'clips/catalog/{cid}/identities');b=get(f'clips/catalog/{cid}/identities')
  assert a==b,('unstable labels',cid)
  reviews.append(dict(catalog_id=cid,clip_number=c.execute('SELECT clip_number FROM clip_numbers WHERE catalog_id=?',(cid,)).fetchone()[0],labels=a,stable=True))
 env={}
 for unit in ('blink-dvr.service','blink-identity.service'):
  v=subprocess.check_output(['systemctl','show',unit,'-p','Environment','--value'],text=True)
  for key in ('BLINK_POSSIBLE_ID_ZOOM','BLINK_SHADOW_ADJUSTMENT','BLINK_MOTION_PRESENCE_DISCOVERY'):assert key+'=0' in v,(unit,key)
  env[unit]=subprocess.check_output(['systemctl','show',unit,'-p','ActiveState','-p','MainPID','-p','NRestarts'],text=True)
 out=dict(passed=True,utc=time.time(),health=health,about=about,jobs=jobs,latest=latest,leases=leases,reviews=reviews,services=env,standby_unit=subprocess.check_output(['systemctl','is-active','blink-pi-standby.service'],text=True).strip(),standby=json.loads((H/'pi-fallback/supervisor-status.json').read_text()),pc_slots=3,source_pins=len(cfg['source_sha256']),excluded_features_off=True)
 (P/'evidence/postflight.json').write_text(json.dumps(out,indent=2));print(json.dumps(dict(passed=True,jobs=jobs,latest=[{k:r[k]for k in ('clip_number','captured_at','analysis_state')}for r in latest[:6]],leases=leases,reviews=[dict(clip_number=r['clip_number'],stable=r['stable'])for r in reviews],standby=out['standby'])))
PY
