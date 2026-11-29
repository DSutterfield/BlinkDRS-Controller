import os,tempfile,types,unittest
from pathlib import Path
from unittest.mock import patch
from portable_video import endpoint_frames,endpoint_scope,_endpoints,Reader
class EndpointCache(unittest.TestCase):
 def test_cache_is_clip_scoped_source_bound_and_immutable(self):
  with tempfile.TemporaryDirectory()as d:
   renderer=Path(d)/'renderer';renderer.write_bytes(b'pinned-decoder');v=Path(d)/'video';v.write_bytes(b'video')
   reader=types.SimpleNamespace(_plan=None,path=str(v),executable=str(renderer),health=types.SimpleNamespace(source_sha256='a',source_frames=241,usable_frames=241),width=2,height=1,cv2=types.SimpleNamespace(CAP_PROP_FPS=5),capture=types.SimpleNamespace(get=lambda p:30))
   @endpoint_frames
   def run(manifest,video):
    s=endpoint_scope(reader);s['frames'][0]=bytes(range(6));frame=Reader._read(reader,0);self.assertFalse(frame.flags.writeable);self.assertEqual(frame.tolist(),[[[0,1,2],[3,4,5]]])
    reader.health.source_sha256='changed';self.assertIsNone(endpoint_scope(reader));reader.health.source_sha256='a';renderer.write_bytes(b'changed-decoder');self.assertIsNone(endpoint_scope(reader));self.assertIsNone(endpoint_scope(types.SimpleNamespace(path=str(Path(d)/'other'))));return s
   with patch.dict(os.environ,BLINK_CAT_PRESENCE_PATHS='1'):
    scope=run({},v);self.assertEqual(scope['frames'],{});self.assertIsNone(_endpoints.get())
 def test_exceptions_also_discard_cache(self):
  @endpoint_frames
  def fail(m,v):raise RuntimeError('test')
  with patch.dict(os.environ,BLINK_CAT_PRESENCE_PATHS='1'):
   with self.assertRaises(RuntimeError):fail({},'test')
   self.assertIsNone(_endpoints.get())
