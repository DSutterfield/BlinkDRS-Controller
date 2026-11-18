import unittest,types
from unittest.mock import Mock
import torch,numpy as np,cv2
from PIL import Image
from ssd_views import contiguous_inputs,iter_ssd_views
from identity_models import ssd_contiguous_configuration
from ssd_preprocess import install,owned_inputs

class ContiguousInputsTests(unittest.TestCase):
    def model(self,flag=True):return types.SimpleNamespace(torch=torch,ssd_contiguous_inputs=flag)
    def pixels(self):return torch.arange(7*11*3,dtype=torch.float32).reshape(7,11,3).permute(2,0,1)/255
    def test_default_and_mock_flags_leave_inputs_untouched(self):
        x=self.pixels();images=[x]
        for flag in(False,Mock()):
            self.assertIs(contiguous_inputs(self.model(flag),images),images)
        self.assertIs(contiguous_inputs(types.SimpleNamespace(),images),images)
    def test_copy_preserves_pixels_and_original_storage(self):
        x=self.pixels();before=x.clone();m=self.model();out=contiguous_inputs(m,[x])[0]
        self.assertFalse(x.is_contiguous());self.assertTrue(out.is_contiguous())
        self.assertTrue(torch.equal(out,before));self.assertNotEqual(out.data_ptr(),x.data_ptr())
        out.add_(1);self.assertTrue(torch.equal(x,before));self.assertEqual(m.ssd_input_stats['copied'],1)
    def test_already_contiguous_is_not_copied(self):
        x=self.pixels().contiguous();m=self.model();self.assertIs(contiguous_inputs(m,[x])[0],x)
        self.assertEqual(m.ssd_input_stats['already_contiguous'],1)
    def test_aliased_inputs_get_independent_owned_copies(self):
        x=self.pixels();before=x.clone();out=contiguous_inputs(self.model(),[x,x])
        self.assertNotEqual(out[0].data_ptr(),out[1].data_ptr());out[0].add_(1)
        self.assertTrue(torch.equal(out[1],before));self.assertTrue(torch.equal(x,before))
    def test_non_cpu_float_and_gradient_inputs_use_original(self):
        values=[self.pixels().double(),self.pixels().requires_grad_(),torch.empty(3,7,11,device='meta')]
        m=self.model();out=contiguous_inputs(m,values)
        self.assertTrue(all(a is b for a,b in zip(values,out)));self.assertEqual(m.ssd_input_stats['unsupported'],3)
    def test_configuration_defaults_and_validation(self):
        self.assertFalse(ssd_contiguous_configuration({}));self.assertTrue(ssd_contiguous_configuration({'BLINK_SSD_CONTIGUOUS_INPUTS':'1'}))
        for value in('yes','2',True,1):
            with self.assertRaises(ValueError):ssd_contiguous_configuration({'BLINK_SSD_CONTIGUOUS_INPUTS':value})
        from pc_helper_background import route_environment
        from pc_helper_route_transfer import CONTRACT
        cfg=dict(route_review_pilot=True,contract=CONTRACT)
        self.assertEqual(route_environment(cfg)['BLINK_SSD_CONTIGUOUS_INPUTS'],'0')
        self.assertEqual(route_environment(dict(cfg,ssd_contiguous_inputs=True))['BLINK_SSD_CONTIGUOUS_INPUTS'],'1')
        with self.assertRaises(ValueError):route_environment(dict(cfg,ssd_contiguous_inputs=1))
    def test_actual_normalization_and_resize_match(self):
        from torchvision.models.detection import ssdlite320_mobilenet_v3_large,SSDLite320_MobileNet_V3_Large_Weights
        detector=ssdlite320_mobilenet_v3_large(weights=None,weights_backbone=None).eval();self.assertTrue(install(detector,torch,{'BLINK_SSD_OWNED_PREPROCESS':'1'}))
        transform=SSDLite320_MobileNet_V3_Large_Weights.COCO_V1.transforms();rng=np.random.default_rng(17)
        for h,w in((65,97),(384,384),(1080,1920)):
            rgb=rng.integers(0,256,(h,w,3),dtype=np.uint8);legacy=transform(Image.fromarray(rgb));fast=contiguous_inputs(self.model(),[legacy])[0]
            self.assertTrue(torch.equal(legacy,fast));self.assertTrue(np.array_equal(rgb,np.asarray(Image.fromarray(rgb))))
            with torch.inference_mode():
                with owned_inputs(detector,[legacy]):a,_=detector.transform([legacy],None)
                with owned_inputs(detector,[fast]):b,_=detector.transform([fast],None)
            self.assertTrue(torch.allclose(a.tensors,b.tensors,atol=1e-6,rtol=0));self.assertEqual(a.image_sizes,b.image_sizes)
    def test_all_views_order_and_checkpoints_are_preserved(self):
        from torchvision.models.detection import SSDLite320_MobileNet_V3_Large_Weights
        captured=[]
        class Detector:
            def __call__(self,images):
                captured.extend(images);return [dict(index=len(captured)-len(images)+i)for i in range(len(images))]
        m=self.model();m.cv2=cv2;m.ssd_batch_size=2;m.detector=Detector();m.detector_transform=SSDLite320_MobileNet_V3_Large_Weights.COCO_V1.transforms()
        views=[(np.full((31+i,37+i,3),i*50,dtype=np.uint8),i,i+1)for i in range(3)];checks=[]
        results=list(iter_ssd_views(m,views,lambda:checks.append(True)))
        self.assertEqual(len(results),3);self.assertEqual(len(checks),2);self.assertEqual([r[1:3]for r in results],[(0,1),(1,2),(2,3)])
        self.assertTrue(all(x.is_contiguous()for x in captured));self.assertEqual([r[3]['index']for r in results],[0,1,2])
