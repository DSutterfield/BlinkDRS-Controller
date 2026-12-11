"""Private Windows scoring reproduction, not a new pixel verifier or timing trial.

Rehydrates ONLY a group whose wire bytes match the recorded full native replay,
then repeats native detail checks/scoring and requires the recorded Dell hash.
Never publishes, opens live DB, or establishes a production attestation.
"""
from pathlib import Path
import os,sys,json,time,sqlite3,contextlib
P=Path(__file__).resolve().parent;Q=P.parent/'pi-exact-preparation-20261210';F=Q/'fixture';C=F/'43027';R=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\runtime')
if os.environ.get('BLINK_PRIVATE_JOB_GATE'):
 gate=Path(os.environ['BLINK_PRIVATE_JOB_GATE']);until=time.time()+30
 while not gate.exists():
  if time.time()>until:raise TimeoutError('No owned job admission')
  time.sleep(.05)
 admit=json.loads(gate.read_text());assert admit['pid']==os.getpid()and admit['expires']>time.time()
sys.path[:0]=[str(R/'lib'),str(R/'http'),str(R/'source')]
flags=json.loads((Q/'route-flags.json').read_text());flags.update(BLINK_SOURCE_FFMPEG=str(R/'ffmpeg/ffmpeg.exe'),BLINK_ROUTE_FRAME_SPOOL_DIR=str(P/'score-frame-spool'),BLINK_ROUTE_VALIDATION_CACHE_AUDIT_DIR='',OPENBLAS_CORETYPE='HASWELL');os.environ.update(flags)
import cv2
cv2.setNumThreads(1)
from pc_helper_wire import decode,canonical,encode_rows,sha
from pc_helper_inputs import publication_context,clip_context,reference_context,validate_reference_guard
from cat_presence_policy import certify
from cat_path_runtime import replay
from identity_analysis import prepare_detections
from pc_helper_route_transfer import geometry
expected=json.loads((P/'collected/dell-idle-baseline-43027/result.json').read_text());pi=json.loads((Q/'collected/runs/pi-baseline-43027/result.json').read_text());m=json.loads((C/'manifest.json').read_text());packet,tracks=decode((C/'pending-result.json').read_bytes());assert sha(canonical(m))==packet['manifest_sha256'];assert sha((C/'video.mp4').read_bytes())==m['video_sha256'];wire=sha(canonical(encode_rows(tracks,True)));assert wire==expected['recovered_sha256']==pi['recovered_sha256']
by={t['key']:t for t in tracks};groups={tuple(t.get('_review_link_keys')or[t['key']])for t in tracks}
for keys in groups:
 if len(keys)>1:certify([by[k]for k in keys],m['video_sha256'])
proof=packet['route_evidence'];_,details=decode(canonical(dict(schema=1,token='detail',manifest_sha256='detail',video_sha256='detail',contract='detail',observations=proof['details'])))
for source,target in zip(proof['details'],details):geometry(source,target,target['first_seen_seconds'],target['last_seen_seconds'])
db=F/'scoring.sqlite'
with contextlib.closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True))as c:
 c.row_factory=sqlite3.Row;before=publication_context(c);assert before==expected['publication_context_sha256'];assert clip_context(c,43027)==m['clip_context_sha256']and validate_reference_guard(c,43027,m['reference_guard'])
recovered=replay(C/'video.mp4',tracks,proof['data'],details,db,43027,m['video_sha256']);assert sha(canonical(encode_rows(recovered,True)))==expected['recovered_sha256']
with contextlib.closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True))as c:
 c.row_factory=sqlite3.Row;prepared=prepare_detections(c,43027,recovered,fingerprint=m['video_sha256']);assert publication_context(c)==before
digest=sha(canonical([dict(item=encode_rows([item],True)[0],identity_id=iid,similarity=similarity,ranks=ranks,cat_review=item.get('_cat_review'),dog_review=item.get('_dog_review'))for item,iid,similarity,ranks in prepared]));matched=digest==expected['prepared_sha256']
values=[dict(key=item['key'],subject_type=item['subject_type'],identity_id=iid,similarity=similarity,ranks=ranks,cat_review=item.get('_cat_review'),dog_review=item.get('_dog_review'))for item,iid,similarity,ranks in prepared]
(P/'windows-score-values.json').write_text(json.dumps(values,indent=2));(P/'windows-score-reproduction.json').write_text(json.dumps({'passed':matched,'actual_dell_preparation_hash_matched':matched,'prepared_sha256':digest,'source_group_hash_matched':True,'publication_context_sha256':before,'live_database_not_opened':True,'timings_not_used':True},indent=2));print(json.dumps({'actual_dell_preparation_hash_matched':matched,'prepared_sha256':digest}),flush=True)
sys.exit(0 if matched else 2)
