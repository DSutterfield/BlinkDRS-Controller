"""Full private publication test for live audit instrumentation1.1.0."""
from pathlib import Path
import json,os,sys,shutil,sqlite3,time,traceback,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-live-opt-20261206');F=P/'capture-full-fixture';F.mkdir(exist_ok=False);out=dict(passed=False);start=time.time()
try:
 source=next(f.parent for f in(P/'samples').glob('*/sample.json')if json.loads(f.read_text())['catalog_id']==41799 and(f.parent/'capture-timing.json').exists());meta=json.loads((source/'sample.json').read_text());manifest=json.loads((source/'manifest.json').read_text());token=meta['token'];os.environ.update(meta['environment']);(F/'frames').mkdir();os.environ['BLINK_ROUTE_FRAME_SPOOL_DIR']=str(F/'frames')
 sys.path[:0]=[str(P/'baseline'),str(P/'launcher')];db=F/'catalog.sqlite';shutil.copyfile(source/'catalog.sqlite',db);assert db.resolve().is_relative_to(F.resolve())
 transfer=F/'queue';folder=transfer/'outgoing'/token;folder.mkdir(parents=True)
 for n in('references.sqlite','video.mp4','manifest.json'):os.link(source/n,folder/n)
 from pc_helper_queue import Coordinator
 import pilot_capture as capture;capture.P=F;capture.install(dict(phase='full-pipeline-fixture',arm='baseline'))
 with sqlite3.connect(db)as c:
  status,expires=c.execute('SELECT status,expires FROM pc_helper_leases WHERE token=?',(token,)).fetchone();assert status=='leased';assert c.execute('SELECT state FROM identity_analysis_jobs WHERE catalog_id=?',(meta['catalog_id'],)).fetchone()[0]=='running'
 queue=Coordinator(db,'/home/dan/BlinkDVR',manifest['contract'],lambda cid:manifest['zones'],ready=lambda:True,clock=lambda:min(meta['captured_utc'],expires-1),transfer_root=transfer,max_slots=3)
 result=queue.commit((source/'packet.json').read_bytes());assert result['status']=='accepted'
 sample=F/'samples'/token
 for name in('live-replayed.json','live-published.json','live-review-state.json','capture-timing.json','receipt.json'):assert(sample/name).exists(),name
 assert not(sample/'capture-failure.json').exists()
 with sqlite3.connect(db)as c:assert c.execute('SELECT status FROM pc_helper_leases WHERE token=?',(token,)).fetchone()[0]=='accepted'
 assert json.loads((sample/'live-replayed.json').read_text()),'Fixture must exercise real animal/route output'
 for arm in('baseline','candidate'):(F/arm).symlink_to(P/arm,target_is_directory=True)
 with(F/'candidate-comparison.log').open('w')as log:
  result2=subprocess.run(['/home/dan/BlinkDRS-Controller/.venv-ai/bin/python','-B',str(P/'test_capture_compare.py'),token,'candidate'],stdout=log,stderr=subprocess.STDOUT,timeout=600)
 comparison=json.loads((sample/'audit-candidate/result.json').read_text());assert result2.returncode==0 and comparison['passed'],comparison
 out.update(candidate_replay_publication_review_exact=True)
 out.update(passed=True,catalog_id=meta['catalog_id'],receipt=result,full_capture=True,private_database_only=True,internal_certificates_not_serialized=True,capture_seconds=json.loads((sample/'capture-timing.json').read_text())['seconds'])
except BaseException:out['error']=traceback.format_exc()
out['seconds']=time.time()-start;(P/'capture-full-fixture-result.json').write_text(json.dumps(out,indent=2));print(json.dumps(out),flush=True)
if not out['passed']:raise SystemExit(1)
