import unittest,torch,types
from ssd_compiled import optimize,signature
class CompiledSsdTests(unittest.TestCase):
    def test_default_off_and_invalid_flag(self):
        self.assertEqual(optimize(None,torch,{}),('original',0.))
        with self.assertRaises(ValueError):optimize(None,torch,{'BLINK_SSD_COMPILED':'yes'})
    def test_unsupported_model_is_left_unchanged(self):
        m=torch.nn.Linear(3,3).eval();before=m.forward
        self.assertEqual(optimize(m,torch,{'BLINK_SSD_COMPILED':'1'}),('original-unsupported',0.))
        self.assertEqual(before,m.forward)
    def test_weight_and_buffer_mutations_fence_frozen_core(self):
        m=types.SimpleNamespace(backbone=torch.nn.Sequential(torch.nn.Conv2d(3,3,1),torch.nn.BatchNorm2d(3)).eval(),head=torch.nn.Linear(3,3).eval())
        a=signature(m)
        with torch.no_grad():m.backbone[0].weight.add_(.01)
        b=signature(m);self.assertNotEqual(a,b)
        with torch.no_grad():m.backbone[1].running_mean.add_(1)
        self.assertNotEqual(b,signature(m))
    def test_training_and_replaced_head_invalidate_core(self):
        m=types.SimpleNamespace(backbone=torch.nn.Linear(3,3).eval(),head=torch.nn.Linear(3,3).eval());a=signature(m)
        m.head.train();self.assertNotEqual(a,signature(m));m.head=torch.nn.Linear(3,3).eval();self.assertNotEqual(a,signature(m))
    def test_helper_default_off_and_explicit_boolean_only(self):
        from pc_helper_background import route_environment
        from pc_helper_route_transfer import CONTRACT
        c=dict(route_review_pilot=True,contract=CONTRACT)
        self.assertEqual(route_environment(c)['BLINK_SSD_COMPILED'],'0')
        self.assertEqual(route_environment(dict(c,ssd_compiled_core=True))['BLINK_SSD_COMPILED'],'1')
        for bad in(1,'1',None):
            with self.assertRaises(ValueError):route_environment(dict(c,ssd_compiled_core=bad))
