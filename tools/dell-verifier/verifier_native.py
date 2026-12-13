"""Protected verifier native replay1.1.0,2026-12-13. Pi retains scoring/commit."""
from pathlib import Path
import os,sys,json,time
ROOT=Path(sys.argv[1]).resolve();J=Path(sys.argv[2]).resolve()
if not J.is_relative_to(ROOT/'data/jobs'):raise SystemExit('Private job root required')
if os.environ.get('BLINK_PRIVATE_JOB_GATE'):
 gate=Path(os.environ['BLINK_PRIVATE_JOB_GATE']);end=time.time()+30
 while not gate.exists():
  if time.time()>end:raise SystemExit('Native containment missing')
  time.sleep(.05)
 admission=json.loads(gate.read_text());assert admission['pid']==os.getpid()and admission['expires']>time.time()and admission['job_assigned']
R=ROOT/'runtime';sys.path[:0]=[str(ROOT/'app'),str(R/'lib'),str(R/'http'),str(R/'source')]
from verifier_wire import valid_job,decode,canonical,sha,atomic,bound_result
from verifier_client import file_sha
job=valid_job(decode((J/'job.json').read_bytes()),time.time())
paths={k:ROOT/'data/blobs'/v['sha256']for k,v in job['files'].items()}
assert all(p.stat().st_size==job['files'][k]['bytes']and file_sha(p)==job['files'][k]['sha256']for k,p in paths.items())
runtime=json.loads((ROOT/'app/runtime-pins.json').read_text());assert runtime==job['binding']['runtime']
flags=json.loads((ROOT/'app/route-flags.json').read_text());flags.update(BLINK_SOURCE_FFMPEG=str(R/'ffmpeg/ffmpeg.exe'),BLINK_ROUTE_FRAME_SPOOL_DIR=str(J/'frames'),BLINK_ROUTE_VALIDATION_CACHE_AUDIT_DIR='',BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1');os.environ.update(flags)
import cv2
cv2.setNumThreads(1)
from pc_helper_wire import decode as evidence_decode,encode_rows,canonical as evidence_canonical
from pc_helper_route_transfer import replay
from handoff_boundary import capture_capabilities
packet,observations=evidence_decode(paths['packet'].read_bytes());m=decode(paths['manifest'].read_bytes())
assert packet['manifest_sha256']==sha(canonical(m))and packet['video_sha256']==job['files']['video']['sha256']==m['video_sha256']
# Old retrospective fixtures have reconstructed physical Type exports. This
# explicit qualification-only binding can NEVER authorize a live packet.
if job['kind']=='qualification':
 assert job['binding']['retrospective_reference_rebind'] is True
 private=dict(m,references_sha256=job['files']['references']['sha256'])
else:
 assert job['kind']=='live-pilot'and job['binding']['retrospective_reference_rebind']is False
 assert m['references_sha256']==job['files']['references']['sha256']
 assert sha(paths['manifest'].read_bytes())==job['binding']['manifest_sha256']
 assert sha(paths['packet'].read_bytes())==job['binding']['packet_sha256']
 assert packet['token']==m['token']and packet['contract']==m['contract']and m['catalog_id']==job['binding']['catalog_id']
 private=m
out=replay(packet,observations,private,paths['video'],paths['references'],identity_db=paths['gallery'])
caps=capture_capabilities(out,m['video_sha256'])
result=dict(schema=1,job_id=job['job_id'],nonce=job['nonce'],binding=job['binding'],rows=encode_rows(out,True),capabilities=caps,runtime=runtime)
bound_result(result,job);atomic(J/'result.json',result)
