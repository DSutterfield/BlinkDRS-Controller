from pathlib import Path
import os,sys,unittest,importlib.util
P=Path(__file__).resolve().parent
if __name__=='__main__':
 runtime=Path(os.environ['BLINK_TEST_RUNTIME']);sys.path.insert(0,str(runtime/'lib'))
import torch
from torchvision.models.detection import ssdlite320_mobilenet_v3_large
from torchvision.models.detection.image_list import ImageList
spec=importlib.util.spec_from_file_location('private_compiled_candidate',P/'overlay/ssd_compiled.py');candidate=importlib.util.module_from_spec(spec);spec.loader.exec_module(candidate)
class CompactTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  torch.manual_seed(51);cls.base=ssdlite320_mobilenet_v3_large(weights=None,weights_backbone=None).eval();cls.new=ssdlite320_mobilenet_v3_large(weights=None,weights_backbone=None).eval();cls.new.load_state_dict(cls.base.state_dict());candidate.optimize(cls.base,torch,dict(BLINK_SSD_COMPILED='1',BLINK_SSD_COMPACT_FEATURES='0'));candidate.optimize(cls.new,torch,dict(BLINK_SSD_COMPILED='1',BLINK_SSD_COMPACT_FEATURES='1'))
  def compiled(model):return dict(zip(model.forward.__code__.co_freevars,[c.cell_contents for c in model.forward.__closure__]))['compiled']
  cls.a=compiled(cls.base);cls.b=compiled(cls.new)
 def test_raw_neural_heads_exact_and_anchor_geometry_exact(self):
  with torch.inference_mode():
   for size in(1,2):
    for seed in range(3):
     torch.manual_seed(seed);x=torch.rand(size,3,320,320)*2-1;a=self.a(x);b=self.b(x)
     for i in(0,1):self.assertTrue(torch.equal(a[i].to_dense()if a[i].is_mkldnn else a[i],b[i].to_dense()if b[i].is_mkldnn else b[i]))
     self.assertTrue(all(z.numel()==0 for z in b[2:]));images=ImageList(x,[(320,320)]*size);old=self.base.anchor_generator(images,list(a[2:]));new=self.new.anchor_generator(images,list(b[2:]));self.assertTrue(all(torch.equal(u,v)for u,v in zip(old,new)))
 def test_training_and_model_mutation_fences_still_apply(self):
  fence=candidate.ModelFence(self.new);self.assertTrue(fence.valid());self.new.backbone.train();self.assertFalse(fence.valid());self.new.backbone.eval();self.assertTrue(fence.valid())
if __name__=='__main__':
 torch.set_num_threads(1);torch.set_num_interop_threads(1);unittest.main()
