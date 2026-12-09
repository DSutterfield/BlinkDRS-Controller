import importlib.util,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('candidate',Path(__file__).parent/'candidate.py');c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
class Image:
 def __init__(self,n,key):self.nbytes=n;self.key=key
 def tobytes(self):return bytes([self.key])*self.nbytes
class CacheTests(unittest.TestCase):
 def setUp(self):self.scope=dict(frames={},bytes=0);self.stats=dict(evictions=0,stored_frames=0,peak_bytes=0)
 def put(self,index,size=4):c.remember(self.scope,index,Image(size,index),set(range(20)),12,self.stats)
 def test_keeps_highest_indices_with_exact_bytes(self):
  for i in range(8):self.put(i)
  self.assertEqual(set(self.scope['frames']),{5,6,7});self.assertEqual(self.scope['frames'][6],bytes([6])*4);self.assertEqual(self.scope['bytes'],12);self.assertEqual(self.stats['peak_bytes'],12)
 def test_backward_miss_cannot_evict_suffix(self):
  for i in [5,6,7,0,1,2]:self.put(i)
  self.assertEqual(set(self.scope['frames']),{5,6,7})
 def test_oversize_unwanted_and_duplicate(self):
  self.put(1);self.put(1);self.put(3,20);c.remember(self.scope,19,Image(4,19),{1},12,self.stats)
  self.assertEqual(self.stats['stored_frames'],1);self.assertEqual(self.scope['bytes'],4)
 def test_variable_frame_sizes_stay_bounded(self):
  for i,n in [(1,7),(2,5),(3,8),(4,3)]:self.put(i,n)
  self.assertLessEqual(self.scope['bytes'],12);self.assertEqual(self.scope['bytes'],sum(map(len,self.scope['frames'].values())))
class SourceBindingTests(unittest.TestCase):
 def fixture(self,d):
  import types
  import portable_video as v
  root=Path(d);exe=root/'renderer';exe.write_bytes(b'pinned');video=root/'video';video.write_bytes(b'source')
  reader=types.SimpleNamespace(path=str(video),executable=str(exe),health=types.SimpleNamespace(source_sha256='source',source_frames=3,usable_frames=3),width=2,height=1,cv2=types.SimpleNamespace(CAP_PROP_FPS=5),capture=types.SimpleNamespace(get=lambda p:30),_plan=None)
  scope=dict(path=str(video.resolve()),key=None,frames={},bytes=0);return v,reader,scope,exe
 def test_source_renderer_geometry_and_path_mismatches_do_not_hit(self):
  import tempfile,types
  with tempfile.TemporaryDirectory()as d:
   v,r,scope,exe=self.fixture(d);token=v._endpoints.set(scope)
   try:
    self.assertIs(v.endpoint_scope(r),scope);r.health.source_sha256='changed';self.assertIsNone(v.endpoint_scope(r));r.health.source_sha256='source';r.width=3;self.assertIsNone(v.endpoint_scope(r));r.width=2;exe.write_bytes(b'changed-renderer');self.assertIsNone(v.endpoint_scope(r));self.assertIsNone(v.endpoint_scope(types.SimpleNamespace(path=str(Path(d)/'other'))))
   finally:v._endpoints.reset(token)
 def test_cached_bytes_are_immutable_and_native_bounds_still_apply(self):
  import tempfile
  with tempfile.TemporaryDirectory()as d:
   v,r,scope,exe=self.fixture(d);token=v._endpoints.set(scope)
   try:
    v.endpoint_scope(r);scope['frames'][0]=bytes(range(6));scope['bytes']=6;frame=v.Reader._read(r,0);self.assertFalse(frame.flags.writeable);self.assertEqual(frame.tobytes(),bytes(range(6)))
    for index in [-1,3,True,.5]:
     with self.assertRaises(ValueError):v.Reader._read(r,index)
   finally:v._endpoints.reset(token)
if __name__=='__main__':unittest.main()
