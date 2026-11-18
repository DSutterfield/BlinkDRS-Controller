import unittest,types,collections,torch
from ssd_compiled import ModelFence,optimize
from ssd_preprocess import install,owned_inputs

class FlatFenceTests(unittest.TestCase):
    def make(self):return types.SimpleNamespace(backbone=torch.nn.Sequential(torch.nn.Linear(3,3),torch.nn.BatchNorm1d(3)).eval(),head=torch.nn.Linear(3,3).eval())
    def test_unchanged_state_remains_valid(self):
        m=self.make();f=ModelFence(m)
        self.assertTrue(all(f.valid()for _ in range(20)))
    def test_weight_and_buffer_updates_invalidate(self):
        for target in('weight','buffer'):
            m=self.make();f=ModelFence(m)
            with torch.no_grad():
                (m.head.weight if target=='weight'else m.backbone[1].running_mean).add_(.01)
            self.assertFalse(f.valid())
    def test_training_replacement_and_new_registration_invalidate(self):
        for mutation in(lambda m:m.backbone[0].train(),lambda m:setattr(m,'head',torch.nn.Linear(3,3).eval()),lambda m:m.head.register_buffer('new',torch.ones(1)),lambda m:setattr(m.head,'weight',torch.nn.Parameter(m.head.weight.clone()))):
            m=self.make();f=ModelFence(m);mutation(m);self.assertFalse(f.valid())
    def test_registry_order_and_none_keys_are_checked(self):
        m=self.make();f=ModelFence(m);m.backbone._modules=collections.OrderedDict(reversed(list(m.backbone._modules.items())));self.assertFalse(f.valid())
        m=self.make();m.head.register_buffer('old',None);f=ModelFence(m);del m.head._buffers['old'];m.head.register_buffer('other',None);self.assertFalse(f.valid())
    def test_dtype_change_invalidate(self):
        m=self.make();f=ModelFence(m);m.head.double();self.assertFalse(f.valid())

class OwnedPreprocessTests(unittest.TestCase):
    def make(self):
        from torchvision.models.detection import ssdlite320_mobilenet_v3_large
        model=ssdlite320_mobilenet_v3_large(weights=None,weights_backbone=None).eval()
        self.assertTrue(install(model,torch,{'BLINK_SSD_OWNED_PREPROCESS':'1'}));return model
    def test_owned_normalization_is_bit_exact(self):
        m=self.make()
        with torch.inference_mode():
            for shape in((3,65,97),(3,384,384),(3,1080,1920)):
                x=torch.randint(0,256,shape,dtype=torch.uint8).float()/255
                expected=m.transform.normalize(x);actual=x.clone()
                with owned_inputs(m,[actual]):out=m.transform.normalize(actual)
                self.assertIs(out,actual);self.assertTrue(torch.equal(out,expected))
        self.assertNotIn('_ssd_owned_inputs',m.__dict__)
    def test_general_call_does_not_mutate_input(self):
        m=self.make();x=torch.rand(3,65,97);before=x.clone()
        with torch.inference_mode():out=m.transform.normalize(x)
        self.assertTrue(torch.equal(x,before));self.assertNotEqual(out.data_ptr(),x.data_ptr())
    def test_alias_and_nested_alias_use_original_without_mutation(self):
        m=self.make()
        with torch.inference_mode():
            x=torch.rand(3,65,97);before=x.clone()
            with owned_inputs(m,[x]):
                with owned_inputs(m,[x,x]):
                    a=m.transform.normalize(x);b=m.transform.normalize(x)
                    self.assertTrue(torch.equal(x,before));self.assertTrue(torch.equal(a,b))
                self.assertEqual(m._ssd_owned_inputs,(x,))
        self.assertNotIn('_ssd_owned_inputs',m.__dict__)
    def test_exception_clears_ownership(self):
        m=self.make();x=torch.rand(3,65,97)
        with self.assertRaisesRegex(RuntimeError,'test'):
            with owned_inputs(m,[x]):raise RuntimeError('test')
        self.assertNotIn('_ssd_owned_inputs',m.__dict__)
    def test_flags_default_off_and_require_boolean_config(self):
        self.assertFalse(install(None,torch,{}))
        with self.assertRaises(ValueError):install(None,torch,{'BLINK_SSD_OWNED_PREPROCESS':'yes'})
        from pc_helper_background import route_environment
        from pc_helper_route_transfer import CONTRACT
        cfg=dict(route_review_pilot=True,contract=CONTRACT)
        self.assertEqual(route_environment(cfg)['BLINK_SSD_OWNED_PREPROCESS'],'0')
        self.assertEqual(route_environment(dict(cfg,ssd_owned_preprocess=True))['BLINK_SSD_OWNED_PREPROCESS'],'1')
        with self.assertRaises(ValueError):route_environment(dict(cfg,ssd_owned_preprocess=1))
    def test_shape_fallback_normalizes_once(self):
        m=self.make();original=m.forward;mode,_=optimize(m,torch,{'BLINK_SSD_COMPILED':'1'});self.assertEqual(mode,'compiled-fp32-v1')
        m.transform.fixed_size=(256,256)
        with torch.inference_mode():
            x=torch.rand(3,160,192);expected=original([x.clone()]);owned=x.clone()
            with owned_inputs(m,[owned]):actual=m([owned])
        for a,b in zip(expected,actual):
            for key in a:self.assertTrue(torch.equal(a[key],b[key]),key)
        self.assertEqual(m._compiled_ssd_stats['fallback'],1)
