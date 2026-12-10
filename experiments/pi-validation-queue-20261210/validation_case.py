from pathlib import Path
import os,sys,json,time,sqlite3,hashlib,cProfile,pstats,traceback
if sys.argv[1:] == ['--selftest']:
 print('Native cProfile import passed',flush=True);sys.exit(0)
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-validation-queue-20261210');cid=int(sys.argv[1]);F=P/str(cid)
sys.path.insert(0,'/home/dan/BlinkDRS-Controller');os.environ.update(json.loads((P/'route-flags.json').read_text()))
from pc_helper_wire import decode,canonical,sha,encode_rows
from pc_helper_inputs import publication_context,clip_context,reference_context,validate_reference_guard
from pc_helper_route_transfer import replay
from identity_analysis import prepare_detections
import cv2
cv2.setNumThreads(1)
m=json.loads((F/'manifest.json').read_text());raw=(F/'pending-result.json').read_bytes();packet,observations=decode(raw)
assert packet['manifest_sha256']==sha(canonical(m))
assert sha((F/'video.mp4').read_bytes())==m['video_sha256']
private=dict(m,references_sha256=sha((F/'references.sqlite').read_bytes()))
db=P/'scoring.sqlite';out={'catalog_id':cid,'passed':False,'packet_sha256':sha(raw),'opencv_threads':cv2.getNumThreads()};start=time.monotonic();pr=cProfile.Profile()
try:
 with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)as c:
  c.row_factory=sqlite3.Row;before=publication_context(c)
  assert clip_context(c,cid)==m['clip_context_sha256']and reference_context(c,cid)==m['reference_context_sha256']and validate_reference_guard(c,cid,m['reference_guard'])
 out['fixture_verification_seconds']=time.monotonic()-start
 from pc_helper_queue import Coordinator
 guard=object.__new__(Coordinator);guard.archive=Path('/home/dan/BlinkDVR');guard.zones=lambda _:m['zones']
 pr.enable()
 with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)as c:
  c.row_factory=sqlite3.Row;t=time.monotonic();guard._verify_inputs(c,cid,m);out['initial_input_fence_seconds']=time.monotonic()-t
 t=time.monotonic();recovered=replay(packet,observations,private,F/'video.mp4',F/'references.sqlite',identity_db=db);out['replay_seconds']=time.monotonic()-t
 with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)as c:
  c.row_factory=sqlite3.Row;t=time.monotonic();scoring_before=publication_context(c);out['scoring_context_seconds']=time.monotonic()-t;t=time.monotonic();prepared=prepare_detections(c,cid,recovered,fingerprint=m['video_sha256']);out['prepare_seconds']=time.monotonic()-t;assert publication_context(c)==before
 with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)as c:
  c.row_factory=sqlite3.Row;t=time.monotonic();guard._verify_inputs(c,cid,m);out['final_input_fence_seconds']=time.monotonic()-t
 pr.disable();out.update(passed=True,recovered_sha256=sha(canonical(encode_rows(recovered,True))),recovered_count=len(recovered),prepared_count=len(prepared),live_catalog_not_opened=True)
except BaseException as e:
 pr.disable();out.update(error=repr(e),traceback=traceback.format_exc())
finally:
 import resource
 out['peak_process_rss_mib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
 out['total_seconds']=time.monotonic()-start;pr.dump_stats(str(F/'profile.pstats'));stats=pstats.Stats(pr)
 out['functions']=sorted([dict(file=Path(k[0]).name,line=k[1],function=k[2],calls=v[1],self_seconds=v[2],cumulative_seconds=v[3])for k,v in stats.stats.items()],key=lambda x:-x['cumulative_seconds'])[:100]
 (F/'profile-result.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items()if k not in('functions','traceback')}),flush=True)
sys.exit(0 if out['passed']else 2)
