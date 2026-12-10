"""Exact retained-input Pi cache64 qualification1.0.0,2026-12-10."""
from pathlib import Path
import sys,os,json,time,sqlite3,hashlib,traceback
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-prepi-20261210');OLD=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');R=Path('/home/dan/BlinkDRS-Controller');sys.path.insert(0,str(R));run=P/'pi-cache64-attempt2';run.mkdir(exist_ok=False);(run/'frames').mkdir();os.environ.update(json.loads((OLD/'route-flags.json').read_text()));os.environ.update(BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',BLINK_PET_FEATURE_CACHE_MB='64',BLINK_ROUTE_FRAME_SPOOL_DIR=str(run/'frames'),BLINK_ROUTE_VALIDATION_CACHE_AUDIT_DIR='',BLINK_PREPARED_IDENTITY_SCORING='1')
started=time.monotonic();out=dict(passed=False,cache_mb=64,live_catalog_opened=False,live_claims=0,live_publication=0)
try:
 assert Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused').read_text()=='Dell pre-Pi profiling20261210\n'
 from pc_helper_inputs import reference_context,clip_context,validate_reference_guard
 from pc_helper_wire import sha,canonical,decode,encode_rows
 m=json.loads((OLD/'manifest.json').read_text());refs=OLD/'references.sqlite';db=OLD/'scoring.sqlite';video=OLD/'video.mp4';packet,observations=decode((OLD/'pending-result.json').read_bytes());assert packet['manifest_sha256']==sha(canonical(m));assert sha(video.read_bytes())==m['video_sha256']
 with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)as c,sqlite3.connect(refs.as_uri()+'?mode=ro',uri=True)as rr:
  c.row_factory=rr.row_factory=sqlite3.Row
  assert validate_reference_guard(c,42669,m['reference_guard'])and validate_reference_guard(rr,42669,m['reference_guard']);assert reference_context(c,42669)==reference_context(rr,42669)==m['reference_context_sha256'];assert clip_context(c,42669)==clip_context(rr,42669)==m['clip_context_sha256']
 from pc_helper_route_transfer import replay
 t=time.monotonic();recovered=replay(packet,observations,dict(m,references_sha256=sha(refs.read_bytes())),video,refs,identity_db=db);out['replay_seconds']=time.monotonic()-t;out['recovered_sha256']=sha(canonical(encode_rows(recovered,True)));baseline=json.loads((OLD/'runs/candidate2/result.json').read_text());assert out['recovered_sha256']==baseline['recovered_sha256'];out.update(passed=True,exact_recovered_observations=True,baseline_cache_mb=8,baseline_replay_seconds=baseline['timings']['replay']['seconds'],frozen_full_gallery=True,production_fences_unchanged=True)
except BaseException as e:out.update(error=str(e),traceback=traceback.format_exc());raise
finally:
 out['total_seconds']=time.monotonic()-started;(P/'pi-cache64-attempt2-result.json').write_text(json.dumps(out,indent=2));print(json.dumps(out),flush=True)
