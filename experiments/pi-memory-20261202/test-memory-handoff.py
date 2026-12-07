"""Exact saved-packet/retry lifecycle check for Pi-only model handoff."""
import sys,importlib.util,tempfile,json,hashlib,weakref
from pathlib import Path
p=Path(__file__).resolve().parent;sys.path.insert(0,str(p/'source'))
s=importlib.util.spec_from_file_location('candidate',p/'pi_memory_worker_candidate.py');worker=importlib.util.module_from_spec(s);s.loader.exec_module(worker)
import pc_helper_client as client,pc_helper_bridge as bridge
from pc_helper_wire import encode
events=[];committed=[]
class Buffer:pass
class Models:pass
models=Models();models.buffer=Buffer();models.buffer.cycle=models.buffer;buffer=weakref.ref(models.buffer)
worker.eligible=lambda *a:True;worker.return_to_pc=lambda *a:False
with tempfile.TemporaryDirectory()as folder:
 root=Path(folder);work=root/'workspace';work.mkdir()
 video=b'private video';refs=b'private reference';token='c'*32
 manifest=dict(schema=1,token=token,catalog_id=1,contract='fixture',video_sha256=hashlib.sha256(video).hexdigest(),references_sha256=hashlib.sha256(refs).hexdigest())
 packet=encode(manifest,[])
 def analyze(*args):
  assert models.buffer is not None;events.append('analyzed_with_models');return packet
 client.analyze=analyze
 def dispatch(root,request):
  if request['action']=='claim':return manifest
  if request['action']=='commit':
   assert models.__dict__=={}and buffer()is None
   data=(root/'incoming'/(token+'.partial')).read_bytes();assert data==packet
   committed.append(hashlib.sha256(data).hexdigest());events.append('validated_exact_saved_packet')
   return dict(status='retry_scoring'if len(committed)==1 else'accepted')
  if request['action']=='heartbeat':events.append('heartbeat');return dict(status='leased')
  raise AssertionError(request)
 bridge.dispatch=dispatch
 count=[]
 def release():
  assert(work/token/'pending-result.json').read_bytes()==packet
  worker.release_inference_state(models);count.append(True);events.append('released_after_packet_saved')
 transport=worker.LocalTransport(root,dict(db='unused'),before_commit=release)
 def download(relative,target):target.write_bytes(video if relative.endswith('video.mp4')else refs)
 transport.download=download
 result=client.run_one(transport,models,work,'fixture',worker.OWNER,heartbeat_interval=100)
 assert result['receipt']['status']=='accepted'and len(count)==1
 assert len(committed)==2 and committed[0]==committed[1]
 assert events==['analyzed_with_models','released_after_packet_saved','validated_exact_saved_packet','validated_exact_saved_packet']
out=dict(passed=True,inference_state_retained_until_packet_saved=True,cyclic_model_state_freed=True,commit_retry_preserves_identical_packet=True,released_once=True,version=worker.VERSION)
(p/'handoff-regression.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
