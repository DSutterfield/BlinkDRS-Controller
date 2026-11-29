import unittest
import torch
from torchvision.models.detection import ssdlite320_mobilenet_v3_large
from ssd_preprocess import install,owned_inputs
class ScalarPreprocess(unittest.TestCase):
 def make(self):
  m=ssdlite320_mobilenet_v3_large(weights=None,weights_backbone=None).eval()
  self.assertTrue(install(m,torch,{'BLINK_SSD_OWNED_PREPROCESS':'1'}));return m
 def test_all_pixel_values_and_strides_remain_bit_exact(self):
  m=self.make()
  with torch.inference_mode():
   raw=(torch.arange(256*3,dtype=torch.int64)%256).to(torch.uint8).reshape(16,16,3).permute(2,0,1).float()/255
   for source in (raw,raw.contiguous(),raw[:,:,::2]):
    expected=m.transform.normalize(source);actual=source.clone()
    with owned_inputs(m,[actual]):out=m.transform.normalize(actual)
    self.assertIs(out,actual);self.assertTrue(torch.equal(out,expected))
 def test_nondefault_and_mutated_channel_parameters_keep_generic_formula(self):
  m=self.make()
  with torch.inference_mode():
   source=torch.rand(3,17,23)
   for mean,std in (([.5,.4,.5],[.5,.5,.5]),([.5]*3,[.5,.25,.5]),([.5]*3,[.5]*3)):
    m.transform.image_mean=mean;m.transform.image_std=std
    expected=m.transform.normalize(source);actual=source.clone()
    with owned_inputs(m,[actual]):out=m.transform.normalize(actual)
    self.assertTrue(torch.equal(out,expected))
 def test_arbitrary_finite_float32_inputs_match_original_operations(self):
  m=self.make()
  with torch.inference_mode():
   bits=torch.randint(-(2**31),2**31-1,(3,32,32),dtype=torch.int32)
   source=bits.view(torch.float32);source[~torch.isfinite(source)]=0
   expected=m.transform.normalize(source);actual=source.clone()
   with owned_inputs(m,[actual]):out=m.transform.normalize(actual)
   self.assertTrue(torch.equal(out,expected))
if __name__=='__main__':unittest.main(verbosity=2)
