"""Serial one-thread private Pi replay/scoring/publication; never live acceptance."""
from pathlib import Path
from contextlib import closing
import os,sys,json,time,hashlib,shutil,zipfile,sqlite3,traceback,gc
P=Path(__file__).resolve().parent;R=Path('/home/dan/BlinkDRS-Controller');C=Path('/home/dan/BlinkDVR/.deployment-checks/dell-analysis-profile-20261214/corpus')
sys.path[:0]=[str(R/'tools/dell-verifier'),str(R)];from semantic_check import compare,safe
def save(name,value):
 f=P/name;t=f.with_suffix('.partial');t.write_text(json.dumps(value));os.replace(t,f)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for data in iter(lambda:f.read(1024**2),b''):h.update(data)
 return h.hexdigest()
state=dict(state='starting',utc=time.time(),results=[],live_catalog_writes=0)
try:
 deadline=time.time()+120
 while not(P/'performance-gate.json').exists():
  save('qualification-status.json',dict(state='waiting_for_performance_gate',utc=time.time(),results=[]))
  if time.time()>deadline:raise TimeoutError('No bound performance decision; do not run qualification')
  time.sleep(2)
 gate=json.loads((P/'performance-gate.json').read_text());inputs=json.loads((P/'qualification-inputs.json').read_text())
 assert type(gate['run_recognition'])is bool and gate['packets_archive_sha256']==inputs['archive_sha256']
except BaseException:
 save('qualification-status.json',dict(state='stopped',error=traceback.format_exc(),results=[]));raise
if not gate['run_recognition']:
 state.update(state='complete',utc=time.time(),qualification_performed=False,qualified_for_tested_fixtures=False,production_deployment_authorized_by_test=False,comparisons=[],performance_gate=gate,reason='Rejected by timing gate; full recognition evaluation intentionally not performed')
 save('qualification-status.json',state)
 raise SystemExit(0)
try:
 state.update(stage='verifying_frozen_snapshot',utc=time.time());save('qualification-status.json',state)
 snapshot=json.loads((P/'snapshot.json').read_text());base=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214/catalog-frozen.sqlite')
 assert sha(Path(snapshot['ffmpeg']))==snapshot['ffmpeg_sha256']and sha(base)==snapshot['catalog_sha256']
 assert all(sha(R/n)==digest for n,digest in snapshot['source_pins'].items())
 from replay_environment import environment
 flags=environment(snapshot['flags'],snapshot['ffmpeg']);os.environ.update(flags)
 assert os.environ['BLINK_ROUTE_VALIDATION_CACHE_MB']=='128'and os.environ['BLINK_PREPARED_IDENTITY_SCORING']=='1'
 state.update(stage='loading_native_replay_modules',utc=time.time());save('qualification-status.json',state)
 from urllib.request import urlopen
 from pc_helper_wire import decode,encode_rows,canonical
 from pc_helper_route_transfer import replay
 from identity_analysis import prepare_detections,publish_prepared
 import cv2;cv2.setNumThreads(1)
 package=json.loads((P/'qualification-inputs.json').read_text());assert sha(P/'packets.zip')==package['archive_sha256']
 target=P/'packets';target.mkdir(exist_ok=False)
 with zipfile.ZipFile(P/'packets.zip')as archive:
  for name in archive.namelist():
   assert Path(name).name==name and name in package['files']
   (target/name).write_bytes(archive.read(name))
 assert all(sha(target/n)==digest for n,digest in package['files'].items())
 corpus=json.loads((C/'corpus.json').read_text());assert sha(C/'corpus.json')==package['corpus_sha256']
 for name,digest in corpus['files'].items():assert sha(C/name)==digest
 def check():
  marker=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');assert marker.read_text()=='Dell free decoders20261215\n'
  for endpoint in('health','liveview/status','liveview/recording'):
   with urlopen('http://127.0.0.1:8000/api/v1/'+endpoint,timeout=3)as response:value=json.load(response)
   assert not(endpoint=='liveview/status'and value.get('active'))
   assert not(endpoint=='liveview/recording'and value.get('state')not in('idle','saved'))
 def publication(conn,cid):
  dids=[r[0]for r in conn.execute('SELECT detection_id FROM clip_detections WHERE catalog_id=?ORDER BY detection_id',(cid,))];out={}
  for name, in conn.execute("SELECT name FROM sqlite_master WHERE type='table'AND name NOT LIKE'sqlite_%'ORDER BY name"):
   quoted='"'+name.replace('"','""')+'"';columns=[r[1]for r in conn.execute('PRAGMA table_info('+quoted+')')]
   if 'detection_id'not in columns or not dids:continue
   rows=[]
   for row in conn.execute('SELECT *FROM '+quoted+' WHERE detection_id IN('+','.join('?'*len(dids))+')ORDER BY '+','.join('"'+c.replace('"','""')+'"'for c in columns),dids):
    rows.append(safe({k:row[k]for k in columns if k not in('updated_at','created_at')}))
   out[name]=rows
  return out
 state.update(stage='creating_private_working_catalog',utc=time.time());save('qualification-status.json',state)
 working=P/'catalog-working.sqlite';assert not working.exists();shutil.copyfile(base,working);working.chmod(0o600)
 for cid in(44055,44053,44058):
  for mode in('baseline-before','candidate'):
   check();case=P/(str(cid)+'-'+mode);case.mkdir(exist_ok=False);catalog=working;assert catalog.resolve().is_relative_to(P)
   state.update(state='running',stage='replay',catalog_id=cid,mode=mode,utc=time.time());save('qualification-status.json',state)
   os.environ['BLINK_ROUTE_FRAME_SPOOL_DIR']=str(case/'frames')
   packet,observations=decode((target/(str(cid)+'-'+mode+'.json')).read_bytes());manifest=json.loads((C/str(cid)/'manifest.json').read_text())
   assert packet['manifest_sha256']==hashlib.sha256(canonical(manifest)).hexdigest()
   started=time.monotonic();replayed=replay(packet,observations,manifest,C/str(cid)/'video.mp4',C/str(cid)/'references.sqlite',identity_db=catalog)
   from handoff_boundary import capture_capabilities
   capabilities=capture_capabilities(replayed,manifest['video_sha256'])
   save(str(case.relative_to(P))+'/capabilities-audit.json',capabilities)
   save(str(case.relative_to(P))+'/capability-decisions.json',{k:[{field:value for field,value in row.items()if field!='members_sha256'}for row in values]if isinstance(values,list)else values for k,values in capabilities.items()})
   (case/'replayed.json').write_bytes(canonical(encode_rows(replayed,True)));check()
   state.update(stage='scoring_and_private_publication',utc=time.time());save('qualification-status.json',state)
   with closing(sqlite3.connect(catalog,timeout=3))as conn:
    conn.row_factory=sqlite3.Row;conn.execute('PRAGMA foreign_keys=ON');conn.execute('PRAGMA cache_size=-16384')
    from pc_helper_revisions import identity_revision
    revision_before=identity_revision(conn)
    conn.execute('BEGIN')
    def transaction_guard(action,arg1,arg2,database,trigger):
     return sqlite3.SQLITE_DENY if action==sqlite3.SQLITE_TRANSACTION and arg1=='COMMIT'else sqlite3.SQLITE_OK
    conn.set_authorizer(transaction_guard)
    prepared=prepare_detections(conn,cid,replayed,fingerprint=manifest['video_sha256'])
    save(str(case.relative_to(P))+'/prepared.json',safe(prepared))
    publish_prepared(conn,cid,manifest['video_sha256'],replayed,prepared)
    assert conn.in_transaction,'Private publication escaped its rollback transaction'
    published=publication(conn,cid);save(str(case.relative_to(P))+'/published.json',published)
    conn.rollback();assert not conn.in_transaction and identity_revision(conn)==revision_before
   state['results'].append(dict(catalog_id=cid,mode=mode,raw_observations=len(observations),replayed=len(replayed),prepared_count=len(prepared),private_publication_rolled_back_after_capture=True,seconds=time.monotonic()-started));save('qualification-status.json',state)
   del prepared,replayed,published,observations;gc.collect()
 comparisons=[]
 for cid in(44055,44053,44058):
  sides=[P/(str(cid)+'-'+mode)for mode in('baseline-before','candidate')];parts={}
  for name in('replayed.json','prepared.json','published.json','capability-decisions.json'):parts[name]=compare(*[json.loads((side/name).read_text())for side in sides])
  from qualify_coverage import decision_coverage
  coverage=decision_coverage([r for r in state['results']if r['catalog_id']==cid])
  comparisons.append(dict(catalog_id=cid,parts=parts,**coverage,decision_fields_exact=all(part['nonfloating_values_and_order_exact']for part in parts.values())))
 assert sha(Path(snapshot['ffmpeg']))==snapshot['ffmpeg_sha256']and sha(base)==snapshot['catalog_sha256']and all(sha(R/n)==digest for n,digest in snapshot['source_pins'].items())
 state.update(state='complete',utc=time.time(),qualification_performed=True,performance_gate=gate,comparisons=comparisons,qualified_for_tested_fixtures=all(row['decision_fields_exact']and row['decision_coverage_complete']for row in comparisons),production_deployment_authorized_by_test=False,limitations=['Three Cat-camera fixtures only; no general Person/Dog qualification.','Publication timestamps excluded; all other nonfloating fields,rank order and crop bytes must match.','No production data written. Protected-only cases do not qualify scoring; genuine empty-input/empty-output pairs provide negative-scene coverage.'])
except BaseException:state.update(state='stopped',utc=time.time(),error=traceback.format_exc());raise
finally:save('qualification-status.json',state)
