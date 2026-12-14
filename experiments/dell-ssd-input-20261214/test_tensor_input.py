from pathlib import Path
import sys,unittest,types,time,json,os
if __name__=='__main__':
 base=Path(os.environ['LOCALAPPDATA'])/'BlinkDRS'
 runtime=base/'DellBenchmark/runtime'if os.environ.get('COMPUTERNAME','').upper()=='DRS01_SVR'else base/'PCHelper/versions/1.0.0'
 runtime=Path(os.environ.get('BLINK_TEST_RUNTIME',str(runtime)))
 sys.path[:0]=[str(runtime/'lib')]
import numpy as np,torch,cv2
from PIL import Image
from torchvision.transforms._presets import ObjectDetection
from ssd_tensor_input import prepare
torch.set_num_threads(1);torch.set_num_interop_threads(1);cv2.setNumThreads(1)
class InputTests(unittest.TestCase):
 def setUp(self):self.m=types.SimpleNamespace(torch=torch,cv2=cv2,detector_transform=ObjectDetection());self.rng=np.random.default_rng(43)
 def compare(self,view):
  before=view.copy();expected=self.m.detector_transform(Image.fromarray(cv2.cvtColor(view,cv2.COLOR_BGR2RGB)));actual=prepare(self.m,view)
  self.assertTrue(torch.equal(expected,actual));self.assertEqual(expected.stride(),actual.stride());self.assertEqual(expected.dtype,actual.dtype);self.assertTrue(np.array_equal(before,view));actual.sub_(.5).div_(.5);self.assertTrue(np.array_equal(before,view));return expected
 def test_exact_common_views_and_owned_storage(self):
  for h,w in((16,17),(128,384),(384,384),(640,640),(1080,1920)):
   with self.subTest(size=(h,w)):self.compare(self.rng.integers(0,256,(h,w,3),dtype=np.uint8))
 def test_strided_roi(self):self.compare(self.rng.integers(0,256,(800,1000,3),dtype=np.uint8)[17:787:2,33:933:3])
 def test_extreme_values(self):
  self.compare(np.zeros((384,384,3),np.uint8));self.compare(np.full((384,384,3),255,np.uint8))
 def test_custom_transform_retains_pil_contract(self):
  def custom(x):self.assertIsInstance(x,Image.Image);return x.size
  self.m.detector_transform=custom;self.assertEqual(prepare(self.m,np.zeros((31,37,3),np.uint8)),(37,31));self.assertEqual(self.m._ssd_tensor_input_stats['fallback'],1)
 def test_direct_path_was_used(self):self.compare(np.zeros((32,32,3),np.uint8));self.assertEqual(self.m._ssd_tensor_input_stats,dict(direct=1,fallback=0))
if __name__=='__main__':unittest.main()
