import os,tempfile,unittest,sys
from pathlib import Path
from unittest.mock import patch
import numpy as np
class ExactMotionStoreTests(unittest.TestCase):
 def test_lazy_gray_spill_keeps_exact_pixels_and_writes_only_evictions(self):
  from route_frame_store import ExactFrameMap
  with tempfile.TemporaryDirectory()as directory:
   m=ExactFrameMap(200,directory,lazy=True);a=np.arange(100,dtype=np.uint8).reshape(10,10)
   m[0]=a;m[1]=a+1;self.assertEqual(m.writes,0);self.assertEqual(list(m.root.glob('*.gray')),[])
   a[:]=0;self.assertEqual(int(m[0][0,1]),1);self.assertFalse(m[0].flags.writeable)
   m[2]=np.full((10,10),2,dtype=np.uint8);self.assertEqual(m.writes,1);self.assertTrue((m.root/'1.gray').exists())
   np.testing.assert_array_equal(m[1],np.arange(100,dtype=np.uint8).reshape(10,10)+1);self.assertLessEqual(m.cache_bytes,200)
   m[1]=np.full((10,10),7,dtype=np.uint8);m[3]=np.full((10,10),3,dtype=np.uint8);m[4]=np.full((10,10),4,dtype=np.uint8)
   np.testing.assert_array_equal(m[1],np.full((10,10),7,dtype=np.uint8))
   del m[1];self.assertNotIn(1,m);root=m.root;m.close();self.assertFalse(root.exists())
 def test_lazy_gray_corrupt_spill_is_rejected(self):
  from route_frame_store import ExactFrameMap
  m=ExactFrameMap(100,lazy=True);m[0]=np.zeros((10,10),dtype=np.uint8);m[1]=np.ones((10,10),dtype=np.uint8)
  (m.root/'0.gray').write_bytes(bytes([8])*100)
  with self.assertRaisesRegex(ValueError,'bytes changed'):m[0]
  m.close()
 def test_default_gray_storage_remains_eager(self):
  from route_frame_store import ExactFrameMap,FrameStores
  m=ExactFrameMap(200);m[0]=np.zeros((10,10),dtype=np.uint8);self.assertTrue((m.root/'0.gray').exists());m.close()
  with patch.dict(os.environ,BLINK_ROUTE_FRAME_CACHE_MB='64',BLINK_ROUTE_MOTION_CACHE_MB='512',BLINK_ROUTE_LAZY_MOTION_SPILL='1'):
   with FrameStores()as stores:self.assertFalse(stores.bank().lazy);self.assertTrue(stores.bank('motion').lazy)
 def test_motion_budget_is_distinct_and_original_default_is_retained(self):
  from route_frame_store import FrameStores
  with patch.dict(os.environ,BLINK_ROUTE_FRAME_CACHE_MB='64',BLINK_ROUTE_MOTION_CACHE_MB='512'):
   with FrameStores()as stores:
    self.assertEqual(stores.bank().limit_bytes,64*1024**2);self.assertEqual(stores.bank('motion').limit_bytes,512*1024**2)
  with patch.dict(os.environ,BLINK_ROUTE_FRAME_CACHE_MB='64'):
   os.environ.pop('BLINK_ROUTE_MOTION_CACHE_MB',None)
   with FrameStores()as stores:self.assertEqual(stores.bank('motion').limit_bytes,64*1024**2)
if __name__=='__main__':unittest.main()
